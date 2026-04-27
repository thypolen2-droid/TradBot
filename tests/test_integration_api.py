from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tradbot.api.app import create_app
from tradbot.config import Settings
from tradbot.storage.candles import Candle, upsert_candles
from tradbot.storage.database import get_connection, initialize_database


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'integration.db'}",
        paper_initial_balance=1000.0,
        default_interval="1h",
        notifications_enabled=True,
    )


def seed_candles(settings: Settings, count: int = 240) -> None:
    initialize_database(settings)
    price = 100.0
    candles: list[Candle] = []
    for index in range(count):
        price += 0.08 if index % 5 else -0.15
        candles.append(
            Candle(
                exchange="binance",
                symbol="BTCUSDT",
                interval="1h",
                open_time=index,
                close_time=index + 1,
                open=price - 0.1,
                high=price + 0.4,
                low=price - 0.4,
                close=price,
                volume=100 + (index % 20),
            )
        )
    with get_connection(settings) as connection:
        upsert_candles(connection, candles)


@pytest.mark.integration
def test_api_paper_trade_notification_ai_and_backtest_flow(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    seed_candles(settings)
    client = TestClient(create_app(settings))

    assert client.get("/").status_code == 200

    risk = client.post(
        "/risk/check",
        json={"symbol": "BTCUSDT", "side": "BUY", "entry_price": 100.0, "wallet_balance": 1000.0},
    ).json()
    assert risk["decision"] == "APPROVED"

    opened = client.post(
        "/trading/paper/buy",
        json={"symbol": "BTCUSDT", "entry_price": 100.0, "reason": "integration open"},
    ).json()
    assert opened["status"] == "FILLED"
    assert opened["trade_id"] is not None

    closed = client.post(
        "/trading/paper/close",
        json={"trade_id": opened["trade_id"], "exit_price": 102.0, "reason": "integration close"},
    ).json()
    assert closed["status"] == "CLOSED"
    assert closed["realized_pnl"] > 0

    events = client.get("/notifications/events").json()
    assert events
    assert events[0]["event_type"] == "trade_executed"

    backtest = client.post("/backtest/run", json={"symbol": "BTCUSDT", "interval": "1h", "limit": 240}).json()
    assert backtest["candles"] == 240
    assert "profit" in backtest
    assert "max_drawdown" in backtest

    dataset = client.post("/ai/dataset", json={"symbol": "BTCUSDT", "interval": "1h", "limit": 240}).json()
    assert dataset["rows"] > 0

    signal = client.get("/strategy/signal/BTCUSDT?interval=1h&limit=240").json()
    assert signal["action"] in {"BUY", "SELL", "HOLD"}


@pytest.mark.integration
def test_api_emergency_stop_blocks_paper_trade(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    client = TestClient(create_app(settings))

    stop_status = client.post("/risk/emergency-stop/true").json()
    rejected = client.post("/trading/paper/buy", json={"symbol": "BTCUSDT", "entry_price": 100.0}).json()

    assert stop_status["emergency_stop"] is True
    assert rejected["status"] == "REJECTED"
    assert rejected["reason"] == "Emergency stop is enabled"
