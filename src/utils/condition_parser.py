"""
Condition parser for safe evaluation of strategy entry/exit conditions.
"""

import logging
from typing import Any, Dict

from simpleeval import simple_eval, EvalWithCompoundTypes

logger = logging.getLogger(__name__)


class ConditionParser:
    """
    Safely parses and evaluates strategy condition expressions.

    Uses simpleeval library to avoid eval() security risks while supporting
    comparison operators (>, <, >=, <=, ==) and logical operators (AND, OR).
    """

    def __init__(self):
        """Initialize the condition parser with safe operators."""
        self.evaluator = EvalWithCompoundTypes()

    def parse(self, expression: str) -> str:
        """
        Parse a condition expression (validation only).

        Args:
            expression: Boolean expression (e.g., "price > 20100")

        Returns:
            The same expression if valid

        Raises:
            ValueError: If expression is malformed or uses unsupported syntax
        """
        if not expression or not expression.strip():
            raise ValueError("Expression cannot be empty")

        # Test parse by evaluating with dummy context
        # Use actual time format to validate time comparisons
        try:
            self.evaluate(expression, {"price": 1.0, "time": "12:00"})
        except ValueError:
            # Try without time if it fails (might be price-only condition)
            try:
                self.evaluate(expression, {"price": 1.0})
            except Exception as e:
                raise ValueError(f"Invalid expression '{expression}': {e}")
        except Exception as e:
            raise ValueError(f"Invalid expression '{expression}': {e}")

        return expression

    def evaluate(self, expression: str, context: Dict[str, Any]) -> bool:
        """
        Evaluate a condition expression with given context.

        Args:
            expression: Boolean expression to evaluate
            context: Variable bindings (e.g., {"price": 20105, "time": "10:15"})

        Returns:
            True if condition met, False otherwise

        Raises:
            ValueError: If evaluation fails (missing variable, type error)
        """
        try:
            # Convert 'AND' and 'OR' to Python 'and'/'or' for simpleeval
            normalized_expr = expression.replace(" AND ", " and ").replace(" OR ", " or ")

            # Handle time comparisons by converting time strings if present
            import re
            eval_context = context.copy()

            # Convert unquoted time literals in expression to numeric format first
            def time_to_minutes(match):
                time_val = match.group(1)
                if ":" in time_val:
                    h, m = map(int, time_val.split(":"))
                    return str(h * 60 + m)
                return time_val

            # Replace all time patterns (quoted and unquoted) with numeric minutes
            # Pattern matches: 15:20 or "15:20" or '15:20'
            normalized_expr = re.sub(r'(\d{1,2}:\d{2})', time_to_minutes, normalized_expr)

            # Convert time variable in context if present
            if "time" in eval_context and isinstance(eval_context["time"], str):
                time_str = eval_context["time"]
                if ":" in time_str:
                    hours, minutes = map(int, time_str.split(":"))
                    eval_context["time"] = hours * 60 + minutes

            result = simple_eval(normalized_expr, names=eval_context)

            if not isinstance(result, bool):
                raise ValueError(f"Expression must evaluate to boolean, got {type(result)}")

            return result

        except NameError as e:
            raise ValueError(f"Missing variable in expression: {e}")
        except SyntaxError as e:
            raise ValueError(f"Syntax error in expression: {e}")
        except Exception as e:
            raise ValueError(f"Failed to evaluate expression '{expression}': {e}")
