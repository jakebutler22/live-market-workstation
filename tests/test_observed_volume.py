"""Synthetic counter fixtures; not evidence of live Yahoo trade completeness."""
import pytest

from backend.store import Store

BASE = 1796925000000


def quote(store, second, counter, *, received=None, price=100, supersedes_id=None):
    raw = {"id": store.symbol, "time": str(BASE+second*1000), "price": price,
           "day_volume": str(counter)}
    return store.append("quote", raw, BASE+(received if received is not None else second+1)*1000,
                        supersedes_id=supersedes_id)


def test_counter_span_is_event_ordered_duplicate_safe_and_corrections_survive_restart(tmp_path):
    path = tmp_path / "counter.sqlite3"
    store = Store(path, "MSFT")
    first, _ = quote(store, 10, 100)
    endpoint, _ = quote(store, 30, 160)
    quote(store, 20, 130, received=40)  # Late arrival belongs between the endpoints.
    candle = store.history()[0]
    assert candle["volume"] == 60  # 160 - 100, not 100 + 130 + 160.
    assert candle["volume_partial"] and candle["partial"]
    assert candle["volume_source"] == "Yahoo observed counter change · partial minute"
    assert candle["volume_counter"]["baseline_event_id"] == first["id"]
    assert candle["volume_counter"]["endpoint_source_ms"] == BASE+30000
    before = store.history()
    duplicate, changes = quote(store, 30, 160, received=45)
    assert duplicate is None and changes == [] and store.history() == before
    corrected, _ = quote(store, 30, 180, received=50, supersedes_id=endpoint["id"])
    assert store.history()[0]["volume"] == 80
    assert store.history()[0]["volume_counter"]["endpoint_event_id"] == corrected["id"]
    assert store.events()[1]["payload"]["raw"]["day_volume"] == "160"
    expected = store.history()
    store.close()
    reopened = Store(path, "MSFT")
    try:
        assert reopened.history() == expected
        assert reopened.engine.history() == expected
    finally:
        reopened.close()


@pytest.mark.parametrize("states", [
    [(10, 100), (20, 130), (30, 90)],  # Reset/decrease inside the observed span.
    [(10, 100), (20, 130), (20, 170), (30, 160)],  # Later group overlaps/decreases.
])
def test_reset_or_cross_timestamp_counter_decrease_keeps_volume_unknown(states):
    store = Store(":memory:", "MSFT")
    try:
        for index, (second, counter) in enumerate(states):
            quote(store, second, counter, received=40+index)
        assert store.history()[0]["volume"] is None
        assert "volume_partial" not in store.history()[0]
    finally:
        store.close()


def test_rounded_second_groups_use_conservative_endpoint_bounds_not_arrival_order():
    store = Store(":memory:", "MSFT")
    try:
        quote(store, 30, 180, received=40)
        baseline, _ = quote(store, 10, 110, received=41)
        quote(store, 20, 140, received=42)
        endpoint, _ = quote(store, 30, 160, received=43)
        quote(store, 10, 100, received=44)
        quote(store, 20, 130, received=45)
        candle = store.history()[0]
        assert candle["volume"] == 50  # min(last group)160 - max(first group)110.
        assert candle["volume_partial"] and candle["partial"]
        provenance = candle["volume_counter"]
        assert provenance["baseline_counter_range"] == [100, 110]
        assert provenance["endpoint_counter_range"] == [160, 180]
        assert provenance["baseline_event_id"] == baseline["id"]
        assert provenance["endpoint_event_id"] == endpoint["id"]
    finally:
        store.close()


def test_each_minute_needs_its_own_two_observed_times_and_baseline():
    store = Store(":memory:", "MSFT")
    try:
        quote(store, 10, 100)
        assert store.history()[0]["volume"] is None
        quote(store, 20, 130)
        quote(store, 60, 1000)
        assert store.history()[0]["volume"] == 30
        assert store.history()[0]["elapsed"] and store.history()[0]["partial"]
        assert store.history()[1]["volume"] is None  # Never assign the cross-minute +870.
        quote(store, 70, 1030)
        assert [c["volume"] for c in store.history()] == [30, 30]
        assert store.history()[1]["volume_counter"]["baseline_source_ms"] == BASE+60000
    finally:
        store.close()


@pytest.mark.parametrize("vendor_volume", [0, 400])
def test_known_vendor_volume_has_precedence_and_rejected_vendor_reason_is_preserved(vendor_volume):
    store = Store(":memory:", "MSFT")
    try:
        quote(store, 10, 100)
        quote(store, 20, 130)
        quote(store, 30, 160)
        bar = {"start_ms": BASE, "open": 100, "high": 105, "low": 98, "close": 103,
               "volume": vendor_volume, "finalized": True}
        store.append("bar", bar, BASE+70000)
        assert store.history()[0]["volume"] == vendor_volume
        assert "volume_partial" not in store.history()[0]
        reason = "Yahoo minute-volume sum exceeds session volume; interval volume unavailable"
        rejected, _ = store.append("bar", {**bar, "volume": None,
            "reported_volume": vendor_volume, "volume_quality": reason}, BASE+80000)
        candle = store.history()[0]
        assert candle["volume"] == 60 and candle["volume_partial"] and candle["partial"]
        assert candle["vendor_volume_quality"] == reason
        assert candle["vendor_volume_event_id"] == rejected["id"]
        assert candle["volume_counter"]["baseline"] == 100
        assert candle["volume_counter"]["endpoint"] == 160
    finally:
        store.close()


@pytest.mark.parametrize("symbol", ["BHP.AX", "AAPL"])
def test_legacy_and_other_symbols_do_not_enable_observed_counter_volume(symbol):
    store = Store(":memory:", symbol)
    try:
        quote(store, 10, 100)
        quote(store, 30, 160)
        assert store.history()[0]["volume"] is None
        assert "volume_partial" not in store.history()[0]
    finally:
        store.close()
