"""Synthetic legacy materializations: upgrades append versions, never receipts."""
import json

from backend.store import Store

BASE = 1796925000000


def quote(store, second, counter):
    return store.append("quote", {"id": store.symbol, "time": str(BASE+second*1000),
        "price": 100, "day_volume": str(counter)}, BASE+(second+1)*1000)


def test_legacy_materialization_upgrade_preserves_old_versions_and_aligns_next_revision(tmp_path):
    path = tmp_path / "legacy-msft.sqlite3"
    store = Store(path, "MSFT")
    quote(store, 10, 100)
    endpoint, _ = quote(store, 30, 160)
    # Simulate a prior software version's last immutable materialization rather
    # than changing any normalized observation or its original receipt identity.
    old = dict(store.history()[0])
    for key in [key for key in old if key.startswith("volume_")]:
        old.pop(key)
    old.update(volume=None, volume_source="unavailable", volume_event_id=None,
               volume_asof_ms=None, revision=900)
    with store.db:
        store.db.execute("INSERT INTO candle_versions VALUES(?,?,?,?,?)",
            ("MSFT", BASE, 900, endpoint["id"], json.dumps(old)))
    old_versions = [tuple(row) for row in store.db.execute("SELECT * FROM candle_versions ORDER BY revision")]
    original_events = store.events()
    store.close()

    reopened = Store(path, "MSFT")
    rebuilt = reopened.history()[0]
    assert rebuilt["volume"] == 60 and rebuilt["volume_partial"]
    assert rebuilt["revision"] == 901 and rebuilt["last_event_id"] == endpoint["id"]
    assert reopened.engine.history() == reopened.history()
    assert reopened.events() == original_events
    versions = [tuple(row) for row in reopened.db.execute("SELECT * FROM candle_versions ORDER BY revision")]
    assert versions[:-1] == old_versions
    reopened.close()

    again = Store(path, "MSFT")
    assert again.history()[0] == rebuilt
    assert [tuple(row) for row in again.db.execute("SELECT * FROM candle_versions ORDER BY revision")] == versions
    quote(again, 40, 180)
    assert again.history()[0]["volume"] == 80
    assert again.history()[0]["revision"] == 902
    again.close()


def test_unchanged_legacy_database_keeps_high_revision_without_extra_materializations(tmp_path):
    path = tmp_path / "unchanged-bhp.sqlite3"
    store = Store(path, "BHP.AX")
    event, _ = quote(store, 10, 100)
    candle = store.history()[0]
    candle["revision"] = 500
    with store.db:
        store.db.execute("INSERT INTO candle_versions VALUES(?,?,?,?,?)",
            ("BHP.AX", BASE, 500, event["id"], json.dumps(candle)))
    versions = [tuple(row) for row in store.db.execute("SELECT * FROM candle_versions ORDER BY revision")]
    store.close()
    reopened = Store(path, "BHP.AX")
    assert reopened.history()[0] == candle
    assert reopened.engine.history() == reopened.history()
    assert [tuple(row) for row in reopened.db.execute("SELECT * FROM candle_versions ORDER BY revision")] == versions
    quote(reopened, 20, 130)
    assert reopened.history()[0]["revision"] == 501
    assert reopened.history()[0]["volume"] is None
    reopened.close()
