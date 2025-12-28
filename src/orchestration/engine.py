"""
Main trading engine orchestrator.
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List

from src.config.settings import settings
from src.config.strategy_loader import StrategyLoader
from src.execution.order_executor import OrderExecutor
from src.execution.strategy_executor import StrategyExecutor
from src.market.data_feed import MarketDataFeed
from src.models.strategy import Strategy
from src.models import StrategyState
from src.utils.condition_parser import ConditionParser

logger = logging.getLogger(__name__)


class TradingEngine:
    """
    Main trading engine coordinating all components.

    Manages strategy execution, market data feed, and system lifecycle.
    """

    def __init__(self):
        """Initialize trading engine."""
        self.strategies: List[Strategy] = []
        self.executors: List[StrategyExecutor] = []
        self.order_executor = OrderExecutor()
        self.condition_parser = ConditionParser()
        self.market_feed: MarketDataFeed = None
        self.strategy_tasks: List[asyncio.Task] = []
        self.running = False
        self.start_time: datetime = None

    async def start(self) -> None:
        """
        Start the trading engine.

        Loads strategies, initializes components, and starts execution.
        """
        logger.info("Starting Trading Automation Engine", extra={"context": "ENGINE"})
        self.start_time = datetime.now()

        # Load strategies
        try:
            self.strategies = StrategyLoader.load_strategies(settings.strategy_file)
            logger.info(
                f"Loaded {len(self.strategies)} strategies",
                extra={"context": "ENGINE"}
            )
        except Exception as e:
            logger.error(f"Failed to load strategies: {e}", extra={"context": "ENGINE"})
            raise

        # Create strategy executors
        for strategy in self.strategies:
            try:
                executor = StrategyExecutor(
                    strategy=strategy,
                    order_executor=self.order_executor,
                    condition_parser=self.condition_parser
                )
                self.executors.append(executor)
            except Exception as e:
                logger.error(
                    f"Failed to create executor for {strategy.strategy_id}: {e}",
                    extra={"context": "ENGINE"}
                )
                # Mark strategy as failed but continue with others
                strategy.state = StrategyState.FAILED
                strategy.error_message = str(e)

        # Determine unique instruments and their base prices
        instruments = self._get_instruments_with_prices()

        # Create market data feed
        self.market_feed = MarketDataFeed(
            instruments=instruments,
            market_open=settings.market_open,
            market_close=settings.market_close
        )

        logger.info(
            f"Market data feed initialized for {len(instruments)} instruments",
            extra={"context": "ENGINE"}
        )

        self.running = True

    async def run(self) -> None:
        """
        Run the trading engine until market close or shutdown.

        Coordinates market data feed and strategy execution.
        """
        if not self.running:
            raise RuntimeError("Engine not started. Call start() first.")

        try:
            # Start market data feed
            await self.market_feed.start()

            # Create strategy execution tasks
            for executor in self.executors:
                if executor.strategy.state != StrategyState.FAILED:
                    task = asyncio.create_task(
                        self._run_strategy(executor)
                    )
                    self.strategy_tasks.append(task)

            logger.info(
                f"Started {len(self.strategy_tasks)} strategy execution tasks",
                extra={"context": "ENGINE"}
            )

            # Wait for market feed to stop (market close) or manual shutdown
            while self.market_feed.is_running() and self.running:
                await asyncio.sleep(1)

            # Market closed or shutdown requested
            logger.info("Market closed or shutdown requested", extra={"context": "ENGINE"})
            await self.shutdown()

        except Exception as e:
            logger.error(f"Engine error: {e}", extra={"context": "ENGINE"}, exc_info=True)
            await self.shutdown()
            raise

    async def _run_strategy(self, executor: StrategyExecutor) -> None:
        """
        Run a single strategy executor.

        Args:
            executor: StrategyExecutor instance
        """
        strategy_id = executor.strategy.strategy_id

        # Create queue for this strategy
        tick_queue = asyncio.Queue(maxsize=100)

        # Subscribe to market feed
        await self.market_feed.subscribe(tick_queue)

        logger.info(f"Strategy execution started", extra={"context": strategy_id})

        try:
            while self.running:
                # Wait for next tick (with timeout to check running flag)
                try:
                    tick = await asyncio.wait_for(tick_queue.get(), timeout=2.0)
                    await executor.process_tick(tick)
                except asyncio.TimeoutError:
                    # No tick received, continue (allows checking running flag)
                    continue

        except asyncio.CancelledError:
            logger.info(f"Strategy task cancelled", extra={"context": strategy_id})
        except Exception as e:
            # Strategy-level error - isolate and continue
            logger.error(
                f"Strategy execution failed: {e}",
                extra={"context": strategy_id},
                exc_info=True
            )
            executor.strategy.state = StrategyState.FAILED
            executor.strategy.error_message = str(e)

    async def shutdown(self) -> None:
        """
        Gracefully shutdown the engine.

        Stops market feed, force-closes positions, and generates summary.
        """
        logger.info("Initiating shutdown...", extra={"context": "ENGINE"})
        self.running = False

        # Stop market data feed
        if self.market_feed:
            await self.market_feed.stop()

        # Force-close all open positions
        await self._force_close_positions()

        # Cancel all strategy tasks
        for task in self.strategy_tasks:
            if not task.done():
                task.cancel()

        # Wait for tasks to complete
        if self.strategy_tasks:
            await asyncio.gather(*self.strategy_tasks, return_exceptions=True)

        # Generate summary
        self._print_summary()

        logger.info("Shutdown complete", extra={"context": "ENGINE"})

    async def _force_close_positions(self) -> None:
        """Force-close all open positions."""
        close_tasks = []

        for executor in self.executors:
            if executor.strategy.is_open():
                close_tasks.append(executor.force_close("MARKET_CLOSE"))

        if close_tasks:
            logger.info(
                f"Force-closing {len(close_tasks)} open positions",
                extra={"context": "ENGINE"}
            )
            await asyncio.gather(*close_tasks, return_exceptions=True)

    def _print_summary(self) -> None:
        """Print final summary report."""
        total = len(self.strategies)
        completed = sum(1 for s in self.strategies if s.state == StrategyState.CLOSED)
        force_closed = sum(1 for s in self.strategies if s.state == StrategyState.FORCE_CLOSED)
        failed = sum(1 for s in self.strategies if s.state == StrategyState.FAILED)

        print("\n" + "=" * 50)
        print("=== SUMMARY ===")
        print(f"Total Strategies: {total}")
        print(f"Completed: {completed}")
        print(f"Force-Closed: {force_closed}")
        print(f"Failed: {failed}")
        print("=" * 50 + "\n")

    def _get_instruments_with_prices(self) -> Dict[str, float]:
        """
        Get unique instruments and their base prices.

        Returns:
            Dict mapping instrument names to base prices
        """
        # Default base prices for common instruments
        default_prices = {
            "NIFTY": 20100.0,
            "BANKNIFTY": 45000.0,
            "FINNIFTY": 19500.0,
        }

        instruments = {}
        for strategy in self.strategies:
            if strategy.instrument not in instruments:
                # Use default price if available, otherwise use 10000.0
                instruments[strategy.instrument] = default_prices.get(
                    strategy.instrument,
                    10000.0
                )

        return instruments

    def get_health(self) -> dict:
        """
        Get current engine health status.

        Returns:
            Health status dictionary
        """
        active = sum(
            1 for s in self.strategies
            if s.state in (StrategyState.CREATED, StrategyState.OPEN)
        )
        failed = sum(1 for s in self.strategies if s.state == StrategyState.FAILED)

        uptime = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0

        status = "healthy" if self.market_feed and self.market_feed.is_running() and failed < len(self.strategies) / 2 else "unhealthy"

        return {
            "status": status,
            "active_strategies": active,
            "failed_strategies": failed,
            "uptime_seconds": uptime,
            "market_feed_active": self.market_feed.is_running() if self.market_feed else False
        }
