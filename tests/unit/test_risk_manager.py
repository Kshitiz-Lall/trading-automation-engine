"""
Unit tests for RiskManager.
"""

import pytest

from src.execution.risk_manager import RiskManager
from src.models.position import Position
from src.models import ExitReason
from datetime import datetime


class TestRiskManager:
    """Test cases for RiskManager."""

    @pytest.fixture
    def risk_manager(self):
        """Create a RiskManager instance."""
        return RiskManager(max_loss=2000.0, max_profit=3000.0)

    @pytest.fixture
    def position(self):
        """Create a test position."""
        return Position(
            strategy_id="S1",
            instrument="NIFTY",
            entry_price=20100.0,
            quantity=50,
            current_price=20100.0,
            entry_time=datetime.now()
        )

    def test_calculate_pnl_profit(self, risk_manager):
        """Test PnL calculation with profit."""
        pnl = risk_manager.calculate_pnl(
            entry_price=20100.0,
            current_price=20150.0,
            quantity=50
        )
        assert pnl == 2500.0  # (20150 - 20100) * 50

    def test_calculate_pnl_loss(self, risk_manager):
        """Test PnL calculation with loss."""
        pnl = risk_manager.calculate_pnl(
            entry_price=20100.0,
            current_price=20050.0,
            quantity=50
        )
        assert pnl == -2500.0  # (20050 - 20100) * 50

    def test_calculate_pnl_zero(self, risk_manager):
        """Test PnL calculation when price unchanged."""
        pnl = risk_manager.calculate_pnl(
            entry_price=20100.0,
            current_price=20100.0,
            quantity=50
        )
        assert pnl == 0.0

    def test_monitor_position_within_thresholds(self, risk_manager, position):
        """Test monitoring position within risk thresholds returns None."""
        position.update_price(20120.0)  # Small profit
        result = risk_manager.monitor_position(position, 20120.0)
        assert result is None

    def test_monitor_position_stop_loss_triggered(self, risk_manager, position):
        """Test monitoring position triggers STOP_LOSS."""
        # Price drops enough to breach max_loss of 2000
        # Entry: 20100, need loss > 2000
        # (current - entry) * quantity <= -2000
        # (current - 20100) * 50 <= -2000
        # current <= 20100 - 40 = 20060
        position.update_price(20059.0)
        result = risk_manager.monitor_position(position, 20059.0)
        assert result == ExitReason.STOP_LOSS

    def test_monitor_position_target_hit(self, risk_manager, position):
        """Test monitoring position triggers TARGET_HIT."""
        # Price rises enough to reach max_profit of 3000
        # (current - entry) * quantity >= 3000
        # (current - 20100) * 50 >= 3000
        # current >= 20100 + 60 = 20160
        position.update_price(20160.0)
        result = risk_manager.monitor_position(position, 20160.0)
        assert result == ExitReason.TARGET_HIT

    def test_monitor_position_exact_stop_loss(self, risk_manager, position):
        """Test monitoring at exact stop loss threshold."""
        # Exactly at max_loss = -2000
        # (current - 20100) * 50 = -2000
        # current = 20060
        position.update_price(20060.0)
        result = risk_manager.monitor_position(position, 20060.0)
        assert result == ExitReason.STOP_LOSS

    def test_monitor_position_exact_target(self, risk_manager, position):
        """Test monitoring at exact target profit threshold."""
        # Exactly at max_profit = 3000
        # (current - 20100) * 50 = 3000
        # current = 20160
        position.update_price(20160.0)
        result = risk_manager.monitor_position(position, 20160.0)
        assert result == ExitReason.TARGET_HIT

    def test_calculate_pnl_large_quantity(self, risk_manager):
        """Test PnL calculation with large quantity."""
        pnl = risk_manager.calculate_pnl(
            entry_price=45000.0,
            current_price=44500.0,
            quantity=100
        )
        assert pnl == -50000.0  # (44500 - 45000) * 100
