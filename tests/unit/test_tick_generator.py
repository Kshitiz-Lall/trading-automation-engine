"""
Unit tests for TickGenerator.
"""

import pytest
from datetime import datetime

from src.market.tick_generator import TickGenerator


class TestTickGenerator:
    """Test cases for TickGenerator."""

    @pytest.fixture
    def generator(self):
        """Create a TickGenerator instance with default base price."""
        return TickGenerator(base_price=20100.0)

    def test_initialization(self, generator):
        """Test TickGenerator initialization."""
        assert generator.base_price == 20100.0
        assert generator.current_price == 20100.0
        assert generator.min_variation == 0.001
        assert generator.max_variation == 0.01

    def test_initialization_custom_variation(self):
        """Test TickGenerator with custom variation parameters."""
        generator = TickGenerator(
            base_price=20100.0,
            min_variation=0.005,
            max_variation=0.02
        )
        assert generator.min_variation == 0.005
        assert generator.max_variation == 0.02

    def test_initialization_invalid_base_price(self):
        """Test that negative base price raises ValueError."""
        with pytest.raises(ValueError, match="Base price must be positive"):
            TickGenerator(base_price=-1000.0)

    def test_initialization_zero_base_price(self):
        """Test that zero base price raises ValueError."""
        with pytest.raises(ValueError, match="Base price must be positive"):
            TickGenerator(base_price=0.0)

    def test_generate_tick_returns_market_tick(self, generator):
        """Test that generate_tick returns a MarketTick object."""
        tick = generator.generate_tick("NIFTY")

        assert tick.instrument == "NIFTY"
        assert tick.price > 0
        assert isinstance(tick.timestamp, datetime)

    def test_generate_tick_price_variation(self, generator):
        """Test that generated prices vary within expected range."""
        ticks = [generator.generate_tick("NIFTY") for _ in range(100)]

        # Check all prices are positive
        assert all(tick.price > 0 for tick in ticks)

        # Check that prices actually vary (not all the same)
        prices = [tick.price for tick in ticks]
        assert len(set(prices)) > 1

    def test_generate_tick_updates_current_price(self, generator):
        """Test that current_price is updated after generating tick."""
        initial_price = generator.current_price
        tick = generator.generate_tick("NIFTY")

        # Current price should be updated (rounded to 2 decimals in tick)
        assert round(generator.current_price, 2) == tick.price

    def test_generate_multiple_ticks_sequential(self, generator):
        """Test generating multiple ticks maintains price continuity."""
        ticks = [generator.generate_tick("NIFTY") for _ in range(10)]

        # Each tick's price should be based on the previous tick
        for i in range(1, len(ticks)):
            # Prices should be within reasonable variation of each other
            price_change = abs(ticks[i].price - ticks[i-1].price)
            max_expected_change = ticks[i-1].price * 0.01  # 1% max variation
            assert price_change <= max_expected_change * 1.1  # Small tolerance

    def test_reset_to_base_price(self, generator):
        """Test reset method returns price to base price."""
        # Generate some ticks to change current price
        for _ in range(10):
            generator.generate_tick("NIFTY")

        # Current price should have changed
        assert generator.current_price != generator.base_price

        # Reset
        generator.reset()
        assert generator.current_price == generator.base_price

    def test_set_price_manually(self, generator):
        """Test setting price manually."""
        generator.set_price(21000.0)
        assert generator.current_price == 21000.0

        tick = generator.generate_tick("NIFTY")
        # Next tick should be based on the manually set price
        assert abs(tick.price - 21000.0) <= 21000.0 * 0.01 * 1.1

    def test_set_price_invalid(self, generator):
        """Test that setting negative price raises ValueError."""
        with pytest.raises(ValueError, match="Price must be positive"):
            generator.set_price(-100.0)

    def test_set_price_zero(self, generator):
        """Test that setting zero price raises ValueError."""
        with pytest.raises(ValueError, match="Price must be positive"):
            generator.set_price(0.0)

    def test_generated_prices_stay_positive(self, generator):
        """Test that prices never go negative even with many iterations."""
        # Set a low price and generate many ticks
        generator.set_price(10.0)

        for _ in range(100):
            tick = generator.generate_tick("NIFTY")
            assert tick.price > 0

    def test_price_rounded_to_two_decimals(self, generator):
        """Test that generated prices are rounded to 2 decimal places."""
        ticks = [generator.generate_tick("NIFTY") for _ in range(20)]

        for tick in ticks:
            # Check that price has at most 2 decimal places
            price_str = str(tick.price)
            if '.' in price_str:
                decimals = len(price_str.split('.')[1])
                assert decimals <= 2

    def test_different_instruments(self, generator):
        """Test generating ticks for different instruments."""
        tick1 = generator.generate_tick("NIFTY")
        tick2 = generator.generate_tick("BANKNIFTY")
        tick3 = generator.generate_tick("FINNIFTY")

        assert tick1.instrument == "NIFTY"
        assert tick2.instrument == "BANKNIFTY"
        assert tick3.instrument == "FINNIFTY"
