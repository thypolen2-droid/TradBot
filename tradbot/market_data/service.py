import logging
import time
from dataclasses import dataclass

from tradbot.config import Settings
from tradbot.market_data.binance import BinanceMarketDataClient, TickerEvent
from tradbot.market_data.timeframes import interval_to_milliseconds
from tradbot.storage.candles import Candle, get_candle_summary, upsert_candles
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.prices import PriceTick, store_price_tick


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FetchResult:
    symbol: str
    interval: str
    fetched: int
    stored: int


class MarketDataService:
    def __init__(self, settings: Settings, client: BinanceMarketDataClient | None = None) -> None:
        self.settings = settings
        self.client = client or BinanceMarketDataClient(settings)

    async def fetch_recent(self, symbol: str, interval: str, limit: int = 500) -> FetchResult:
        initialize_database(self.settings)
        active_symbol = symbol.upper()
        candles = await self.client.fetch_ohlcv(active_symbol, interval, limit=limit)
        stored = self._store_candles(candles)
        return FetchResult(symbol=active_symbol, interval=interval, fetched=len(candles), stored=stored)

    async def backfill_history(
        self,
        symbols: list[str],
        interval: str,
        days: int = 365,
        limit_per_request: int = 1000,
    ) -> list[FetchResult]:
        initialize_database(self.settings)
        end_time = int(time.time() * 1000)
        start_time = end_time - (days * 24 * 60 * 60 * 1000)
        interval_ms = interval_to_milliseconds(interval)
        results: list[FetchResult] = []

        for symbol in symbols:
            active_symbol = symbol.upper()
            cursor = start_time
            fetched_total = 0
            stored_total = 0

            while cursor < end_time:
                candles = await self.client.fetch_ohlcv(
                    active_symbol,
                    interval,
                    limit=limit_per_request,
                    start_time=cursor,
                    end_time=end_time,
                )
                if not candles:
                    break

                fetched_total += len(candles)
                stored_total += self._store_candles(candles)
                next_cursor = candles[-1].open_time + interval_ms
                if next_cursor <= cursor:
                    break
                cursor = next_cursor

                if len(candles) < limit_per_request:
                    break

            results.append(
                FetchResult(symbol=active_symbol, interval=interval, fetched=fetched_total, stored=stored_total)
            )
            logger.info(
                "Backfilled %s %s: fetched=%s stored=%s",
                active_symbol,
                interval,
                fetched_total,
                stored_total,
            )

        return results

    async def stream_and_store(self, symbols: list[str], max_events: int | None = None) -> int:
        initialize_database(self.settings)
        seen = 0
        async for event in self.client.stream_ticker([symbol.upper() for symbol in symbols]):
            self.store_ticker_event(event)
            seen += 1
            logger.info("Stored live price %s %.8f", event.symbol, event.price)
            if max_events is not None and seen >= max_events:
                break
        return seen

    def store_ticker_event(self, event: TickerEvent) -> None:
        tick = PriceTick(exchange="binance", symbol=event.symbol, price=event.price, event_time=event.event_time)
        with get_connection(self.settings) as connection:
            store_price_tick(connection, tick)

    def summarize_candles(self) -> list[dict[str, object]]:
        with get_connection(self.settings) as connection:
            return get_candle_summary(connection)

    def _store_candles(self, candles: list[Candle]) -> int:
        with get_connection(self.settings) as connection:
            return upsert_candles(connection, candles)
