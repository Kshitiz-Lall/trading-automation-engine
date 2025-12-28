"""
Strategy loader for loading and validating strategy definitions from JSON.
"""

import json
import logging
from pathlib import Path
from typing import List

from src.models.strategy import Strategy
from src.models import StrategyState

logger = logging.getLogger(__name__)


class StrategyLoader:
    """Loads and validates strategy definitions from JSON file."""

    @staticmethod
    def load_strategies(file_path: str) -> List[Strategy]:
        """
        Load strategies from JSON file.

        Args:
            file_path: Path to strategies JSON file

        Returns:
            List of validated Strategy objects

        Raises:
            FileNotFoundError: If strategy file doesn't exist
            ValueError: If JSON is invalid or strategies are malformed
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"Strategy file not found: {file_path}")

        try:
            with open(path, "r") as f:
                data = json.load(f)

            if not isinstance(data, list):
                raise ValueError("Strategy file must contain a JSON array")

            strategies = []
            for idx, strategy_data in enumerate(data):
                try:
                    strategy = StrategyLoader._parse_strategy(strategy_data)
                    strategies.append(strategy)
                except Exception as e:
                    logger.error(f"Failed to parse strategy at index {idx}: {e}")
                    raise ValueError(f"Invalid strategy at index {idx}: {e}")

            logger.info(f"Loaded {len(strategies)} strategies from {file_path}")
            return strategies

        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in strategy file: {e}")

    @staticmethod
    def _parse_strategy(data: dict) -> Strategy:
        """
        Parse a single strategy from dictionary.

        Args:
            data: Strategy dictionary from JSON

        Returns:
            Strategy object

        Raises:
            ValueError: If required fields are missing or invalid
        """
        required_fields = [
            "strategy_id",
            "instrument",
            "entry_condition",
            "exit_condition",
            "quantity",
            "max_loss",
            "max_profit"
        ]

        for field in required_fields:
            if field not in data:
                raise ValueError(f"Missing required field: {field}")

        # Validate numeric fields
        if data["quantity"] <= 0:
            raise ValueError(f"Quantity must be positive, got {data['quantity']}")

        if data["max_loss"] <= 0:
            raise ValueError(f"max_loss must be positive, got {data['max_loss']}")

        if data["max_profit"] <= 0:
            raise ValueError(f"max_profit must be positive, got {data['max_profit']}")

        # Validate string fields
        if not data["strategy_id"].strip():
            raise ValueError("strategy_id cannot be empty")

        if not data["instrument"].strip():
            raise ValueError("instrument cannot be empty")

        if not data["entry_condition"].strip():
            raise ValueError("entry_condition cannot be empty")

        if not data["exit_condition"].strip():
            raise ValueError("exit_condition cannot be empty")

        return Strategy(
            strategy_id=data["strategy_id"],
            instrument=data["instrument"],
            entry_condition=data["entry_condition"],
            exit_condition=data["exit_condition"],
            quantity=data["quantity"],
            max_loss=data["max_loss"],
            max_profit=data["max_profit"],
            state=StrategyState.CREATED
        )
