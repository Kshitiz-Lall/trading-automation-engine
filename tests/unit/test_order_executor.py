"""
Unit tests for OrderExecutor.
"""

import pytest
from datetime import datetime

from src.execution.order_executor import OrderExecutor
from src.models import OrderType, OrderStatus


class TestOrderExecutor:
    """Test cases for OrderExecutor."""

    @pytest.fixture
    def executor(self):
        """Create an OrderExecutor instance."""
        return OrderExecutor()

    @pytest.mark.asyncio
    async def test_execute_buy_order(self, executor):
        """Test executing a BUY order."""
        order = await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.BUY,
            price=20100.0,
            quantity=50
        )

        assert order.strategy_id == "S1"
        assert order.instrument == "NIFTY"
        assert order.order_type == OrderType.BUY
        assert order.price == 20100.0
        assert order.quantity == 50
        assert order.status == OrderStatus.FILLED
        assert order.order_id.startswith("ORD_S1_BUY_")

    @pytest.mark.asyncio
    async def test_execute_sell_order(self, executor):
        """Test executing a SELL order."""
        order = await executor.execute_order(
            strategy_id="S2",
            instrument="BANKNIFTY",
            order_type=OrderType.SELL,
            price=45000.0,
            quantity=25
        )

        assert order.strategy_id == "S2"
        assert order.instrument == "BANKNIFTY"
        assert order.order_type == OrderType.SELL
        assert order.price == 45000.0
        assert order.quantity == 25
        assert order.status == OrderStatus.FILLED

    @pytest.mark.asyncio
    async def test_order_added_to_ledger(self, executor):
        """Test that orders are added to the ledger."""
        await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.BUY,
            price=20100.0,
            quantity=50
        )

        orders = executor.get_all_orders()
        assert len(orders) == 1
        assert orders[0].strategy_id == "S1"

    @pytest.mark.asyncio
    async def test_get_orders_for_strategy(self, executor):
        """Test retrieving orders for a specific strategy."""
        # Execute orders for different strategies
        await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.BUY,
            price=20100.0,
            quantity=50
        )
        await executor.execute_order(
            strategy_id="S2",
            instrument="BANKNIFTY",
            order_type=OrderType.BUY,
            price=45000.0,
            quantity=25
        )
        await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.SELL,
            price=20150.0,
            quantity=50
        )

        # Get orders for S1
        s1_orders = await executor.get_orders_for_strategy("S1")
        assert len(s1_orders) == 2
        assert all(order.strategy_id == "S1" for order in s1_orders)

        # Get orders for S2
        s2_orders = await executor.get_orders_for_strategy("S2")
        assert len(s2_orders) == 1
        assert s2_orders[0].strategy_id == "S2"

    @pytest.mark.asyncio
    async def test_execute_order_invalid_price(self, executor):
        """Test that negative price raises ValueError."""
        with pytest.raises(ValueError, match="Price must be positive"):
            await executor.execute_order(
                strategy_id="S1",
                instrument="NIFTY",
                order_type=OrderType.BUY,
                price=-100.0,
                quantity=50
            )

    @pytest.mark.asyncio
    async def test_execute_order_zero_price(self, executor):
        """Test that zero price raises ValueError."""
        with pytest.raises(ValueError, match="Price must be positive"):
            await executor.execute_order(
                strategy_id="S1",
                instrument="NIFTY",
                order_type=OrderType.BUY,
                price=0.0,
                quantity=50
            )

    @pytest.mark.asyncio
    async def test_execute_order_invalid_quantity(self, executor):
        """Test that negative quantity raises ValueError."""
        with pytest.raises(ValueError, match="Quantity must be positive"):
            await executor.execute_order(
                strategy_id="S1",
                instrument="NIFTY",
                order_type=OrderType.BUY,
                price=20100.0,
                quantity=-50
            )

    @pytest.mark.asyncio
    async def test_execute_order_zero_quantity(self, executor):
        """Test that zero quantity raises ValueError."""
        with pytest.raises(ValueError, match="Quantity must be positive"):
            await executor.execute_order(
                strategy_id="S1",
                instrument="NIFTY",
                order_type=OrderType.BUY,
                price=20100.0,
                quantity=0
            )

    @pytest.mark.asyncio
    async def test_multiple_orders_different_timestamps(self, executor):
        """Test that multiple orders have different order IDs."""
        order1 = await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.BUY,
            price=20100.0,
            quantity=50
        )
        order2 = await executor.execute_order(
            strategy_id="S1",
            instrument="NIFTY",
            order_type=OrderType.SELL,
            price=20150.0,
            quantity=50
        )

        assert order1.order_id != order2.order_id
        assert order1.timestamp <= order2.timestamp

    @pytest.mark.asyncio
    async def test_get_orders_for_nonexistent_strategy(self, executor):
        """Test getting orders for a strategy with no orders."""
        orders = await executor.get_orders_for_strategy("NONEXISTENT")
        assert len(orders) == 0
        assert orders == []
