from tradbot.backtesting.engine import BacktestEngine
from tradbot.backtesting.models import BacktestResult
from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database


class BacktestService:
    def __init__(self, settings: Settings, engine: BacktestEngine | None = None) -> None:
        self.settings = settings
        self.engine = engine or BacktestEngine()

    def run(
        self,
        symbol: str,
        interval: str | None = None,
        starting_balance: float | None = None,
        limit: int = 10_000,
    ) -> BacktestResult:
        initialize_database(self.settings)
        active_interval = interval or self.settings.default_interval
        active_balance = starting_balance or self.settings.paper_initial_balance
        with get_connection(self.settings) as connection:
            rows = list_candles(connection, symbol, active_interval, limit)
        candles = [normalize_candle(row) for row in rows]
        return self.engine.run(candles, symbol, active_interval, active_balance)
