"""
Health check module for system monitoring.
"""

from dataclasses import dataclass


@dataclass
class HealthStatus:
    """
    System health status.

    Attributes:
        status: "healthy" or "unhealthy"
        active_strategies: Number of active strategies
        failed_strategies: Number of failed strategies
        uptime_seconds: System uptime in seconds
        market_feed_active: Whether market feed is running
    """

    status: str
    active_strategies: int
    failed_strategies: int
    uptime_seconds: float
    market_feed_active: bool
