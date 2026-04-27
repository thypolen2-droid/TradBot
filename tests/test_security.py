import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tradbot.api.app import create_app
from tradbot.config import Settings
from tradbot.security.credentials import get_binance_credentials, validate_real_trading_security
from tradbot.security.crypto import decrypt_secret, encrypt_secret, generate_secret_key
from tradbot.trading.binance import BinanceTradingClient


def test_encrypt_decrypt_secret_round_trip() -> None:
    secret_key = generate_secret_key()
    encrypted = encrypt_secret("api-secret", secret_key)

    assert encrypted != "api-secret"
    assert decrypt_secret(encrypted, secret_key) == "api-secret"


def test_decrypt_rejects_tampered_secret() -> None:
    secret_key = generate_secret_key()
    encrypted = encrypt_secret("api-secret", secret_key)
    tampered = encrypted[:-2] + "xx"

    with pytest.raises(ValueError):
        decrypt_secret(tampered, secret_key)


def test_binance_credentials_prefer_encrypted_values() -> None:
    secret_key = generate_secret_key()
    settings = Settings(
        secret_key=secret_key,
        binance_api_key="plain-key",
        binance_api_secret="plain-secret",
        binance_encrypted_api_key=encrypt_secret("encrypted-key", secret_key),
        binance_encrypted_api_secret=encrypt_secret("encrypted-secret", secret_key),
    )

    credentials = get_binance_credentials(settings)

    assert credentials.api_key == "encrypted-key"
    assert credentials.api_secret == "encrypted-secret"


def test_real_trading_requires_encrypted_credentials(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'security.db'}",
        trading_mode="real",
        enable_real_trading=True,
        secret_key=generate_secret_key(),
        binance_api_key="plain-key",
        binance_api_secret="plain-secret",
    )

    issues = validate_real_trading_security(settings)

    assert "Encrypted Binance credentials are required for real trading" in issues


def test_binance_real_client_rejects_plain_credentials(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'security.db'}",
        trading_mode="real",
        enable_real_trading=True,
        secret_key=generate_secret_key(),
        binance_api_key="plain-key",
        binance_api_secret="plain-secret",
    )

    with pytest.raises(RuntimeError):
        asyncio.run(BinanceTradingClient(settings).get_account())


def test_api_rejects_invalid_trade_input(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'security.db'}")
    client = TestClient(create_app(settings))

    response = client.post("/trading/paper/buy", json={"symbol": "bad-symbol", "entry_price": -1})

    assert response.status_code == 422


def test_rate_limiter_blocks_excess_requests(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'security.db'}", rate_limit_per_minute=2)
    client = TestClient(create_app(settings))

    assert client.get("/health").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/health").status_code == 429


def test_security_status_endpoint(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'security.db'}", secret_key="secret")
    client = TestClient(create_app(settings))

    response = client.get("/security/status")

    assert response.status_code == 200
    assert response.json()["withdrawals_supported"] is False
