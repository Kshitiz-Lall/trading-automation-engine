"""
Test data helpers and fixtures for unit and integration tests.
"""

from datetime import datetime
from typing import List

from src.models.market_tick import MarketTick
from src.models.strategy import Strategy
from src.models import StrategyState


def create_test_tick(
    instrument: str = "NIFTY",
    price: float = 20100.0,
    timestamp: datetime = None
) -> MarketTick:
    """
    Create a test market tick.

    Args:
        instrument: Instrument identifier
        price: Market price
        timestamp: Tick timestamp (defaults to now)

    Returns:
        MarketTick instance
    """
    if timestamp is None:
        timestamp = datetime.now()

    return MarketTick(
        instrument=instrument,
        price=price,
        timestamp=timestamp
    )


def create_test_strategy(
    strategy_id: str = "TEST_S1",
    instrument: str = "NIFTY",
    entry_condition: str = "price > 20000",
    exit_condition: str = "price < 19900",
    quantity: int = 10,
    max_loss: float = 500.0,
    max_profit: float = 1000.0
) -> Strategy:
    """
    Create a test strategy.

    Args:
        strategy_id: Strategy identifier
        instrument: Instrument to trade
        entry_condition: Entry condition expression
        exit_condition: Exit condition expression
        quantity: Trade quantity
        max_loss: Maximum loss threshold
        max_profit: Target profit threshold

    Returns:
        Strategy instance
    """
    return Strategy(
        strategy_id=strategy_id,
        instrument=instrument,
        entry_condition=entry_condition,
        exit_condition=exit_condition,
        quantity=quantity,
        max_loss=max_loss,
        max_profit=max_profit,
        state=StrategyState.CREATED
    )


def generate_tick_sequence(
    instrument: str,
    start_price: float,
    count: int,
    price_increment: float = 10.0
) -> List[MarketTick]:
    """
    Generate a sequence of market ticks with incrementing prices.

    Args:
        instrument: Instrument identifier
        start_price: Starting price
        count: Number of ticks to generate
        price_increment: Price increment per tick

    Returns:
        List of MarketTick instances
    """
    ticks = []
    current_price = start_price

    for i in range(count):
        tick = create_test_tick(
            instrument=instrument,
            price=current_price + (i * price_increment)
        )
        ticks.append(tick)

    return ticks
