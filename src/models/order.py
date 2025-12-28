"""
Order model representing a trade execution.
"""

from dataclasses import dataclass
from datetime import datetime

from src.models import OrderType, OrderStatus


@dataclass
class Order:
    """
    Represents a simulated trade execution.

    Attributes:
        order_id: Unique order identifier
        strategy_id: Strategy that placed this order
        instrument: Instrument traded
        order_type: BUY or SELL
        price: Execution price
        quantity: Number of units
        timestamp: When order was executed
        status: Execution status (always FILLED in simulation)
    """

    order_id: str
    strategy_id: str
    instrument: str
    order_type: OrderType
    price: float
    quantity: int
    timestamp: datetime
    status: OrderStatus = OrderStatus.FILLED

    def __post_init__(self):
        """Validate order data."""
        if self.price <= 0:
            raise ValueError(f"Price must be positive, got {self.price}")
        if self.quantity <= 0:
            raise ValueError(f"Quantity must be positive, got {self.quantity}")
