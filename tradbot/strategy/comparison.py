from dataclasses import asdict, dataclass

from tradbot.backtesting.engine import BacktestEngine
from tradbot.backtesting.models import BacktestResult
from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database
from tradbot.strategy.presets import STRATEGY_PRESETS, get_strategy_generator


@dataclass(frozen=True)
class StrategyComparisonRow:
    strategy: str
    symbol: str
    interval: str
    candles: int
    profit: float
    profit_percent: float
    win_rate: float
    max_drawdown: float
    total_trades: int


class StrategyComparisonService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def compare(
        self,
        symbol: str,
        interval: str | None = None,
        starting_balance: float | None = None,
        limit: int = 10_000,
        strategies: list[str] | None = None,
    ) -> list[dict[str, object]]:
        active_interval = interval or self.settings.default_interval
        active_balance = starting_balance or self.settings.paper_initial_balance
        active_strategies = strategies or list(STRATEGY_PRESETS)
        candles = self._load_candles(symbol, active_interval, limit)
        rows: list[StrategyComparisonRow] = []
        for strategy_name in active_strategies:
            result = self._run_strategy(strategy_name, candles, symbol, active_interval, active_balance)
            rows.append(
                StrategyComparisonRow(
                    strategy=strategy_name,
                    symbol=result.symbol,
                    interval=result.interval,
                    candles=result.candles,
                    profit=result.profit,
                    profit_percent=result.profit_percent,
                    win_rate=result.win_rate,
                    max_drawdown=result.max_drawdown,
                    total_trades=result.total_trades,
                )
            )
        return [asdict(row) for row in sorted(rows, key=lambda row: row.profit, reverse=True)]

    def _load_candles(self, symbol: str, interval: str, limit: int) -> list[dict[str, object]]:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            rows = list_candles(connection, symbol, interval, limit)
        return [normalize_candle(row) for row in rows]

    def _run_strategy(
        self,
        strategy_name: str,
        candles: list[dict[str, object]],
        symbol: str,
        interval: str,
        starting_balance: float,
    ) -> BacktestResult:
        engine = BacktestEngine(signal_generator=get_strategy_generator(strategy_name))
        return engine.run(candles, symbol, interval, starting_balance)
