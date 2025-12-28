"""
Market data feed for generating and broadcasting market ticks.
"""

import asyncio
import logging
from datetime import datetime, time
from typing import Dict, List

from src.market.tick_generator import TickGenerator
from src.models.market_tick import MarketTick

logger = logging.getLogger(__name__)


class MarketDataFeed:
    """
    Generates and broadcasts market data ticks asynchronously.

    Emits one tick per instrument every second during market hours.
    """

    def __init__(
        self,
        instruments: Dict[str, float],
        market_open: str,
        market_close: str,
        tick_interval: float = 1.0
    ):
        """
        Initialize market data feed.

        Args:
            instruments: Dict mapping instrument names to base prices
            market_open: Market opening time (HH:MM)
            market_close: Market closing time (HH:MM)
            tick_interval: Seconds between ticks (default 1.0)
        """
        self.instruments = instruments
        self.market_open = self._parse_time(market_open)
        self.market_close = self._parse_time(market_close)
        self.tick_interval = tick_interval

        # Create tick generators for each instrument
        self.generators: Dict[str, TickGenerator] = {
            instrument: TickGenerator(base_price)
            for instrument, base_price in instruments.items()
        }

        self.subscribers: List[asyncio.Queue] = []
        self.running = False
        self._feed_task = None

    def _parse_time(self, time_str: str) -> time:
        """Parse time string in HH:MM format."""
        hour, minute = map(int, time_str.split(":"))
        return time(hour, minute)

    def is_market_open(self) -> bool:
        """Check if current time is within market hours."""
        now = datetime.now().time()
        return self.market_open <= now <= self.market_close

    async def subscribe(self, queue: asyncio.Queue) -> None:
        """
        Subscribe to market data tick stream.

        Args:
            queue: Queue to receive MarketTick objects
        """
        self.subscribers.append(queue)
        logger.info(f"Subscriber added, total: {len(self.subscribers)}", extra={"context": "MARKET_FEED"})

    async def start(self) -> None:
        """Start the market data feed."""
        if self.running:
            raise RuntimeError("Market data feed is already running")

        self.running = True
        self._feed_task = asyncio.create_task(self._run_feed())
        logger.info("Market data feed started", extra={"context": "MARKET_FEED"})

    async def stop(self) -> None:
        """Stop the market data feed."""
        self.running = False

        if self._feed_task:
            self._feed_task.cancel()
            try:
                await self._feed_task
            except asyncio.CancelledError:
                pass

        logger.info("Market data feed stopped", extra={"context": "MARKET_FEED"})

    def is_running(self) -> bool:
        """Check if feed is currently running."""
        return self.running

    async def _run_feed(self) -> None:
        """Main feed loop - generate and broadcast ticks."""
        try:
            while self.running and self.is_market_open():
                # Generate tick for each instrument
                for instrument, generator in self.generators.items():
                    tick = generator.generate_tick(instrument)
                    await self._broadcast_tick(tick)

                # Wait for next tick interval
                await asyncio.sleep(self.tick_interval)

            # Market closed
            if self.running:
                logger.info("Market hours ended, stopping feed", extra={"context": "MARKET_FEED"})
                self.running = False

        except asyncio.CancelledError:
            logger.info("Feed task cancelled", extra={"context": "MARKET_FEED"})
            raise
        except Exception as e:
            logger.error(f"Error in market feed: {e}", extra={"context": "MARKET_FEED"})
            self.running = False
            raise

    async def _broadcast_tick(self, tick: MarketTick) -> None:
        """
        Broadcast tick to all subscribers.

        Args:
            tick: MarketTick to broadcast
        """
        for queue in self.subscribers:
            try:
                # Non-blocking put - if queue is full, skip this subscriber
                queue.put_nowait(tick)
            except asyncio.QueueFull:
                logger.warning(
                    f"Subscriber queue full, dropping tick for {tick.instrument}",
                    extra={"context": "MARKET_FEED"}
                )
            except Exception as e:
                logger.error(
                    f"Error broadcasting tick to subscriber: {e}",
                    extra={"context": "MARKET_FEED"}
                )
