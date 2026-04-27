from pathlib import Path

from fastapi.testclient import TestClient

from tradbot.ai.retrain import AutoRetrainService
from tradbot.analytics.service import AnalyticsService
from tradbot.api.app import create_app
from tradbot.config import Settings
from tradbot.market_data.multipair import MultiPairService
from tradbot.storage.candles import Candle, upsert_candles
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.trades import close_trade, create_open_trade
from tradbot.strategy.comparison import StrategyComparisonService


def make_settings(tmp_path: Path) -> Settings:
    return Settings(database_url=f"sqlite:///{tmp_path / 'enhancements.db'}", default_interval="1h")


def seed_candles(settings: Settings, symbol: str = "BTCUSDT", count: int = 240) -> None:
    initialize_database(settings)
    price = 100.0
    candles: list[Candle] = []
    for index in range(count):
        price += 0.06 if index % 4 else -0.12
        candles.append(
            Candle(
                exchange="binance",
                symbol=symbol,
                interval="1h",
                open_time=index,
                close_time=index + 1,
                open=price - 0.1,
                high=price + 0.3,
                low=price - 0.3,
                close=price,
                volume=100 + (index % 12),
            )
        )
    with get_connection(settings) as connection:
        upsert_candles(connection, candles)


def seed_closed_trade(settings: Settings) -> None:
    initialize_database(settings)
    with get_connection(settings) as connection:
        trade_id = create_open_trade(
            connection,
            "binance",
            "BTCUSDT",
            "paper",
            "BUY",
            1.0,
            100.0,
            99.0,
            102.0,
            "seed",
        )
        close_trade(connection, trade_id, 103.0, 3.0, "seed close")


def test_strategy_comparison_and_multi_pair(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    seed_candles(settings, "BTCUSDT")
    seed_candles(settings, "ETHUSDT")

    comparison = StrategyComparisonService(settings).compare("BTCUSDT", "1h", limit=240)
    pairs = MultiPairService(settings).analyze(["BTCUSDT", "ETHUSDT"], "1h", limit=240)

    assert {row["strategy"] for row in comparison} == {"conservative", "balanced", "aggressive"}
    assert len(pairs) == 2
    assert all(row["symbol"] in {"BTCUSDT", "ETHUSDT"} for row in pairs)


def test_auto_retrain_skips_when_not_enough_rows(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)

    results = AutoRetrainService(settings).run(["BTCUSDT"], "1h", min_rows=50)

    assert results[0]["trained"] is False
    assert results[0]["rows"] == 0


def test_advanced_analytics_summary(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    seed_closed_trade(settings)

    summary = AnalyticsService(settings).paper_summary()

    assert summary["closed_trades"] == 1
    assert summary["winning_trades"] == 1
    assert summary["realized_pnl"] == 3.0
    assert summary["by_symbol"]["BTCUSDT"]["trades"] == 1


def test_enhancement_api_routes(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    seed_candles(settings)
    client = TestClient(create_app(settings))

    assert client.get("/analytics/paper").status_code == 200
    assert client.post("/strategy/compare", json={"symbol": "BTCUSDT", "interval": "1h", "limit": 240}).status_code == 200
    assert client.post("/market/multi-pair", json={"symbols": ["BTCUSDT"], "interval": "1h", "limit": 240}).status_code == 200
    assert client.post("/ai/auto-retrain", json={"symbols": ["BTCUSDT"], "interval": "1h", "limit": 240}).status_code == 200
