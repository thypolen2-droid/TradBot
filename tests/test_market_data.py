import asyncio
from pathlib import Path

import pytest

from tradbot.config import Settings
from tradbot.market_data.service import MarketDataService
from tradbot.market_data.timeframes import interval_to_milliseconds
from tradbot.storage.candles import Candle, list_candles, normalize_candle, upsert_candles
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.prices import PriceTick, get_latest_prices, store_price_tick


class FakeMarketDataClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int | None, int | None]] = []

    async def fetch_ohlcv(
        self,
        symbol: str,
        interval: str,
        limit: int = 500,
        start_time: int | None = None,
        end_time: int | None = None,
    ) -> list[Candle]:
        self.calls.append((symbol, interval, start_time, end_time))
        if len(self.calls) > 2:
            return []
        base_open_time = start_time or 0
        count = 2 if len(self.calls) == 1 else 1
        return [
            Candle(
                exchange="binance",
                symbol=symbol,
                interval=interval,
                open_time=base_open_time + (index * 60_000),
                close_time=base_open_time + (index * 60_000) + 59_999,
                open=100.0,
                high=110.0,
                low=90.0,
                close=105.0,
                volume=12.5,
                quote_volume=1_250.0,
                trade_count=42,
            )
            for index in range(count)
        ]


def test_interval_to_milliseconds() -> None:
    assert interval_to_milliseconds("1m") == 60_000
    assert interval_to_milliseconds("1h") == 3_600_000

    with pytest.raises(ValueError):
        interval_to_milliseconds("2w")


def test_candles_are_normalized(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}")
    initialize_database(settings)

    candle = Candle(
        exchange="binance",
        symbol="BTCUSDT",
        interval="1m",
        open_time=1,
        close_time=60_000,
        open=10,
        high=11,
        low=9,
        close=10.5,
        volume=100,
    )
    with get_connection(settings) as connection:
        upsert_candles(connection, [candle])
        rows = list_candles(connection, "BTCUSDT", "1m")

    normalized = normalize_candle(rows[0])
    assert normalized["symbol"] == "BTCUSDT"
    assert normalized["open"] == 10.0
    assert normalized["volume"] == 100.0


def test_latest_price_storage(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}")
    initialize_database(settings)

    with get_connection(settings) as connection:
        store_price_tick(connection, PriceTick("binance", "ETHUSDT", 2500.0, 100))
        store_price_tick(connection, PriceTick("binance", "ETHUSDT", 2501.0, 200))
        prices = get_latest_prices(connection)

    assert prices == [
        {
            "exchange": "binance",
            "symbol": "ETHUSDT",
            "price": 2501.0,
            "event_time": 200,
            "updated_at": prices[0]["updated_at"],
        }
    ]


def test_backfill_paginates_and_stores(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}")
    fake_client = FakeMarketDataClient()
    service = MarketDataService(settings, client=fake_client)  # type: ignore[arg-type]

    results = asyncio.run(service.backfill_history(["BTCUSDT"], "1m", days=1, limit_per_request=2))

    assert len(fake_client.calls) == 2
    assert results[0].symbol == "BTCUSDT"
    assert results[0].fetched == 3
    with get_connection(settings) as connection:
        rows = list_candles(connection, "BTCUSDT", "1m")
    assert len(rows) == 3
