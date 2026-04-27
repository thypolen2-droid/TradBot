import json
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
import websockets

from tradbot.config import Settings
from tradbot.storage.candles import Candle


BINANCE_SPOT_BASE_URL = "https://api.binance.com"
BINANCE_SPOT_TESTNET_BASE_URL = "https://testnet.binance.vision"
BINANCE_STREAM_BASE_URL = "wss://stream.binance.com:9443/ws"
BINANCE_TESTNET_STREAM_BASE_URL = "wss://testnet.binance.vision/ws"


@dataclass(frozen=True)
class TickerEvent:
    symbol: str
    price: float
    event_time: int


class BinanceMarketDataClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = BINANCE_SPOT_TESTNET_BASE_URL if settings.binance_testnet else BINANCE_SPOT_BASE_URL
        self.stream_base_url = (
            BINANCE_TESTNET_STREAM_BASE_URL if settings.binance_testnet else BINANCE_STREAM_BASE_URL
        )

    async def fetch_ohlcv(
        self,
        symbol: str,
        interval: str,
        limit: int = 500,
        start_time: int | None = None,
        end_time: int | None = None,
    ) -> list[Candle]:
        params: dict[str, str | int] = {
            "symbol": symbol.upper(),
            "interval": interval,
            "limit": limit,
        }
        if start_time is not None:
            params["startTime"] = start_time
        if end_time is not None:
            params["endTime"] = end_time

        async with httpx.AsyncClient(base_url=self.base_url, timeout=20.0) as client:
            response = await client.get("/api/v3/klines", params=params)
            response.raise_for_status()
            payload = response.json()

        return [self._parse_kline(symbol.upper(), interval, row) for row in payload]

    async def stream_ticker(self, symbols: list[str]) -> AsyncIterator[TickerEvent]:
        streams = "/".join(f"{symbol.lower()}@trade" for symbol in symbols)
        url = f"{self.stream_base_url}/{streams}" if len(symbols) == 1 else f"{self.stream_base_url}/!ticker@arr"

        async with websockets.connect(url, ping_interval=20, ping_timeout=20) as websocket:
            async for raw_message in websocket:
                message = json.loads(raw_message)
                events = message if isinstance(message, list) else [message]
                wanted = {symbol.upper() for symbol in symbols}
                for event in events:
                    parsed = self._parse_ticker_event(event)
                    if parsed and parsed.symbol in wanted:
                        yield parsed

    def _parse_kline(self, symbol: str, interval: str, row: list[object]) -> Candle:
        return Candle(
            exchange="binance",
            symbol=symbol,
            interval=interval,
            open_time=int(row[0]),
            open=float(row[1]),
            high=float(row[2]),
            low=float(row[3]),
            close=float(row[4]),
            volume=float(row[5]),
            close_time=int(row[6]),
            quote_volume=float(row[7]),
            trade_count=int(row[8]),
        )

    def _parse_ticker_event(self, event: dict[str, object]) -> TickerEvent | None:
        symbol = event.get("s")
        price = event.get("p") or event.get("c")
        event_time = event.get("E")
        if symbol is None or price is None or event_time is None:
            return None
        return TickerEvent(symbol=str(symbol).upper(), price=float(price), event_time=int(event_time))
