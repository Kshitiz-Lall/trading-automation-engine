"""
Order executor for simulated trade execution.
"""

import logging
import uuid
from datetime import datetime
from typing import List

from src.models.order import Order
from src.models import OrderType

logger = logging.getLogger(__name__)


class OrderExecutor:
    """
    Executes simulated orders and maintains order ledger.
    """

    def __init__(self):
        """Initialize order executor."""
        self.orders: List[Order] = []

    async def execute_order(
        self,
        strategy_id: str,
        instrument: str,
        order_type: OrderType,
        price: float,
        quantity: int
    ) -> Order:
        """
        Execute a simulated order.

        Args:
            strategy_id: Strategy placing the order
            instrument: Instrument to trade
            order_type: BUY or SELL
            price: Execution price
            quantity: Order quantity

        Returns:
            Created Order object with status FILLED

        Raises:
            ValueError: If order parameters are invalid
        """
        if price <= 0:
            raise ValueError(f"Price must be positive, got {price}")

        if quantity <= 0:
            raise ValueError(f"Quantity must be positive, got {quantity}")

        # Generate unique order ID
        order_id = f"ORD_{strategy_id}_{order_type.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

        # Create order (always FILLED in simulation)
        order = Order(
            order_id=order_id,
            strategy_id=strategy_id,
            instrument=instrument,
            order_type=order_type,
            price=price,
            quantity=quantity,
            timestamp=datetime.now()
        )

        # Add to ledger
        self.orders.append(order)

        # Log order execution
        logger.info(
            f"{order_type.value} @ {price}",
            extra={"context": strategy_id, "strategy_id": strategy_id}
        )

        return order

    async def get_orders_for_strategy(self, strategy_id: str) -> List[Order]:
        """
        Retrieve all orders for a strategy.

        Args:
            strategy_id: Strategy ID

        Returns:
            List of Order objects (may be empty)
        """
        return [order for order in self.orders if order.strategy_id == strategy_id]

    def get_all_orders(self) -> List[Order]:
        """Get all orders in the ledger."""
        return self.orders.copy()
