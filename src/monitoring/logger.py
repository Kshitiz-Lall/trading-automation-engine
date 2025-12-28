"""
Logging configuration for the trading automation engine.
"""

import logging
import sys
from datetime import datetime


class TradingFormatter(logging.Formatter):
    """
    Custom formatter for trading engine logs.

    Format: [HH:MM:SS][context] message
    """

    def format(self, record: logging.LogRecord) -> str:
        """
        Format log record with trading engine format.

        Args:
            record: Log record to format

        Returns:
            Formatted log string
        """
        # Get current time in HH:MM:SS format
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Extract strategy_id or context from record if available
        context = getattr(record, "strategy_id", getattr(record, "context", record.name))

        # Format: [HH:MM:SS][context] message
        formatted = f"[{timestamp}][{context}] {record.getMessage()}"

        # Add exception info if present
        if record.exc_info:
            formatted += "\n" + self.formatException(record.exc_info)

        return formatted


def setup_logging(log_level: str = "INFO") -> None:
    """
    Configure logging for the trading engine.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
    """
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))

    # Set custom formatter
    formatter = TradingFormatter()
    console_handler.setFormatter(formatter)

    # Add handler to root logger
    root_logger.addHandler(console_handler)


def get_logger(name: str) -> logging.LoggerAdapter:
    """
    Get a logger with custom context support.

    Args:
        name: Logger name (typically module name)

    Returns:
        Logger adapter that supports context parameter
    """
    base_logger = logging.getLogger(name)

    class ContextAdapter(logging.LoggerAdapter):
        """Logger adapter that adds context to log records."""

        def process(self, msg, kwargs):
            """Add context to log record."""
            extra = kwargs.get("extra", {})
            if "context" not in extra and hasattr(self, "extra"):
                extra["context"] = self.extra.get("context", self.logger.name)
            kwargs["extra"] = extra
            return msg, kwargs

    return ContextAdapter(base_logger, {})
