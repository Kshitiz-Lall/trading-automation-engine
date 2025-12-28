"""
Strategy model representing a trading strategy.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from src.models import StrategyState, ExitReason


@dataclass
class Strategy:
    """
    Represents a trading strategy with its configuration and state.

    Attributes:
        strategy_id: Unique identifier for the strategy
        instrument: Traded instrument (e.g., "NIFTY", "BANKNIFTY")
        entry_condition: Boolean expression for entry (e.g., "price > 20100")
        exit_condition: Boolean expression for exit (e.g., "price < 20050 OR time >= 15:20")
        quantity: Number of units to trade
        max_loss: Maximum acceptable loss in currency units
        max_profit: Target profit to automatically exit
        state: Current lifecycle state
        entry_price: Price at which position was entered (set when OPEN)
        entry_time: Timestamp of position entry (set when OPEN)
        exit_price: Price at which position was exited (set when CLOSED/FORCE_CLOSED)
        exit_time: Timestamp of position exit (set when CLOSED/FORCE_CLOSED)
        exit_reason: Reason for position exit (set when CLOSED/FORCE_CLOSED)
        current_pnl: Current unrealized profit/loss (calculated for OPEN)
        error_message: Error details if strategy failed (set when FAILED)
    """

    strategy_id: str
    instrument: str
    entry_condition: str
    exit_condition: str
    quantity: int
    max_loss: float
    max_profit: float
    state: StrategyState = field(default=StrategyState.CREATED)
    entry_price: Optional[float] = None
    entry_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_reason: Optional[ExitReason] = None
    current_pnl: Optional[float] = None
    error_message: Optional[str] = None

    def is_open(self) -> bool:
        """Check if strategy has an open position."""
        return self.state == StrategyState.OPEN

    def is_created(self) -> bool:
        """Check if strategy is in created state (not yet entered)."""
        return self.state == StrategyState.CREATED

    def is_closed(self) -> bool:
        """Check if strategy is closed (CLOSED or FORCE_CLOSED)."""
        return self.state in (StrategyState.CLOSED, StrategyState.FORCE_CLOSED)

    def is_failed(self) -> bool:
        """Check if strategy has failed."""
        return self.state == StrategyState.FAILED
