"""
Unit tests for StrategyLoader.
"""

import pytest
import json
import tempfile
from pathlib import Path

from src.config.strategy_loader import StrategyLoader
from src.models import StrategyState


class TestStrategyLoader:
    """Test cases for StrategyLoader."""

    @pytest.fixture
    def valid_strategy_data(self):
        """Create valid strategy data."""
        return [
            {
                "strategy_id": "S1",
                "instrument": "NIFTY",
                "entry_condition": "price > 20100",
                "exit_condition": "price < 20050 OR time >= 15:20",
                "quantity": 50,
                "max_loss": 2000.0,
                "max_profit": 3000.0
            },
            {
                "strategy_id": "S2",
                "instrument": "BANKNIFTY",
                "entry_condition": "price > 45000",
                "exit_condition": "price < 44500",
                "quantity": 25,
                "max_loss": 1500.0,
                "max_profit": 2500.0
            }
        ]

    @pytest.fixture
    def temp_strategy_file(self, valid_strategy_data):
        """Create a temporary strategy file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(valid_strategy_data, f)
            temp_path = f.name
        yield temp_path
        Path(temp_path).unlink()

    def test_load_strategies_success(self, temp_strategy_file):
        """Test loading strategies from valid JSON file."""
        strategies = StrategyLoader.load_strategies(temp_strategy_file)

        assert len(strategies) == 2
        assert strategies[0].strategy_id == "S1"
        assert strategies[0].instrument == "NIFTY"
        assert strategies[0].quantity == 50
        assert strategies[0].state == StrategyState.CREATED
        assert strategies[1].strategy_id == "S2"
        assert strategies[1].instrument == "BANKNIFTY"

    def test_load_strategies_file_not_found(self):
        """Test loading from non-existent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError, match="Strategy file not found"):
            StrategyLoader.load_strategies("nonexistent_file.json")

    def test_load_strategies_invalid_json(self):
        """Test loading invalid JSON raises ValueError."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Invalid JSON"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_not_array(self):
        """Test loading non-array JSON raises ValueError."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({"not": "an array"}, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="must contain a JSON array"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_missing_required_field(self):
        """Test loading strategy with missing required field raises ValueError."""
        invalid_data = [{
            "strategy_id": "S1",
            "instrument": "NIFTY",
            # Missing entry_condition
            "exit_condition": "price < 20050",
            "quantity": 50,
            "max_loss": 2000.0,
            "max_profit": 3000.0
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Missing required field"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_invalid_quantity(self):
        """Test loading strategy with invalid quantity raises ValueError."""
        invalid_data = [{
            "strategy_id": "S1",
            "instrument": "NIFTY",
            "entry_condition": "price > 20100",
            "exit_condition": "price < 20050",
            "quantity": -50,  # Invalid
            "max_loss": 2000.0,
            "max_profit": 3000.0
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Quantity must be positive"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_invalid_max_loss(self):
        """Test loading strategy with invalid max_loss raises ValueError."""
        invalid_data = [{
            "strategy_id": "S1",
            "instrument": "NIFTY",
            "entry_condition": "price > 20100",
            "exit_condition": "price < 20050",
            "quantity": 50,
            "max_loss": -2000.0,  # Invalid
            "max_profit": 3000.0
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="max_loss must be positive"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_empty_strategy_id(self):
        """Test loading strategy with empty strategy_id raises ValueError."""
        invalid_data = [{
            "strategy_id": "  ",  # Empty after strip
            "instrument": "NIFTY",
            "entry_condition": "price > 20100",
            "exit_condition": "price < 20050",
            "quantity": 50,
            "max_loss": 2000.0,
            "max_profit": 3000.0
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="strategy_id cannot be empty"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_empty_condition(self):
        """Test loading strategy with empty condition raises ValueError."""
        invalid_data = [{
            "strategy_id": "S1",
            "instrument": "NIFTY",
            "entry_condition": "",  # Empty
            "exit_condition": "price < 20050",
            "quantity": 50,
            "max_loss": 2000.0,
            "max_profit": 3000.0
        }]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_data, f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="entry_condition cannot be empty"):
                StrategyLoader.load_strategies(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_load_strategies_validates_all_fields(self, temp_strategy_file):
        """Test that loaded strategies have all expected fields populated."""
        strategies = StrategyLoader.load_strategies(temp_strategy_file)

        for strategy in strategies:
            assert strategy.strategy_id is not None
            assert strategy.instrument is not None
            assert strategy.entry_condition is not None
            assert strategy.exit_condition is not None
            assert strategy.quantity > 0
            assert strategy.max_loss > 0
            assert strategy.max_profit > 0
            assert strategy.state == StrategyState.CREATED
            assert strategy.entry_price is None
            assert strategy.exit_price is None
