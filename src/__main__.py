"""
Main entry point for the trading automation engine.
"""

import asyncio
import argparse
import json
import logging
import signal
import sys

from src.config.settings import settings
from src.monitoring.logger import setup_logging
from src.orchestration.engine import TradingEngine

logger = logging.getLogger(__name__)


# Global engine instance for signal handling
engine_instance = None


def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.info("Received shutdown signal", extra={"context": "MAIN"})
    if engine_instance:
        asyncio.create_task(engine_instance.shutdown())


async def main() -> int:
    """
    Main async entry point.

    Returns:
        Exit code (0 for success, 1 for error)
    """
    global engine_instance

    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Trading Automation Engine")
    parser.add_argument(
        "--health",
        action="store_true",
        help="Query health status and exit"
    )
    args = parser.parse_args()

    # Setup logging
    setup_logging(settings.log_level)

    # Health check mode
    if args.health:
        if engine_instance is None:
            print(json.dumps({"error": "Engine not running"}, indent=2))
            return 1

        health = engine_instance.get_health()
        print(json.dumps(health, indent=2))
        return 0

    # Normal execution mode
    try:
        logger.info(
            f"Starting Trading Automation Engine",
            extra={"context": "MAIN"}
        )
        logger.info(
            f"Configuration: MARKET_OPEN={settings.market_open}, "
            f"MARKET_CLOSE={settings.market_close}, "
            f"LOG_LEVEL={settings.log_level}",
            extra={"context": "MAIN"}
        )

        # Create engine
        engine = TradingEngine()
        engine_instance = engine

        # Register signal handlers
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)

        # Start and run engine
        await engine.start()
        await engine.run()

        return 0

    except KeyboardInterrupt:
        logger.info("Interrupted by user", extra={"context": "MAIN"})
        if engine_instance:
            await engine_instance.shutdown()
        return 0

    except Exception as e:
        logger.error(f"Fatal error: {e}", extra={"context": "MAIN"}, exc_info=True)
        if engine_instance:
            await engine_instance.shutdown()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
