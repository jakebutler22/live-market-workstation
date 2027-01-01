"""Bounded local QQQ/5m paper-run supervisor; no broker or model calls.

Start with `python -m scripts.qqq_week start`; inspect with `status` and stop
with `stop`. A detached local supervisor survives terminal/chat closure.
"""
import argparse
import fcntl
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".cache" / "qqq-week"
CURRENT = STATE / "current.json"
WEEK_MS = 7 * 24 * 60 * 60 * 1000


def now_ms():
    return time.time_ns() // 1_000_000


def utc(stamp):
    return datetime.fromtimestamp(stamp / 1000, timezone.utc).isoformat()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def read_manifest(path=None):
    path = CURRENT if path is None else path
    value = json.loads(path.read_text())
    if value["symbol"] != "QQQ" or value["interval_seconds"] != 300 or value["end_ms"]-value["start_ms"] != WEEK_MS:
        raise ValueError("Invalid bounded QQQ paper-run manifest")
    return value


def prepare():
    if CURRENT.exists():
        previous = read_manifest()
        if now_ms() < previous["end_ms"] and not previous.get("stop_requested"):
            return previous  # Reinstalling never extends or resets the account.
    stamp = now_ms()
    identifier = "qqq-5m-" + datetime.fromtimestamp(stamp/1000, timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    directory = STATE / identifier
    manifest = {"id": identifier, "symbol": "QQQ", "interval_seconds": 300,
                "start_ms": stamp, "end_ms": stamp + WEEK_MS,
                "start_utc": utc(stamp), "end_utc": utc(stamp + WEEK_MS),
                "database": str(ROOT / "data" / f"{identifier}.sqlite3"),
                "directory": str(directory), "stop_requested": False,
                "strategy": {"fast": 5, "slow": 20, "starting_cash": "10000", "quantity": 10, "fee": "1"},
                "execution": "Regular-session observed quotes only; no broker/model calls; final position is marked, not forcibly sold."}
    write_json(directory / "manifest.json", manifest)
    write_json(CURRENT, manifest)
    return manifest


def environment(manifest):
    # Existing keys are never printed or copied into a plist. PaperOnlyProvider
    # prevents loading a live model even if unrelated local keys are configured.
    return {**os.environ, "SYMBOL": "QQQ", "INTERVAL_SECONDS": "300",
            "RECORDED_DATASET": "yahoo-qqq-5m", "DATABASE_PATH": manifest["database"],
            "PAPER_RUN_ID": manifest["id"], "PAPER_START_MS": str(manifest["start_ms"]),
            "PAPER_END_MS": str(manifest["end_ms"]), "PAPER_REGULAR_ONLY": "1", "PAPER_ONLY": "1"}


def api(path, body=None, timeout=5):
    request = Request("http://127.0.0.1:8000" + path,
                      data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def free_ports():
    for port in (8000, 5173):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} is occupied; stop its existing workstation before installing this run")


def process_at_port(port):
    found = subprocess.run(["lsof", "-t", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True)
    values = found.stdout.split()
    if len(values) != 1:
        return None
    pid = int(values[0])
    identity = subprocess.check_output(["ps", "-p", str(pid), "-o", "lstart=,command="], text=True).strip()
    return {"pid": pid, "identity": identity, "port": port}


def process_descends_from(pid, ancestor):
    """Check the still-running listener belongs to the child we actually started."""
    seen = set()
    for _ in range(64):
        if pid == ancestor:
            return True
        if pid <= 1 or pid in seen:
            return False
        seen.add(pid)
        try:
            parent = subprocess.check_output(["ps", "-p", str(pid), "-o", "ppid="], text=True).strip()
            pid = int(parent)
        except (OSError, subprocess.CalledProcessError, ValueError):
            return False
    return False


def record_owned_server(directory, run_id, port, process):
    """Persist each ready listener before starting the next server.

    Vite listens in npm's child process, so require verified process lineage as
    well as the stable listener identity. An unrelated server winning a startup
    race can never become an owned process merely by responding to HTTP.
    """
    current = process_at_port(port)
    if (current is None or process.poll() is not None or
            not process_descends_from(current["pid"], process.pid)):
        raise RuntimeError(f"Port {port} is not owned by the server started for this run")
    if process_at_port(port) != current or process.poll() is not None:
        raise RuntimeError(f"Port {port} ownership changed during startup")
    path = directory / "processes.json"
    saved = json.loads(path.read_text()) if path.exists() else {}
    if saved.get("run_id", run_id) != run_id:
        raise RuntimeError("Saved server identities belong to another paper run")
    servers = [row for row in saved.get("servers", []) if isinstance(row, dict) and row.get("port") != port]
    write_json(path, {"run_id": run_id, "servers": [*servers, current]})
    return current


def guarded_api_mutation(directory, manifest, path, body, timeout=5):
    """Mutate only the same run at the exact saved, currently owned listener."""
    try:
        saved = json.loads((directory / "processes.json").read_text())
        current = process_at_port(8000)
        if (saved.get("run_id") != manifest["id"] or current is None or
                current not in saved.get("servers", [])):
            return None
        run = api("/api/paper-run", timeout=timeout)
        if run.get("id") != manifest["id"] or process_at_port(8000) != current:
            return None
        return api(path, body, timeout=timeout)
    except (OSError, URLError, ValueError, TypeError, KeyError):
        return None  # Refuse unknown identities; cleanup still stops our own Popen children.


def recover_owned_servers(directory):
    path = directory / "processes.json"
    saved = json.loads(path.read_text()) if path.exists() else {}
    for port in (8000, 5173):
        current = process_at_port(port)
        if current is None:
            continue
        if current not in saved.get("servers", []):
            raise RuntimeError(f"Port {port} belongs to an unrecognized process; it was not stopped")
        # PID plus exact start time/command must match the previous owned worker.
        # The exclusive worker lock ensures another healthy supervisor is absent.
        os.kill(current["pid"], signal.SIGTERM)
    for _ in range(50):
        if process_at_port(8000) is None and process_at_port(5173) is None:
            return
        time.sleep(.1)
    raise RuntimeError("Previous owned servers did not stop within five seconds")


def start():
    free_ports()
    manifest = prepare()
    directory = Path(manifest["directory"])
    directory.mkdir(parents=True, exist_ok=True)
    with (directory/"supervisor.log").open("a") as log:
        process = subprocess.Popen([str(ROOT/".venv/bin/python"), "-m", "scripts.qqq_week", "supervise"],
                                   cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                   start_new_session=True, close_fds=True)
    print(json.dumps({"requested_supervisor_pid": process.pid, **manifest}, indent=2))


def supervise():
    manifest = read_manifest()
    directory = Path(manifest["directory"])
    lock = (directory/"supervisor.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return 0
    # Only the exclusive lock owner may publish its identity. A second start
    # during shutdown cannot replace this record with a short-lived rejected PID.
    write_json(directory/"supervisor.json", {"pid": os.getpid(), "run_id": manifest["id"], "detached": True})
    child = None
    stopping = False
    inhibitor = None

    def stop_supervisor(signum, frame):
        nonlocal stopping
        stopping = True
        if child is not None and child.poll() is None:
            child.terminate()

    signal.signal(signal.SIGTERM, stop_supervisor)
    signal.signal(signal.SIGINT, stop_supervisor)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    caffeinate = shutil.which("caffeinate")
    if caffeinate:
        inhibitor = subprocess.Popen([caffeinate, "-i", "-w", str(os.getpid())])
    try:
        while not stopping and now_ms() < manifest["end_ms"]:
            manifest = read_manifest()
            if manifest.get("stop_requested"):
                break
            child = subprocess.Popen([str(ROOT/".venv/bin/python"), "-m", "scripts.qqq_week", "worker"], cwd=ROOT)
            result = child.wait()
            if result == 0 or stopping:
                break
            time.sleep(min(30, max(0, (manifest["end_ms"]-now_ms())/1000)))
        return 0
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            child.wait(timeout=20)
        if inhibitor is not None and inhibitor.poll() is None:
            inhibitor.terminate()
        lock.close()


def worker():
    manifest = read_manifest()
    directory = Path(manifest["directory"])
    heartbeat = directory / "heartbeat.json"
    final = directory / "result.json"
    if now_ms() >= manifest["end_ms"] or manifest.get("stop_requested"):
        return 0  # Never restart an expired run as a fresh week.
    lock = (directory / "worker.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return 0  # The existing supervisor keeps ownership; never duplicate it.
    children = []
    interrupted = False

    def stop_signal(signum, frame):
        nonlocal interrupted
        interrupted = True

    signal.signal(signal.SIGTERM, stop_signal)
    signal.signal(signal.SIGINT, stop_signal)
    log = (directory / "server.log").open("a")
    try:
        recover_owned_servers(directory)
        free_ports()
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Project Node/npm runtime unavailable")
        env = environment(manifest)
        # Serve one production bundle for the unattended run; no dev/HMR module graph.
        subprocess.run([npm, "--prefix", "frontend", "run", "build"], cwd=ROOT, env=env,
                       stdout=log, stderr=log, check=True, timeout=60)
        backend = subprocess.Popen([str(ROOT/".venv/bin/python"), "-m", "uvicorn", "backend.main:app",
                                    "--host", "127.0.0.1", "--port", "8000"], cwd=ROOT, env=env, stdout=log, stderr=log)
        children.append(backend)
        from scripts.start import wait_ready
        wait_ready(backend, "http://127.0.0.1:8000/api/health", timeout=40)
        record_owned_server(directory, manifest["id"], 8000, backend)
        if api("/api/paper-run")["id"] != manifest["id"]:
            raise RuntimeError("Unexpected paper-run identity at the backend address")
        frontend = subprocess.Popen([npm, "--prefix", "frontend", "run", "preview", "--", "--port", "5173", "--strictPort"],
                                    cwd=ROOT, env=env, stdout=log, stderr=log)
        children.append(frontend)
        wait_ready(frontend, "http://127.0.0.1:5173/", timeout=30)
        record_owned_server(directory, manifest["id"], 5173, frontend)
        caffeinate = shutil.which("caffeinate")
        if caffeinate:
            children.append(subprocess.Popen([caffeinate, "-i", "-w", str(os.getpid())]))
        if not (directory / "backtest.json").exists():
            write_json(directory / "backtest.json", api("/api/backtests", {"dataset_id": "yahoo-qqq-5m"}, timeout=20))
        last_resume, last_sample = 0, 0
        while not interrupted:
            manifest = read_manifest()
            if any(child.poll() is not None for child in children[:2]):
                raise RuntimeError("Owned backend/frontend stopped unexpectedly")
            run = api("/api/paper-run")
            if run["id"] != manifest["id"]:
                raise RuntimeError("The active paper account changed unexpectedly")
            if manifest.get("stop_requested") or now_ms() >= manifest["end_ms"] or run["summary"].get("finished"):
                if not run["summary"].get("finished"):
                    run = guarded_api_mutation(directory, manifest, "/api/paper-run/stop", {})
                    if run is None:
                        raise RuntimeError("Paper-run identity changed; refused to stop an unrecognized account")
                write_json(final, {"completed_utc": utc(now_ms()), "reason": "stopped" if manifest.get("stop_requested") else "deadline",
                                   "run": run, "forced_liquidation": False})
                write_json(heartbeat, {"state": "completed", "checked_utc": utc(now_ms()), "run": run})
                return 0
            status = api("/api/status")
            from backend.trading import regular_session_ms
            regular = regular_session_ms(now_ms())
            cooldown = 300000 if regular else 1800000
            if not status.get("capture_running") and now_ms()-last_resume >= cooldown:
                api("/api/feed/resume", {})
                last_resume = now_ms()
            state = {"state": "running" if regular else "waiting_regular_session", "checked_utc": utc(now_ms()),
                     "worker_pid": os.getpid(), "run": run, "source": status,
                     "idle_sleep_inhibited": bool(caffeinate), "model_calls_authorized": False, "startup_failures": 0}
            write_json(heartbeat, state)
            if now_ms()-last_sample >= 60000:
                with (directory/"progress.jsonl").open("a") as stream:
                    stream.write(json.dumps(state) + "\n")
                last_sample = now_ms()
            time.sleep(min(15, max(.1, (manifest["end_ms"]-now_ms())/1000)))
        # A supervisor stop/crash never resets the account; another invocation
        # replays the same immutable recording under the original deadline.
        return 0
    except Exception as exc:
        previous = json.loads(heartbeat.read_text()) if heartbeat.exists() else {}
        failures = previous.get("startup_failures", 0) + 1
        write_json(heartbeat, {"state": "error", "checked_utc": utc(now_ms()), "startup_failures": failures,
                               "error": f"{type(exc).__name__}: {str(exc)[:240]}"})
        if failures >= 5 and now_ms() < manifest["end_ms"]:
            # Stay bounded by the original deadline, but do not permanently
            # abandon a recoverable outage after five worker attempts.
            time.sleep(min(300, max(0, (manifest["end_ms"]-now_ms())/1000)))
        return 1 if now_ms() < manifest["end_ms"] else 0
    finally:
        if children and children[0].poll() is None:
            guarded_api_mutation(directory, manifest, "/api/feed/pause", {}, timeout=2)
        for process in reversed(children):
            if process.poll() is None:
                process.terminate()
        for process in reversed(children):
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        log.close()
        lock.close()


def status():
    manifest = read_manifest()
    path = Path(manifest["directory"])/"heartbeat.json"
    print(json.dumps({"manifest": manifest, "heartbeat": json.loads(path.read_text()) if path.exists() else None,
                      "result_path": str(Path(manifest["directory"])/"result.json")}, indent=2))


def stop():
    manifest = read_manifest()
    manifest["stop_requested"] = True
    write_json(CURRENT, manifest)
    guarded_api_mutation(Path(manifest["directory"]), manifest, "/api/paper-run/stop", {})
    print("Stop requested; the supervisor will save the account and release its servers within 15 seconds.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "install", "worker", "supervise", "status", "stop"))
    args = parser.parse_args()
    return {"start": start, "install": start, "worker": worker, "supervise": supervise, "status": status, "stop": stop}[args.action]()


if __name__ == "__main__":
    raise SystemExit(main())
