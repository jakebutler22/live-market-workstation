"""Disposable QQQ scheduling/route checks; no source, model or broker calls."""
import json
import time
import pytest
from fastapi.testclient import TestClient
from backend.config import Config
from backend.main import create_app
from scripts import qqq_week


def test_qqq_week_is_isolated_bounded_paper_only_and_can_finish_durably(tmp_path):
    clock = time.time_ns() // 1_000_000
    config = Config(symbol="QQQ", db_path=str(tmp_path/"week.sqlite3"), paper_run_id="test-week",
                    paper_start_ms=clock-1000, paper_end_ms=clock+qqq_week.WEEK_MS,
                    paper_only=True, regular_session_only=True)
    with TestClient(create_app(config, start_provider=False)) as client:
        status = client.get("/api/status").json()
        assert status["interval"] == 300 and status["paper_run"]["enabled"]
        account = client.get("/api/strategy").json()["paper"]
        assert account["config"]["interval_seconds"] == 300
        assert account["account"]["cash"] == "10000"
        ai = client.get("/api/ai/status").json()
        assert ai["context"]["interval_seconds"] == 300
        assert ai["provider"]["available"] is False and ai["provider"]["mode"] == "disabled"
        chat = client.post("/api/ai/chat", json={"message":"Explain the paper account", "view_mode":"live"})
        assert chat.status_code == 503 and chat.json()["detail"]["code"] == "paper_only"
        assert client.post("/api/instrument", json={"symbol":"MSFT"}).status_code == 409
        historical = client.post("/api/backtests", json={}).json()
        assert historical["symbol"] == "QQQ" and historical["dataset"]["interval"] == 300
        assert client.get("/api/strategy").json()["paper"] == account
        result = client.post("/api/paper-run/stop", json={}).json()
        assert result["summary"]["finished"] and not result["enabled"]
        assert result["state"] == "completed" and result["account"]["cash"] == "10000"
        events = client.get("/api/observations").json()["events"]
        assert events[-1]["kind"] == "paper_control"
    with TestClient(create_app(config, start_provider=False)) as restored:
        result = restored.get("/api/paper-run").json()
        assert result["summary"]["finished"] and not result["enabled"]
        assert result["account"]["equity"] == "10000"
    changed = Config(symbol="QQQ", db_path=config.db_path, paper_run_id="different-window",
                     paper_start_ms=config.paper_start_ms, paper_end_ms=config.paper_end_ms+1,
                     paper_only=True, regular_session_only=True)
    with pytest.raises(ValueError, match="Saved paper authorization differs"):
        with TestClient(create_app(changed, start_provider=False)):
            pass


def test_supervisor_manifest_reuse_never_resets_or_extends_the_week(tmp_path, monkeypatch):
    monkeypatch.setattr(qqq_week, "STATE", tmp_path)
    monkeypatch.setattr(qqq_week, "CURRENT", tmp_path/"current.json")
    monkeypatch.setattr(qqq_week, "now_ms", lambda: 1798743600000)
    first = qqq_week.prepare()
    assert first["end_ms"]-first["start_ms"] == qqq_week.WEEK_MS
    monkeypatch.setattr(qqq_week, "now_ms", lambda: first["start_ms"]+60000)
    assert qqq_week.prepare() == first
    env = qqq_week.environment(first)
    assert env["SYMBOL"] == "QQQ" and env["INTERVAL_SECONDS"] == "300"
    assert env["PAPER_ONLY"] == "1" and env["PAPER_REGULAR_ONLY"] == "1"
    assert env["PAPER_END_MS"] == str(first["end_ms"])
    assert env["DATABASE_PATH"] == first["database"]
    broken = {**first, "end_ms": first["end_ms"]+1}
    path = tmp_path/"broken.json"
    path.write_text(json.dumps(broken))
    with pytest.raises(ValueError, match="bounded"):
        qqq_week.read_manifest(path)


def test_supervisor_recovers_only_exact_owned_process_identities(tmp_path, monkeypatch):
    first = {"pid":123,"identity":"verified birth time /python backend.main","port":8000}
    second = {"pid":456,"identity":"verified birth time /node vite","port":5173}
    (tmp_path/"processes.json").write_text(json.dumps({"servers":[first,second]}))
    active = {8000:first,5173:second}
    stopped = []
    monkeypatch.setattr(qqq_week,"process_at_port",lambda port:active.get(port))
    def terminate(pid, sig):
        stopped.append((pid,sig))
        for port in list(active):
            if active[port]["pid"] == pid:
                del active[port]
    monkeypatch.setattr(qqq_week.os,"kill",terminate)
    qqq_week.recover_owned_servers(tmp_path)
    assert [pid for pid,_ in stopped] == [123,456]
    active[8000] = {**first,"identity":"different process creation time"}
    with pytest.raises(RuntimeError,match="unrecognized"):
        qqq_week.recover_owned_servers(tmp_path)
    assert len(stopped) == 2  # A reused PID or another project is never stopped.


def test_ready_server_identity_is_saved_incrementally_and_never_adopts_foreign_listener(tmp_path, monkeypatch):
    from types import SimpleNamespace
    backend = {"pid":123,"identity":"backend birth /python backend.main","port":8000}
    frontend = {"pid":456,"identity":"frontend birth /node vite","port":5173}
    active = {8000:backend, 5173:{"pid":999,"identity":"another project","port":5173}}
    monkeypatch.setattr(qqq_week,"process_at_port",lambda port:active.get(port))
    parents = {456:400, 400:1, 999:1}
    def parent_output(arguments, text):
        assert arguments[0] == "ps" and arguments[-1] == "ppid="
        return str(parents[int(arguments[2])])
    monkeypatch.setattr(qqq_week.subprocess,"check_output",parent_output)
    owner = SimpleNamespace(pid=123,poll=lambda:None)
    qqq_week.record_owned_server(tmp_path,"run-1",8000,owner)
    saved = json.loads((tmp_path/"processes.json").read_text())
    assert saved == {"run_id":"run-1","servers":[backend]}
    # If frontend startup fails or this worker dies now, backend identity is
    # already available to the next worker's strict orphan recovery.
    npm = SimpleNamespace(pid=400,poll=lambda:None)
    with pytest.raises(RuntimeError,match="not owned"):
        qqq_week.record_owned_server(tmp_path,"run-1",5173,npm)
    assert json.loads((tmp_path/"processes.json").read_text()) == saved
    active[5173] = frontend
    qqq_week.record_owned_server(tmp_path,"run-1",5173,npm)
    assert json.loads((tmp_path/"processes.json").read_text())["servers"] == [backend,frontend]


def test_cleanup_mutations_require_both_saved_process_identity_and_matching_paper_run(tmp_path, monkeypatch):
    backend = {"pid":123,"identity":"backend birth /python backend.main","port":8000}
    (tmp_path/"processes.json").write_text(json.dumps({"run_id":"run-1","servers":[backend]}))
    calls = []
    response_id = "run-1"
    monkeypatch.setattr(qqq_week,"process_at_port",lambda port:backend)
    def response(path, body=None, timeout=5):
        calls.append((path,body))
        return {"id":response_id,"summary":{"finished":path.endswith("stop")}}
    monkeypatch.setattr(qqq_week,"api",response)
    result = qqq_week.guarded_api_mutation(tmp_path,{"id":"run-1"},"/api/paper-run/stop",{})
    assert result["summary"]["finished"]
    assert calls == [("/api/paper-run",None),("/api/paper-run/stop",{})]
    calls.clear()
    response_id = "different-account"
    assert qqq_week.guarded_api_mutation(tmp_path,{"id":"run-1"},"/api/feed/pause",{}) is None
    assert calls == [("/api/paper-run",None)]
    calls.clear()
    monkeypatch.setattr(qqq_week,"process_at_port",lambda port:{**backend,"identity":"reused PID at a new birth time"})
    assert qqq_week.guarded_api_mutation(tmp_path,{"id":"run-1"},"/api/feed/pause",{}) is None
    assert not calls  # Not even a read request is sent to an unknown listener.


def test_cleanup_rechecks_listener_identity_after_reading_run_id(tmp_path, monkeypatch):
    backend = {"pid":123,"identity":"original birth /python backend.main","port":8000}
    (tmp_path/"processes.json").write_text(json.dumps({"run_id":"run-1","servers":[backend]}))
    observations = iter([backend,{**backend,"pid":999,"identity":"another process"}])
    monkeypatch.setattr(qqq_week,"process_at_port",lambda port:next(observations))
    calls = []
    def response(path, body=None, timeout=5):
        calls.append(path)
        return {"id":"run-1"}
    monkeypatch.setattr(qqq_week,"api",response)
    assert qqq_week.guarded_api_mutation(tmp_path,{"id":"run-1"},"/api/paper-run/stop",{}) is None
    assert calls == ["/api/paper-run"]  # Port reuse between GET and POST is refused.
