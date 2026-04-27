from dataclasses import dataclass

from tradbot.config import Settings
from tradbot.security.crypto import decrypt_secret


@dataclass(frozen=True)
class ExchangeCredentials:
    api_key: str
    api_secret: str


def get_binance_credentials(settings: Settings) -> ExchangeCredentials:
    api_key = settings.binance_api_key
    api_secret = settings.binance_api_secret

    if settings.binance_encrypted_api_key:
        api_key = decrypt_secret(settings.binance_encrypted_api_key, settings.secret_key)
    if settings.binance_encrypted_api_secret:
        api_secret = decrypt_secret(settings.binance_encrypted_api_secret, settings.secret_key)

    return ExchangeCredentials(api_key=api_key, api_secret=api_secret)


def validate_real_trading_security(settings: Settings) -> list[str]:
    issues: list[str] = []
    credentials = get_binance_credentials(settings)
    if settings.real_trading_allowed and not settings.secret_key:
        issues.append("SECRET_KEY is required when real trading is enabled")
    if settings.real_trading_allowed and (not credentials.api_key or not credentials.api_secret):
        issues.append("Binance API key and secret are required for real trading")
    if settings.real_trading_allowed and not (
        settings.binance_encrypted_api_key and settings.binance_encrypted_api_secret
    ):
        issues.append("Encrypted Binance credentials are required for real trading")
    return issues
