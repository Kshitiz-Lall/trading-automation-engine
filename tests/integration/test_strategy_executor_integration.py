"""
Integration tests for StrategyExecutor workflow.
"""

import pytest
import asyncio
from datetime import datetime

from src.execution.strategy_executor import StrategyExecutor
from src.execution.order_executor import OrderExecutor
from src.execution.risk_manager import RiskManager
from src.utils.condition_parser import ConditionParser
from src.models.strategy import Strategy
from src.models.market_tick import MarketTick
from src.models import StrategyState, ExitReason, OrderType


class TestStrategyExecutorIntegration:
    """Integration tests for StrategyExecutor workflow."""

    @pytest.fixture
    def order_executor(self):
        """Create OrderExecutor instance."""
        return OrderExecutor()

    @pytest.fixture
    def condition_parser(self):
        """Create ConditionParser instance."""
        return ConditionParser()

    @pytest.fixture
    def strategy(self):
        """Create a test strategy."""
        return Strategy(
            strategy_id="INT_S1",
            instrument="NIFTY",
            entry_condition="price > 20100",
            exit_condition="price < 20050 OR price > 20200",
            quantity=50,
            max_loss=2000.0,
            max_profit=3000.0,
            state=StrategyState.CREATED
        )

    @pytest.fixture
    def executor(self, strategy, order_executor, condition_parser):
        """Create StrategyExecutor instance."""
        return StrategyExecutor(
            strategy=strategy,
            order_executor=order_executor,
            condition_parser=condition_parser
        )

    @pytest.mark.asyncio
    async def test_full_strategy_lifecycle_entry_to_exit(
        self, executor, strategy, order_executor
    ):
        """Test complete strategy lifecycle from entry to exit."""
        # Initially in CREATED state
        assert strategy.state == StrategyState.CREATED

        # Send tick below entry condition - no action
        tick1 = MarketTick("NIFTY", 20050.0, datetime.now())
        await executor.process_tick(tick1)
        assert strategy.state == StrategyState.CREATED
        assert len(order_executor.get_all_orders()) == 0

        # Send tick meeting entry condition - enters position
        tick2 = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick2)
        assert strategy.state == StrategyState.OPEN
        assert strategy.entry_price == 20110.0
        assert len(order_executor.get_all_orders()) == 1
        assert order_executor.get_all_orders()[0].order_type == OrderType.BUY

        # Send tick within thresholds - stays open
        tick3 = MarketTick("NIFTY", 20120.0, datetime.now())
        await executor.process_tick(tick3)
        assert strategy.state == StrategyState.OPEN

        # Send tick meeting exit condition - exits position
        # Note: Exit condition is "price < 20050 OR price > 20200"
        tick4 = MarketTick("NIFTY", 20040.0, datetime.now())
        await executor.process_tick(tick4)
        assert strategy.state == StrategyState.CLOSED
        assert strategy.exit_price == 20040.0
        # Could be CONDITION_MET or STOP_LOSS depending on which triggers first
        assert strategy.exit_reason in [ExitReason.CONDITION_MET, ExitReason.STOP_LOSS]
        assert len(order_executor.get_all_orders()) == 2
        assert order_executor.get_all_orders()[1].order_type == OrderType.SELL

    @pytest.mark.asyncio
    async def test_strategy_stop_loss_triggers(
        self, executor, strategy, order_executor
    ):
        """Test that stop-loss triggers exit."""
        # Enter position
        tick1 = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick1)
        assert strategy.state == StrategyState.OPEN

        # Price drops significantly - should trigger stop-loss
        # max_loss is 2000, quantity is 50
        # So price drop of 40 points = 2000 loss
        tick2 = MarketTick("NIFTY", 20070.0, datetime.now())
        await executor.process_tick(tick2)

        assert strategy.state == StrategyState.CLOSED
        assert strategy.exit_reason == ExitReason.STOP_LOSS
        assert len(order_executor.get_all_orders()) == 2

    @pytest.mark.asyncio
    async def test_strategy_take_profit_triggers(
        self, executor, strategy, order_executor
    ):
        """Test that take-profit triggers exit."""
        # Enter position
        tick1 = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick1)
        assert strategy.state == StrategyState.OPEN

        # Price rises significantly - should trigger take-profit
        # max_profit is 3000, quantity is 50
        # So price increase of 60 points = 3000 profit
        tick2 = MarketTick("NIFTY", 20170.0, datetime.now())
        await executor.process_tick(tick2)

        assert strategy.state == StrategyState.CLOSED
        assert strategy.exit_reason == ExitReason.TARGET_HIT
        assert len(order_executor.get_all_orders()) == 2

    @pytest.mark.asyncio
    async def test_strategy_ignores_wrong_instrument(
        self, executor, strategy
    ):
        """Test that strategy ignores ticks for other instruments."""
        # Send tick for different instrument
        tick = MarketTick("BANKNIFTY", 45000.0, datetime.now())
        await executor.process_tick(tick)

        # Strategy should remain in CREATED state
        assert strategy.state == StrategyState.CREATED

    @pytest.mark.asyncio
    async def test_strategy_pnl_tracking(self, executor, strategy):
        """Test that PnL is tracked correctly during open position."""
        # Enter position at 20110
        tick1 = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick1)

        # Price moves up
        tick2 = MarketTick("NIFTY", 20130.0, datetime.now())
        await executor.process_tick(tick2)

        # PnL should be (20130 - 20110) * 50 = 1000
        assert strategy.current_pnl == pytest.approx(1000.0, rel=0.01)

        # Price moves down
        tick3 = MarketTick("NIFTY", 20100.0, datetime.now())
        await executor.process_tick(tick3)

        # PnL should be (20100 - 20110) * 50 = -500
        assert strategy.current_pnl == pytest.approx(-500.0, rel=0.01)

    @pytest.mark.asyncio
    async def test_force_close_open_position(
        self, executor, strategy, order_executor
    ):
        """Test force closing an open position."""
        # Enter position
        tick = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick)
        assert strategy.state == StrategyState.OPEN

        # Force close
        await executor.force_close("TEST_CLOSE")

        assert strategy.state == StrategyState.FORCE_CLOSED
        assert strategy.exit_reason == ExitReason.TIME_EXIT
        assert len(order_executor.get_all_orders()) == 2

    @pytest.mark.asyncio
    async def test_force_close_already_closed(self, executor, strategy):
        """Test that force close has no effect on already closed strategy."""
        # Enter and exit normally
        tick1 = MarketTick("NIFTY", 20110.0, datetime.now())
        await executor.process_tick(tick1)

        tick2 = MarketTick("NIFTY", 20040.0, datetime.now())
        await executor.process_tick(tick2)

        assert strategy.state == StrategyState.CLOSED

        # Try to force close
        await executor.force_close()

        # Should still be CLOSED, not FORCE_CLOSED
        assert strategy.state == StrategyState.CLOSED

    @pytest.mark.asyncio
    async def test_strategy_with_invalid_condition_fails(
        self, order_executor, condition_parser
    ):
        """Test that strategy with invalid condition fails."""
        bad_strategy = Strategy(
            strategy_id="BAD_S1",
            instrument="NIFTY",
            entry_condition="invalid syntax !!!",
            exit_condition="price < 20050",
            quantity=50,
            max_loss=2000.0,
            max_profit=3000.0
        )

        executor = StrategyExecutor(
            strategy=bad_strategy,
            order_executor=order_executor,
            condition_parser=condition_parser
        )

        # Strategy should be marked as FAILED during initialization
        assert bad_strategy.state == StrategyState.FAILED
        assert bad_strategy.error_message is not None

    @pytest.mark.asyncio
    async def test_concurrent_strategy_execution(
        self, order_executor, condition_parser
    ):
        """Test that multiple strategies can execute concurrently."""
        # Create multiple strategies with high profit targets to avoid early exit
        strategy1 = Strategy(
            strategy_id="CONCURRENT_S1",
            instrument="NIFTY",
            entry_condition="price > 20100",
            exit_condition="price < 20050",
            quantity=50,
            max_loss=5000.0,
            max_profit=10000.0
        )

        strategy2 = Strategy(
            strategy_id="CONCURRENT_S2",
            instrument="NIFTY",
            entry_condition="price > 20200",
            exit_condition="price < 20150",
            quantity=25,
            max_loss=5000.0,
            max_profit=10000.0
        )

        executor1 = StrategyExecutor(strategy1, order_executor, condition_parser)
        executor2 = StrategyExecutor(strategy2, order_executor, condition_parser)

        # Send ticks concurrently
        tick1 = MarketTick("NIFTY", 20110.0, datetime.now())
        tick2 = MarketTick("NIFTY", 20210.0, datetime.now())

        await asyncio.gather(
            executor1.process_tick(tick1),
            executor2.process_tick(tick1),
            executor1.process_tick(tick2),
            executor2.process_tick(tick2)
        )

        # Both strategies should have entered
        assert strategy1.state == StrategyState.OPEN
        assert strategy2.state == StrategyState.OPEN

        # Should have 2 BUY orders
        orders = order_executor.get_all_orders()
        assert len(orders) == 2
        assert all(order.order_type == OrderType.BUY for order in orders)
