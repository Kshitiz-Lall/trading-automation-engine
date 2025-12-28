"""
Tick generator for creating realistic market data.
"""

import random
from datetime import datetime

from src.models.market_tick import MarketTick


class TickGenerator:
    """
    Generates realistic market data ticks with random price variation.

    Attributes:
        base_price: Base price for the instrument
        min_variation: Minimum price variation percentage (default 0.001 = 0.1%)
        max_variation: Maximum price variation percentage (default 0.01 = 1%)
    """

    def __init__(
        self,
        base_price: float,
        min_variation: float = 0.001,
        max_variation: float = 0.01
    ):
        """
        Initialize tick generator.

        Args:
            base_price: Starting base price for the instrument
            min_variation: Minimum variation as decimal (0.001 = 0.1%)
            max_variation: Maximum variation as decimal (0.01 = 1%)
        """
        if base_price <= 0:
            raise ValueError(f"Base price must be positive, got {base_price}")

        self.base_price = base_price
        self.current_price = base_price
        self.min_variation = min_variation
        self.max_variation = max_variation

    def generate_tick(self, instrument: str) -> MarketTick:
        """
        Generate a market tick with random price variation.

        Args:
            instrument: Instrument identifier

        Returns:
            MarketTick with randomly varied price
        """
        # Random variation between min and max
        variation_pct = random.uniform(self.min_variation, self.max_variation)

        # Random direction (up or down)
        direction = random.choice([-1, 1])

        # Apply variation to current price
        price_change = self.current_price * variation_pct * direction
        new_price = self.current_price + price_change

        # Ensure price stays positive
        if new_price <= 0:
            new_price = self.current_price * (1 + self.min_variation)

        # Update current price for next tick
        self.current_price = new_price

        return MarketTick(
            instrument=instrument,
            price=round(new_price, 2),
            timestamp=datetime.now()
        )

    def reset(self) -> None:
        """Reset current price to base price."""
        self.current_price = self.base_price

    def set_price(self, price: float) -> None:
        """
        Set current price manually (useful for testing).

        Args:
            price: New current price
        """
        if price <= 0:
            raise ValueError(f"Price must be positive, got {price}")
        self.current_price = price
