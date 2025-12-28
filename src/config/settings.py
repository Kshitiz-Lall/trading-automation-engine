"""
Settings management using pydantic and environment variables.
"""

import re
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Attributes:
        market_open: Market opening time in HH:MM format
        market_close: Market closing time in HH:MM format
        log_level: Logging level
        strategy_file: Path to strategy definitions JSON file
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    market_open: str = Field(
        default="09:15",
        description="Market opening time (HH:MM)"
    )

    market_close: str = Field(
        default="15:20",
        description="Market closing time (HH:MM)"
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Logging level"
    )

    strategy_file: str = Field(
        default="config/strategies.json",
        description="Path to strategy definitions file"
    )

    @field_validator("market_open", "market_close")
    @classmethod
    def validate_time_format(cls, v: str) -> str:
        """
        Validate time format is HH:MM.

        Args:
            v: Time string

        Returns:
            Validated time string

        Raises:
            ValueError: If time format is invalid
        """
        if not re.match(r"^([01]\d|2[0-3]):([0-5]\d)$", v):
            raise ValueError(f"Time must be in HH:MM format, got '{v}'")
        return v


# Global settings instance
settings = Settings()
