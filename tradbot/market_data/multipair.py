from dataclasses import asdict, dataclass

from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database
from tradbot.strategy.service import StrategyService


@dataclass(frozen=True)
class PairAnalysis:
    symbol: str
    interval: str
    candles: int
    latest_close: float | None
    change_percent: float
    signal: str
    confidence: float


class MultiPairService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def analyze(
        self,
        symbols: list[str] | None = None,
        interval: str | None = None,
        limit: int = 250,
    ) -> list[dict[str, object]]:
        active_symbols = [symbol.upper() for symbol in (symbols or self.settings.trading_symbols)]
        active_interval = interval or self.settings.default_interval
        rows: list[PairAnalysis] = []
        initialize_database(self.settings)
        for symbol in active_symbols:
            with get_connection(self.settings) as connection:
                candle_rows = list_candles(connection, symbol, active_interval, limit)
            candles = [normalize_candle(row) for row in candle_rows]
            signal = StrategyService(self.settings).generate_signal(symbol, active_interval, limit)
            latest_close = float(candles[-1]["close"]) if candles else None
            first_close = float(candles[0]["close"]) if candles else None
            change_percent = ((latest_close - first_close) / first_close * 100) if latest_close and first_close else 0.0
            rows.append(
                PairAnalysis(
                    symbol=symbol,
                    interval=active_interval,
                    candles=len(candles),
                    latest_close=latest_close,
                    change_percent=round(change_percent, 4),
                    signal=signal.action.value,
                    confidence=signal.confidence,
                )
            )
        return [asdict(row) for row in sorted(rows, key=lambda row: row.confidence, reverse=True)]
