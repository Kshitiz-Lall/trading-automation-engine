"""
Domain models for the trading automation engine.
"""

from enum import Enum


class StrategyState(Enum):
    """Strategy lifecycle states."""
    CREATED = "CREATED"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    FORCE_CLOSED = "FORCE_CLOSED"
    FAILED = "FAILED"


class ExitReason(Enum):
    """Reasons for exiting a strategy position."""
    CONDITION_MET = "CONDITION_MET"  # Exit condition evaluated to True
    STOP_LOSS = "STOP_LOSS"           # max_loss threshold breached
    TARGET_HIT = "TARGET_HIT"         # max_profit threshold reached
    TIME_EXIT = "TIME_EXIT"           # Market close force exit


class OrderType(Enum):
    """Types of orders."""
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(Enum):
    """Order execution status."""
    FILLED = "FILLED"


__all__ = [
    "StrategyState",
    "ExitReason",
    "OrderType",
    "OrderStatus",
]
