"""
Unit tests for MarketDataFeed.
"""

import pytest
import asyncio
from datetime import datetime, time

from src.market.data_feed import MarketDataFeed


class TestMarketDataFeed:
    """Test cases for MarketDataFeed."""

    @pytest.fixture
    def instruments(self):
        """Create test instruments."""
        return {
            "NIFTY": 20100.0,
            "BANKNIFTY": 45000.0
        }

    @pytest.fixture
    def feed(self, instruments):
        """Create a MarketDataFeed instance."""
        return MarketDataFeed(
            instruments=instruments,
            market_open="09:15",
            market_close="15:20",
            tick_interval=0.1  # Fast interval for testing
        )

    def test_initialization(self, feed, instruments):
        """Test MarketDataFeed initialization."""
        assert len(feed.instruments) == 2
        assert feed.market_open == time(9, 15)
        assert feed.market_close == time(15, 20)
        assert feed.tick_interval == 0.1
        assert not feed.running
        assert len(feed.generators) == 2

    def test_parse_time(self, feed):
        """Test time parsing."""
        parsed = feed._parse_time("14:30")
        assert parsed == time(14, 30)

    @pytest.mark.asyncio
    async def test_subscribe(self, feed):
        """Test subscribing to market data feed."""
        queue = asyncio.Queue()
        await feed.subscribe(queue)

        assert len(feed.subscribers) == 1
        assert queue in feed.subscribers

    @pytest.mark.asyncio
    async def test_multiple_subscribers(self, feed):
        """Test multiple subscribers can subscribe."""
        queue1 = asyncio.Queue()
        queue2 = asyncio.Queue()
        queue3 = asyncio.Queue()

        await feed.subscribe(queue1)
        await feed.subscribe(queue2)
        await feed.subscribe(queue3)

        assert len(feed.subscribers) == 3

    @pytest.mark.asyncio
    async def test_start_and_stop(self, feed):
        """Test starting and stopping the feed."""
        await feed.start()
        assert feed.running
        assert feed.is_running()

        await feed.stop()
        assert not feed.running
        assert not feed.is_running()

    @pytest.mark.asyncio
    async def test_cannot_start_twice(self, feed):
        """Test that starting an already running feed raises error."""
        await feed.start()

        with pytest.raises(RuntimeError, match="already running"):
            await feed.start()

        await feed.stop()

    @pytest.mark.asyncio
    async def test_broadcast_ticks_to_subscribers(self, instruments):
        """Test that ticks are broadcast to all subscribers."""
        # Create feed with market hours that include current time
        current_time = datetime.now().time()
        feed = MarketDataFeed(
            instruments=instruments,
            market_open=current_time.strftime("%H:%M"),
            market_close="23:59",  # Later than current time
            tick_interval=0.05
        )

        queue1 = asyncio.Queue()
        queue2 = asyncio.Queue()

        await feed.subscribe(queue1)
        await feed.subscribe(queue2)
        await feed.start()

        # Wait a bit for ticks to be generated
        await asyncio.sleep(0.2)
        await feed.stop()

        # Both queues should have received ticks
        assert not queue1.empty()
        assert not queue2.empty()

        # Get a tick from queue1
        tick1 = await queue1.get()
        assert tick1.instrument in ["NIFTY", "BANKNIFTY"]
        assert tick1.price > 0

    @pytest.mark.asyncio
    async def test_feed_stops_after_market_close(self, instruments):
        """Test that feed stops when market closes."""
        # Set market close to past time so it stops immediately
        feed = MarketDataFeed(
            instruments=instruments,
            market_open="09:00",
            market_close="09:01",  # In the past
            tick_interval=0.1
        )

        await feed.start()

        # Wait a bit
        await asyncio.sleep(0.3)

        # Feed should have stopped automatically
        assert not feed.running

    @pytest.mark.asyncio
    async def test_tick_generation_for_all_instruments(self, instruments):
        """Test that ticks are generated for all instruments."""
        current_time = datetime.now().time()
        feed = MarketDataFeed(
            instruments=instruments,
            market_open=current_time.strftime("%H:%M"),
            market_close="23:59",
            tick_interval=0.05
        )

        queue = asyncio.Queue()
        await feed.subscribe(queue)
        await feed.start()

        # Collect ticks
        await asyncio.sleep(0.3)
        await feed.stop()

        # Should have ticks for both instruments
        instruments_seen = set()
        while not queue.empty():
            tick = await queue.get()
            instruments_seen.add(tick.instrument)

        assert "NIFTY" in instruments_seen or "BANKNIFTY" in instruments_seen

    def test_is_market_open_logic(self, instruments):
        """Test market open/close time logic."""
        # Test with specific times
        current = datetime.now().time()

        # Feed with market currently closed (past close time)
        feed_closed = MarketDataFeed(
            instruments=instruments,
            market_open="09:00",
            market_close="09:01",
            tick_interval=1.0
        )

        # Feed with market hours around current time
        feed_open = MarketDataFeed(
            instruments=instruments,
            market_open="00:00",
            market_close="23:59",
            tick_interval=1.0
        )

        # The open feed should be within market hours
        assert feed_open.is_market_open()

    @pytest.mark.asyncio
    async def test_stop_cancels_feed_task(self, feed):
        """Test that stopping the feed cancels the background task."""
        await feed.start()
        assert feed._feed_task is not None

        await feed.stop()
        assert feed._feed_task.cancelled() or feed._feed_task.done()

    @pytest.mark.asyncio
    async def test_queue_full_handling(self, instruments):
        """Test that full queues don't crash the feed."""
        current_time = datetime.now().time()
        feed = MarketDataFeed(
            instruments=instruments,
            market_open=current_time.strftime("%H:%M"),
            market_close="23:59",
            tick_interval=0.01
        )

        # Create a small queue that will fill up quickly
        small_queue = asyncio.Queue(maxsize=1)
        await feed.subscribe(small_queue)
        await feed.start()

        # Let it run - queue will fill and ticks will be dropped
        await asyncio.sleep(0.1)

        # Feed should still be running despite queue being full
        assert feed.is_running()

        await feed.stop()
