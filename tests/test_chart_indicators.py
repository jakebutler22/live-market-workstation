"""Synthetic hand-calculated chart display; never a live Yahoo claim."""
from fastapi.testclient import TestClient
from backend.config import Config
from backend.main import create_app
from backend.store import Store


def test_finalized_history_populates_chart_sma_without_forming_prices_or_ledger_writes(tmp_path):
    path = str(tmp_path / "chart.sqlite3")
    store = Store(path, "MSFT")
    base = 1796913000000
    for i in range(20):
        price = 100 + i
        store.append("bar", {"start_ms": base+i*60000, "open":price,"high":price,
                     "low":price,"close":price,"volume":None,"finalized":True}, base+(i+1)*60000)
    # Outage coverage and an extreme forming quote cannot change final-bar SMA.
    store.append("feed", {"state":"paused"}, base+20*60000)
    store.append("quote", {"id":"MSFT","price":900,"time":str(base+20*60000+1000)}, base+20*60000+2000)
    before = store.count()
    store.close()
    with TestClient(create_app(Config(db_path=path), start_provider=False)) as client:
        paper = client.get("/api/strategy").json()["paper"]
        result = client.get("/api/chart-indicators").json()
        assert result["symbol"] == "MSFT" and len(result["points"]) == 20
        assert result["points"][-1]["fast"] == 117  # (115+116+117+118+119)/5
        assert result["points"][-1]["slow"] == 109.5  # (100+...+119)/20
        assert result["points"][-1]["time"] == (base+19*60000)//1000
        assert result["points"][18]["slow"] is None
        assert client.get("/api/strategy").json()["paper"] == paper
        assert client.get("/api/status").json()["event_count"] == before
