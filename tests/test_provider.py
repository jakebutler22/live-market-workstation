"""Transport edge fixtures; these are not real yfinance integration evidence."""
import asyncio
import io
import json
import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from backend.provider import FiniteSocket, YahooProvider
from backend.store import Store


class SocketFixture:
    def __init__(self):
        self.messages = iter(['actual socket payload placeholder'])
        self.closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self.messages)
        except StopIteration:
            raise StopAsyncIteration

    async def close(self):
        self.closed = True


class FiniteTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_clean_iterator_close_raises_once_instead_of_spinning_yfinance_loop(self):
        underlying = SocketFixture()
        socket = FiniteSocket(underlying)
        self.assertEqual(await socket.__anext__(),'actual socket payload placeholder')
        with self.assertRaisesRegex(ConnectionError,'upstream closed'):
            await asyncio.wait_for(socket.__anext__(),.1)
        await socket.close()
        self.assertTrue(underlying.closed)

    async def test_cancellation_propagates_through_guard(self):
        class Quiet(SocketFixture):
            async def __anext__(self):
                await asyncio.Event().wait()
        task = asyncio.create_task(FiniteSocket(Quiet()).__anext__())
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task


class HistoricalTransportTests(unittest.TestCase):
    def fetch_fixture(self, volumes, session_volume, *, aligned_quote=False):
        start = 1794269580
        stamps = [start + 60*index for index in range(len(volumes))]
        last_trade = stamps[-1] if aligned_quote else stamps[-1]+59
        payload = {"chart":{"result":[{"meta":{"regularMarketTime":last_trade,
            "regularMarketVolume":session_volume},"timestamp":stamps,
            "indicators":{"quote":[{"open":[10]*len(stamps),"high":[11]*len(stamps),
                "low":[9]*len(stamps),"close":[10.5]*len(stamps),"volume":volumes}]}}]}}
        provider = YahooProvider(SimpleNamespace(config=SimpleNamespace(symbol='TEST')))
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())):
            return provider.fetch_bars()

    def test_mixed_session_counter_invalidates_the_whole_snapshot_volume_not_prices(self):
        bars = self.fetch_fixture([100, 1100, 200], 1000)
        self.assertEqual(len(bars), 3)
        self.assertEqual([row['reported_volume'] for row in bars], [100, 1100, 200])
        self.assertTrue(all(row['volume'] is None for row in bars))
        self.assertTrue(all('exceeds session volume' in row['volume_quality'] for row in bars))
        self.assertEqual([row['close'] for row in bars], [10.5, 10.5, 10.5])
        # Changing only the session counter must not turn unchanged rejected
        # interval values into fresh candle revisions on every poll.
        self.assertEqual(self.fetch_fixture([100, 1100, 200], 1200), bars)

    def test_aligned_appended_last_trade_is_excluded_before_volume_check(self):
        bars = self.fetch_fixture([100, 200, 1000], 1000, aligned_quote=True)
        self.assertEqual([row['volume'] for row in bars], [100, 200])
        self.assertTrue(bars[0]['finalized'])
        self.assertFalse(bars[1]['finalized'])
        self.assertTrue(all('volume_quality' not in row for row in bars))

    def test_consistent_snapshot_keeps_genuine_interval_volume_unknowns_and_zero(self):
        bars = self.fetch_fixture([100, None, 0, 200], 350)
        self.assertEqual([row['volume'] for row in bars], [100, None, 0, 200])
        self.assertTrue(all('reported_volume' not in row for row in bars))
        self.assertTrue(all('volume_quality' not in row for row in bars))

    def test_quality_correction_preserves_prior_volume_revision_and_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'quality.sqlite3'
            store = Store(path, 'TEST')
            original = {'start_ms':1794269580000,'open':10,'high':11,'low':9,'close':10.5,
                        'volume':1100,'finalized':True}
            before, _ = store.append('bar', original, 1794269700000)
            corrected = {**original,'volume':None,'reported_volume':1100,
                         'volume_quality':'Yahoo minute-volume sum exceeds session volume; interval volume unavailable'}
            after, _ = store.append('bar', corrected, 1794269710000)
            self.assertEqual((after['revision'], after['supersedes_id']), (2, before['id']))
            self.assertEqual([event['payload']['volume'] for event in store.events()], [1100, None])
            self.assertEqual(after['payload']['reported_volume'], 1100)
            latest = store.history()
            self.assertIsNone(latest[0]['volume'])
            self.assertIn('unavailable', latest[0]['volume_source'])
            prior = store.db.execute('SELECT candle FROM candle_versions WHERE revision=1').fetchone()[0]
            self.assertEqual(json.loads(prior)['volume'], 1100)
            store.close()
            reopened = Store(path, 'TEST')
            try:
                self.assertEqual(reopened.history(), latest)
                self.assertEqual(reopened.engine.history(), latest)
                self.assertEqual(reopened.events()[-1]['payload']['reported_volume'], 1100)
            finally:
                reopened.close()

    def test_raw_chart_preserves_null_zero_and_provisional_source_boundary(self):
        # Fixture: second-aligned Yahoo history timestamps; final non-aligned
        # separate live point must not become a fabricated one-minute candle.
        payload = {"chart":{"result":[{"meta":{"regularMarketTime":1794269681},
            "timestamp":[1794269580,1794269640,1794269681],
            "indicators":{"quote":[{"open":[10,11,12],"high":[11,12,12],
                "low":[9,10,12],"close":[10.5,11.5,12],"volume":[None,0,999]}]}}]}}
        provider = YahooProvider(SimpleNamespace(config=SimpleNamespace(symbol='TEST')))
        with patch('urllib.request.urlopen',return_value=io.BytesIO(json.dumps(payload).encode())):
            bars = provider.fetch_bars()
        self.assertEqual(len(bars),2)
        self.assertIsNone(bars[0]['volume'])
        self.assertEqual(bars[1]['volume'],0)
        self.assertTrue(bars[0]['finalized'])
        self.assertFalse(bars[1]['finalized'])
        self.assertEqual(bars[0]['start_ms'],1794269580000)
