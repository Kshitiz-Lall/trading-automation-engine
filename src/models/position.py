"""
Position model representing an active trade position.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Position:
    """
    Represents an active trade position for a strategy.

    Attributes:
        strategy_id: ID of the strategy this position belongs to
        instrument: Instrument being traded
        entry_price: Price at which position was entered
        quantity: Number of units in position
        current_price: Latest market price (updated each tick)
        entry_time: When position was opened
    """

    strategy_id: str
    instrument: str
    entry_price: float
    quantity: int
    current_price: float
    entry_time: datetime

    @property
    def unrealized_pnl(self) -> float:
        """
        Calculate current unrealized profit/loss.

        Returns:
            Unrealized PnL: (current_price - entry_price) * quantity
        """
        return (self.current_price - self.entry_price) * self.quantity

    def update_price(self, new_price: float) -> None:
        """
        Update current price for PnL calculation.

        Args:
            new_price: New market price
        """
        if new_price <= 0:
            raise ValueError(f"Price must be positive, got {new_price}")
        self.current_price = new_price
