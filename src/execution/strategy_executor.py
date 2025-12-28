"""
Strategy executor for evaluating conditions and executing trades.
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional

from src.execution.order_executor import OrderExecutor
from src.execution.risk_manager import RiskManager
from src.models.market_tick import MarketTick
from src.models.position import Position
from src.models.strategy import Strategy
from src.models import StrategyState, ExitReason, OrderType
from src.utils.condition_parser import ConditionParser

logger = logging.getLogger(__name__)


class StrategyExecutor:
    """
    Executes a single trading strategy.

    Evaluates entry/exit conditions and manages strategy lifecycle.
    """

    def __init__(
        self,
        strategy: Strategy,
        order_executor: OrderExecutor,
        condition_parser: ConditionParser,
        risk_manager: Optional[RiskManager] = None
    ):
        """
        Initialize strategy executor.

        Args:
            strategy: Strategy to execute
            order_executor: Order executor for placing trades
            condition_parser: Parser for evaluating conditions
            risk_manager: Optional risk manager (created from strategy if not provided)
        """
        self.strategy = strategy
        self.order_executor = order_executor
        self.condition_parser = condition_parser
        self.position: Optional[Position] = None

        # Create risk manager from strategy thresholds
        if risk_manager is None:
            self.risk_manager = RiskManager(
                max_loss=strategy.max_loss,
                max_profit=strategy.max_profit
            )
        else:
            self.risk_manager = risk_manager

        # Validate and parse conditions at initialization
        try:
            self.condition_parser.parse(strategy.entry_condition)
            self.condition_parser.parse(strategy.exit_condition)
        except Exception as e:
            logger.error(
                f"Invalid condition: {e}",
                extra={"context": strategy.strategy_id, "strategy_id": strategy.strategy_id}
            )
            self.strategy.state = StrategyState.FAILED
            self.strategy.error_message = f"Condition parse error: {e}"

    async def process_tick(self, tick: MarketTick) -> None:
        """
        Process a market data tick for this strategy.

        Args:
            tick: Market data tick to evaluate

        Raises:
            Exception: Caught internally, strategy marked as FAILED
        """
        # Only process ticks for our instrument
        if tick.instrument != self.strategy.instrument:
            return

        # Don't process if strategy is closed or failed
        if self.strategy.is_closed() or self.strategy.is_failed():
            return

        try:
            # Prepare context for condition evaluation
            context = {
                "price": tick.price,
                "time": tick.timestamp.strftime("%H:%M")
            }

            # CREATED state: check entry condition
            if self.strategy.is_created():
                await self._check_entry(tick, context)

            # OPEN state: check exit condition
            elif self.strategy.is_open():
                # Update position price
                if self.position:
                    self.position.update_price(tick.price)
                    self.strategy.current_pnl = self.position.unrealized_pnl

                await self._check_exit(tick, context)

        except Exception as e:
            # Isolate failure to this strategy
            logger.error(
                f"Strategy execution failed: {e}",
                extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id},
                exc_info=True
            )
            self.strategy.state = StrategyState.FAILED
            self.strategy.error_message = str(e)

    async def _check_entry(self, tick: MarketTick, context: dict) -> None:
        """
        Check if entry condition is met.

        Args:
            tick: Current market tick
            context: Evaluation context
        """
        try:
            if self.condition_parser.evaluate(self.strategy.entry_condition, context):
                # Entry condition met - place BUY order
                await self.order_executor.execute_order(
                    strategy_id=self.strategy.strategy_id,
                    instrument=self.strategy.instrument,
                    order_type=OrderType.BUY,
                    price=tick.price,
                    quantity=self.strategy.quantity
                )

                # Transition to OPEN state
                self.strategy.state = StrategyState.OPEN
                self.strategy.entry_price = tick.price
                self.strategy.entry_time = tick.timestamp

                # Create position
                self.position = Position(
                    strategy_id=self.strategy.strategy_id,
                    instrument=self.strategy.instrument,
                    entry_price=tick.price,
                    quantity=self.strategy.quantity,
                    current_price=tick.price,
                    entry_time=tick.timestamp
                )

                logger.info(
                    f"ENTRY @ {tick.price}",
                    extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id}
                )

        except Exception as e:
            logger.error(
                f"Entry evaluation failed: {e}",
                extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id}
            )
            raise

    async def _check_exit(self, tick: MarketTick, context: dict) -> None:
        """
        Check if exit condition is met (including risk thresholds).

        Args:
            tick: Current market tick
            context: Evaluation context
        """
        try:
            # First check risk thresholds (higher priority)
            if self.position:
                risk_exit = self.risk_manager.monitor_position(self.position, tick.price)
                if risk_exit:
                    # Risk threshold breached - exit immediately
                    await self._exit_position(tick.price, risk_exit)
                    return

            # Then check exit condition
            if self.condition_parser.evaluate(self.strategy.exit_condition, context):
                # Exit condition met - place SELL order
                await self._exit_position(tick.price, ExitReason.CONDITION_MET)

        except Exception as e:
            logger.error(
                f"Exit evaluation failed: {e}",
                extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id}
            )
            raise

    async def _exit_position(self, exit_price: float, exit_reason: ExitReason) -> None:
        """
        Exit the current position.

        Args:
            exit_price: Price at which to exit
            exit_reason: Reason for exit
        """
        if not self.strategy.is_open():
            return

        # Place SELL order
        await self.order_executor.execute_order(
            strategy_id=self.strategy.strategy_id,
            instrument=self.strategy.instrument,
            order_type=OrderType.SELL,
            price=exit_price,
            quantity=self.strategy.quantity
        )

        # Transition to CLOSED state
        self.strategy.state = StrategyState.CLOSED
        self.strategy.exit_price = exit_price
        self.strategy.exit_time = datetime.now()
        self.strategy.exit_reason = exit_reason

        # Calculate final PnL
        if self.position:
            self.position.update_price(exit_price)
            self.strategy.current_pnl = self.position.unrealized_pnl

        logger.info(
            f"EXIT @ {exit_price} | {exit_reason.value}",
            extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id}
        )

        # Clear position
        self.position = None

    async def force_close(self, reason: str = "MARKET_CLOSE") -> None:
        """
        Force close the strategy position.

        Args:
            reason: Reason for force close
        """
        if not self.strategy.is_open():
            return

        # Use current position price for force close
        exit_price = self.position.current_price if self.position else self.strategy.entry_price

        # Place SELL order
        await self.order_executor.execute_order(
            strategy_id=self.strategy.strategy_id,
            instrument=self.strategy.instrument,
            order_type=OrderType.SELL,
            price=exit_price,
            quantity=self.strategy.quantity
        )

        # Transition to FORCE_CLOSED state
        self.strategy.state = StrategyState.FORCE_CLOSED
        self.strategy.exit_price = exit_price
        self.strategy.exit_time = datetime.now()
        self.strategy.exit_reason = ExitReason.TIME_EXIT

        # Calculate final PnL
        if self.position:
            self.strategy.current_pnl = self.position.unrealized_pnl

        logger.info(
            f"EXIT @ {exit_price} | {reason}",
            extra={"context": self.strategy.strategy_id, "strategy_id": self.strategy.strategy_id}
        )

        # Clear position
        self.position = None

    def get_state(self) -> StrategyState:
        """Get current strategy state."""
        return self.strategy.state

    def get_pnl(self) -> Optional[float]:
        """Get current unrealized PnL."""
        return self.strategy.current_pnl if self.strategy.is_open() else None
