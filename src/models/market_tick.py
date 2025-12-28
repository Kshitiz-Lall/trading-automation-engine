"""
MarketTick model representing a market data point.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class MarketTick:
    """
    Represents a single market data point.

    Attributes:
        instrument: Instrument identifier (e.g., "NIFTY", "BANKNIFTY")
        price: Current market price for the instrument
        timestamp: Time when tick was generated
    """

    instrument: str
    price: float
    timestamp: datetime

    def __post_init__(self):
        """Validate market tick data."""
        if self.price <= 0:
            raise ValueError(f"Price must be positive, got {self.price}")
        if not self.instrument:
            raise ValueError("Instrument cannot be empty")
