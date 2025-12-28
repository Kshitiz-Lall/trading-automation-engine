"""
Unit tests for Strategy model.
"""

import pytest
from datetime import datetime

from src.models.strategy import Strategy
from src.models import StrategyState, ExitReason


class TestStrategy:
    """Test cases for Strategy model."""

    @pytest.fixture
    def strategy(self):
        """Create a test strategy."""
        return Strategy(
            strategy_id="S1",
            instrument="NIFTY",
            entry_condition="price > 20100",
            exit_condition="price < 20050",
            quantity=50,
            max_loss=2000.0,
            max_profit=3000.0
        )

    def test_strategy_initial_state_is_created(self, strategy):
        """Test strategy initial state is CREATED."""
        assert strategy.state == StrategyState.CREATED
        assert strategy.is_created()
        assert not strategy.is_open()
        assert not strategy.is_closed()
        assert not strategy.is_failed()

    def test_strategy_transition_to_open(self, strategy):
        """Test strategy can transition to OPEN state."""
        strategy.state = StrategyState.OPEN
        strategy.entry_price = 20110.0
        strategy.entry_time = datetime.now()

        assert strategy.state == StrategyState.OPEN
        assert strategy.is_open()
        assert not strategy.is_created()
        assert strategy.entry_price == 20110.0
        assert strategy.entry_time is not None

    def test_strategy_transition_to_closed(self, strategy):
        """Test strategy can transition to CLOSED state."""
        # First open
        strategy.state = StrategyState.OPEN
        strategy.entry_price = 20110.0
        strategy.entry_time = datetime.now()

        # Then close
        strategy.state = StrategyState.CLOSED
        strategy.exit_price = 20045.0
        strategy.exit_time = datetime.now()
        strategy.exit_reason = ExitReason.CONDITION_MET

        assert strategy.state == StrategyState.CLOSED
        assert strategy.is_closed()
        assert not strategy.is_open()
        assert strategy.exit_price == 20045.0
        assert strategy.exit_reason == ExitReason.CONDITION_MET

    def test_strategy_transition_to_force_closed(self, strategy):
        """Test strategy can transition to FORCE_CLOSED state."""
        # First open
        strategy.state = StrategyState.OPEN
        strategy.entry_price = 20110.0
        strategy.entry_time = datetime.now()

        # Then force close
        strategy.state = StrategyState.FORCE_CLOSED
        strategy.exit_price = 20080.0
        strategy.exit_time = datetime.now()
        strategy.exit_reason = ExitReason.TIME_EXIT

        assert strategy.state == StrategyState.FORCE_CLOSED
        assert strategy.is_closed()
        assert strategy.exit_reason == ExitReason.TIME_EXIT

    def test_strategy_transition_to_failed(self, strategy):
        """Test strategy can transition to FAILED state."""
        strategy.state = StrategyState.FAILED
        strategy.error_message = "Invalid condition"

        assert strategy.state == StrategyState.FAILED
        assert strategy.is_failed()
        assert strategy.error_message == "Invalid condition"

    def test_strategy_current_pnl_tracking(self, strategy):
        """Test strategy can track current PnL."""
        strategy.state = StrategyState.OPEN
        strategy.entry_price = 20100.0
        strategy.current_pnl = 1500.0

        assert strategy.current_pnl == 1500.0

    def test_strategy_with_all_fields(self):
        """Test strategy with all fields populated."""
        now = datetime.now()
        strategy = Strategy(
            strategy_id="S2",
            instrument="BANKNIFTY",
            entry_condition="price > 45000",
            exit_condition="price < 44500",
            quantity=25,
            max_loss=5000.0,
            max_profit=10000.0,
            state=StrategyState.CLOSED,
            entry_price=45100.0,
            entry_time=now,
            exit_price=44450.0,
            exit_time=now,
            exit_reason=ExitReason.STOP_LOSS,
            current_pnl=-1625.0
        )

        assert strategy.strategy_id == "S2"
        assert strategy.instrument == "BANKNIFTY"
        assert strategy.state == StrategyState.CLOSED
        assert strategy.entry_price == 45100.0
        assert strategy.exit_price == 44450.0
        assert strategy.exit_reason == ExitReason.STOP_LOSS
        assert strategy.current_pnl == -1625.0
