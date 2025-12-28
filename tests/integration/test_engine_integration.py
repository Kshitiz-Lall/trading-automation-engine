"""
Integration tests for TradingEngine orchestration.
"""

import pytest
import asyncio
import json
import tempfile
from pathlib import Path

from src.orchestration.engine import TradingEngine
from src.models import StrategyState


class TestTradingEngineIntegration:
    """Integration tests for TradingEngine."""

    @pytest.fixture
    def strategy_file(self):
        """Create a temporary strategy file."""
        strategies = [
            {
                "strategy_id": "ENGINE_S1",
                "instrument": "NIFTY",
                "entry_condition": "price > 20100",
                "exit_condition": "price > 20200",
                "quantity": 50,
                "max_loss": 2000.0,
                "max_profit": 3000.0
            },
            {
                "strategy_id": "ENGINE_S2",
                "instrument": "NIFTY",
                "entry_condition": "price > 20150",
                "exit_condition": "price < 20100",
                "quantity": 25,
                "max_loss": 1000.0,
                "max_profit": 1500.0
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(strategies, f)
            temp_path = f.name

        yield temp_path
        Path(temp_path).unlink()

    @pytest.mark.asyncio
    async def test_engine_initialization(self, strategy_file, monkeypatch):
        """Test that engine initializes correctly."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        assert len(engine.strategies) == 2
        assert len(engine.executors) == 2
        assert engine.market_feed is not None
        assert engine.running

        await engine.shutdown()

    @pytest.mark.asyncio
    async def test_engine_loads_strategies(self, strategy_file, monkeypatch):
        """Test that engine loads strategies from file."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        # Verify strategies loaded
        strategy_ids = {s.strategy_id for s in engine.strategies}
        assert "ENGINE_S1" in strategy_ids
        assert "ENGINE_S2" in strategy_ids

        # All strategies should start in CREATED state
        assert all(s.state == StrategyState.CREATED for s in engine.strategies)

        await engine.shutdown()

    @pytest.mark.asyncio
    async def test_engine_creates_executors(self, strategy_file, monkeypatch):
        """Test that engine creates executors for all strategies."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        # Should have one executor per strategy
        assert len(engine.executors) == len(engine.strategies)

        # Each executor should have the right strategy
        for executor in engine.executors:
            assert executor.strategy in engine.strategies

        await engine.shutdown()

    @pytest.mark.asyncio
    async def test_engine_shutdown_closes_positions(self, strategy_file, monkeypatch):
        """Test that engine shutdown force-closes open positions."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        # Manually open a position for testing
        if engine.strategies:
            engine.strategies[0].state = StrategyState.OPEN
            engine.strategies[0].entry_price = 20110.0

        # Shutdown should force-close
        await engine.shutdown()

        # Strategy should be force-closed
        assert engine.strategies[0].state == StrategyState.FORCE_CLOSED

    @pytest.mark.asyncio
    async def test_engine_get_health(self, strategy_file, monkeypatch):
        """Test engine health check."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        health = engine.get_health()

        assert "status" in health
        assert "active_strategies" in health
        assert "failed_strategies" in health
        assert "uptime_seconds" in health
        assert "market_feed_active" in health

        assert isinstance(health["active_strategies"], int)
        assert isinstance(health["failed_strategies"], int)
        assert health["uptime_seconds"] >= 0

        await engine.shutdown()

    @pytest.mark.asyncio
    async def test_engine_handles_strategy_failure(self, monkeypatch):
        """Test that engine continues running even if one strategy fails."""
        # Create a strategy file with one invalid strategy
        strategies = [
            {
                "strategy_id": "GOOD_S1",
                "instrument": "NIFTY",
                "entry_condition": "price > 20100",
                "exit_condition": "price < 20050",
                "quantity": 50,
                "max_loss": 2000.0,
                "max_profit": 3000.0
            },
            {
                "strategy_id": "BAD_S1",
                "instrument": "NIFTY",
                "entry_condition": "invalid !!! syntax",
                "exit_condition": "price < 20050",
                "quantity": 50,
                "max_loss": 2000.0,
                "max_profit": 3000.0
            }
        ]

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(strategies, f)
            temp_path = f.name

        try:
            monkeypatch.setenv("STRATEGY_FILE", temp_path)

            from src.config.settings import settings
            settings.strategy_file = temp_path

            engine = TradingEngine()
            await engine.start()

            # Engine should start despite one failed strategy
            assert len(engine.strategies) == 2

            # One strategy should be failed
            failed_count = sum(1 for s in engine.strategies if s.state == StrategyState.FAILED)
            assert failed_count == 1

            # One strategy should be created
            created_count = sum(1 for s in engine.strategies if s.state == StrategyState.CREATED)
            assert created_count == 1

            await engine.shutdown()

        finally:
            Path(temp_path).unlink()

    @pytest.mark.asyncio
    async def test_engine_gets_instruments_with_prices(self, strategy_file, monkeypatch):
        """Test that engine extracts unique instruments with base prices."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        instruments = engine._get_instruments_with_prices()

        # Should have NIFTY from both strategies
        assert "NIFTY" in instruments
        assert instruments["NIFTY"] == 20100.0  # Default NIFTY price

        await engine.shutdown()

    @pytest.mark.asyncio
    async def test_engine_summary_report(self, strategy_file, monkeypatch, capsys):
        """Test that engine generates summary report on shutdown."""
        monkeypatch.setenv("STRATEGY_FILE", strategy_file)

        from src.config.settings import settings
        settings.strategy_file = strategy_file

        engine = TradingEngine()
        await engine.start()

        # Manually set some strategy states for testing
        if len(engine.strategies) >= 2:
            engine.strategies[0].state = StrategyState.CLOSED
            engine.strategies[1].state = StrategyState.FORCE_CLOSED

        await engine.shutdown()

        # Check that summary was printed
        captured = capsys.readouterr()
        assert "=== SUMMARY ===" in captured.out
        assert "Total Strategies:" in captured.out
        assert "Completed:" in captured.out
        assert "Force-Closed:" in captured.out
