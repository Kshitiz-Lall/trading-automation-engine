"""
Risk manager for monitoring positions and enforcing risk thresholds.
"""

import logging
from typing import Optional

from src.models.position import Position
from src.models import ExitReason

logger = logging.getLogger(__name__)


class RiskManager:
    """
    Monitors positions and enforces risk thresholds.

    Attributes:
        max_loss: Maximum acceptable loss threshold
        max_profit: Target profit threshold
    """

    def __init__(self, max_loss: float, max_profit: float):
        """
        Initialize risk manager.

        Args:
            max_loss: Maximum loss threshold (positive value)
            max_profit: Target profit threshold (positive value)
        """
        if max_loss <= 0:
            raise ValueError(f"max_loss must be positive, got {max_loss}")

        if max_profit <= 0:
            raise ValueError(f"max_profit must be positive, got {max_profit}")

        self.max_loss = max_loss
        self.max_profit = max_profit

    def calculate_pnl(
        self,
        entry_price: float,
        current_price: float,
        quantity: int
    ) -> float:
        """
        Calculate unrealized PnL.

        Args:
            entry_price: Price at position entry
            current_price: Current market price
            quantity: Position size

        Returns:
            Unrealized PnL: (current_price - entry_price) * quantity
        """
        if entry_price <= 0 or current_price <= 0:
            logger.warning(f"Invalid prices: entry={entry_price}, current={current_price}")
            return 0.0

        if quantity <= 0:
            logger.warning(f"Invalid quantity: {quantity}")
            return 0.0

        return (current_price - entry_price) * quantity

    def monitor_position(
        self,
        position: Position,
        current_price: float
    ) -> Optional[ExitReason]:
        """
        Monitor position for risk threshold breaches.

        Args:
            position: Current position to monitor
            current_price: Latest market price

        Returns:
            ExitReason if threshold breached, None otherwise
        """
        try:
            # Calculate current PnL
            pnl = self.calculate_pnl(
                entry_price=position.entry_price,
                current_price=current_price,
                quantity=position.quantity
            )

            # Check stop-loss threshold
            if pnl <= -self.max_loss:
                logger.debug(
                    f"Stop-loss triggered: PnL={pnl:.2f}, threshold=-{self.max_loss}",
                    extra={"context": position.strategy_id}
                )
                return ExitReason.STOP_LOSS

            # Check take-profit threshold
            if pnl >= self.max_profit:
                logger.debug(
                    f"Target hit: PnL={pnl:.2f}, threshold={self.max_profit}",
                    extra={"context": position.strategy_id}
                )
                return ExitReason.TARGET_HIT

            # Within thresholds
            return None

        except Exception as e:
            logger.error(
                f"Error monitoring position: {e}",
                extra={"context": position.strategy_id}
            )
            # Fail-safe: trigger stop-loss on error
            return ExitReason.STOP_LOSS
