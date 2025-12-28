"""
Unit tests for ConditionParser.
"""

import pytest

from src.utils.condition_parser import ConditionParser


class TestConditionParser:
    """Test cases for ConditionParser."""

    @pytest.fixture
    def parser(self):
        """Create a ConditionParser instance."""
        return ConditionParser()

    def test_parse_valid_simple_condition(self, parser):
        """Test parsing a simple valid condition."""
        expression = "price > 20100"
        result = parser.parse(expression)
        assert result == expression

    def test_parse_valid_compound_condition(self, parser):
        """Test parsing a compound condition with OR."""
        expression = "price < 20050 OR time >= 15:20"
        result = parser.parse(expression)
        assert result == expression

    def test_parse_valid_and_condition(self, parser):
        """Test parsing a condition with AND."""
        expression = "price > 20000 AND price < 21000"
        result = parser.parse(expression)
        assert result == expression

    def test_parse_empty_expression(self, parser):
        """Test parsing empty expression raises ValueError."""
        with pytest.raises(ValueError, match="Expression cannot be empty"):
            parser.parse("")

    def test_parse_whitespace_only(self, parser):
        """Test parsing whitespace-only expression raises ValueError."""
        with pytest.raises(ValueError, match="Expression cannot be empty"):
            parser.parse("   ")

    def test_parse_invalid_syntax(self, parser):
        """Test parsing invalid syntax raises ValueError."""
        with pytest.raises(ValueError, match="Invalid expression"):
            parser.parse("price > >")

    def test_evaluate_price_greater_than_true(self, parser):
        """Test evaluating price > condition returns True."""
        expression = "price > 20100"
        context = {"price": 20105, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_price_greater_than_false(self, parser):
        """Test evaluating price > condition returns False."""
        expression = "price > 20100"
        context = {"price": 20095, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is False

    def test_evaluate_price_less_than(self, parser):
        """Test evaluating price < condition."""
        expression = "price < 20050"
        context = {"price": 20045, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_or_condition_first_true(self, parser):
        """Test evaluating OR condition when first part is true."""
        expression = "price < 20050 OR time >= 15:20"
        context = {"price": 20045, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_or_condition_second_true(self, parser):
        """Test evaluating OR condition when second part is true."""
        expression = "price < 20050 OR time >= 15:20"
        context = {"price": 20080, "time": "15:20"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_or_condition_both_false(self, parser):
        """Test evaluating OR condition when both parts are false."""
        expression = "price < 20050 OR time >= 15:20"
        context = {"price": 20080, "time": "14:00"}
        result = parser.evaluate(expression, context)
        assert result is False

    def test_evaluate_and_condition(self, parser):
        """Test evaluating AND condition."""
        expression = "price > 20000 AND price < 21000"
        context = {"price": 20500, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_missing_variable(self, parser):
        """Test evaluating with missing variable raises ValueError."""
        expression = "price > 20100"
        context = {"time": "10:15"}  # Missing 'price'
        with pytest.raises(ValueError, match="Failed to evaluate expression"):
            parser.evaluate(expression, context)

    def test_evaluate_equality(self, parser):
        """Test evaluating equality condition."""
        expression = "price == 20100"
        context = {"price": 20100, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_greater_equal(self, parser):
        """Test evaluating >= condition."""
        expression = "price >= 20100"
        context = {"price": 20100, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True

    def test_evaluate_less_equal(self, parser):
        """Test evaluating <= condition."""
        expression = "price <= 20100"
        context = {"price": 20100, "time": "10:15"}
        result = parser.evaluate(expression, context)
        assert result is True
