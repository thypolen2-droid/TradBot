from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///data/tradbot.db"
    secret_key: str = ""
    rate_limit_per_minute: int = 120

    trading_mode: str = "paper"
    enable_real_trading: bool = False
    risk_per_trade_percent: float = 1.0
    max_trade_size_percent: float = 25.0
    stop_loss_percent: float = 1.0
    take_profit_percent: float = 2.0
    daily_loss_limit_percent: float = 3.0
    max_open_trades: int = 1
    paper_initial_balance: float = 10_000.0

    exchange_name: str = "binance"
    trading_symbols: list[str] = Field(default_factory=lambda: ["BTCUSDT", "ETHUSDT"])
    default_interval: str = "1m"

    binance_api_key: str = ""
    binance_api_secret: str = ""
    binance_encrypted_api_key: str = ""
    binance_encrypted_api_secret: str = ""
    binance_testnet: bool = False

    notifications_enabled: bool = True
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    push_webhook_url: str = ""

    @field_validator("trading_symbols", mode="before")
    @classmethod
    def parse_symbols(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [symbol.strip().upper() for symbol in value.split(",") if symbol.strip()]
        if isinstance(value, list):
            return [str(symbol).strip().upper() for symbol in value if str(symbol).strip()]
        raise TypeError("TRADING_SYMBOLS must be a comma-separated string or list")

    @field_validator("trading_mode")
    @classmethod
    def validate_trading_mode(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"paper", "real"}:
            raise ValueError("TRADING_MODE must be paper or real")
        return normalized

    @field_validator(
        "risk_per_trade_percent",
        "max_trade_size_percent",
        "stop_loss_percent",
        "take_profit_percent",
        "daily_loss_limit_percent",
    )
    @classmethod
    def validate_positive_percent(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("Risk percentages must be positive")
        return value

    @field_validator("max_open_trades")
    @classmethod
    def validate_max_open_trades(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MAX_OPEN_TRADES must be at least 1")
        return value

    @field_validator("paper_initial_balance")
    @classmethod
    def validate_paper_initial_balance(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("PAPER_INITIAL_BALANCE must be positive")
        return value

    @field_validator("rate_limit_per_minute")
    @classmethod
    def validate_rate_limit(cls, value: int) -> int:
        if value < 1:
            raise ValueError("RATE_LIMIT_PER_MINUTE must be at least 1")
        return value

    @property
    def sqlite_path(self) -> Path:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            raise ValueError("Only sqlite:/// DATABASE_URL values are supported in Phase 1")
        return Path(self.database_url.removeprefix(prefix))

    @property
    def real_trading_allowed(self) -> bool:
        return self.trading_mode == "real" and self.enable_real_trading


@lru_cache
def get_settings() -> Settings:
    return Settings()
