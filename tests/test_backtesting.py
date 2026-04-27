from pathlib import Path

from tradbot.backtesting.engine import BacktestEngine
from tradbot.backtesting.service import BacktestService
from tradbot.config import Settings
from tradbot.risk.engine import RiskEngine
from tradbot.risk.models import RiskConfig
from tradbot.storage.candles import Candle, upsert_candles
from tradbot.storage.database import get_connection, initialize_database
from tradbot.strategy.signals import SignalAction, TradeSignal


class ScriptedSignalGenerator:
    def __init__(self, actions: dict[int, SignalAction]) -> None:
        self.actions = actions

    def generate(self, candles: list[dict[str, object]]) -> TradeSignal:
        action = self.actions.get(len(candles), SignalAction.HOLD)
        return TradeSignal(action=action, confidence=0.8, reason=f"scripted {action.value}", indicators=None)


def make_candles(closes: list[float]) -> list[dict[str, object]]:
    return [
        {
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "interval": "1h",
            "open_time": index,
            "close_time": index + 1,
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 100.0,
            "quote_volume": None,
            "trade_count": None,
        }
        for index, close in enumerate(closes)
    ]


def test_backtest_reports_profit_win_rate_and_drawdown() -> None:
    engine = BacktestEngine(
        signal_generator=ScriptedSignalGenerator({1: SignalAction.BUY, 4: SignalAction.SELL}),  # type: ignore[arg-type]
        risk_engine=RiskEngine(RiskConfig(max_trade_size_percent=100, risk_per_trade_percent=10, stop_loss_percent=10)),
    )

    result = engine.run(make_candles([100.0, 95.0, 105.0, 110.0]), "BTCUSDT", "1h", 1000.0)

    assert result.total_trades == 1
    assert result.winning_trades == 1
    assert result.win_rate == 100.0
    assert result.profit == 20.0
    assert result.max_drawdown == 50.0
    assert result.trades[0].exit_price == 102.0
    assert result.trades[0].exit_reason == "take profit hit"


def test_backtest_closes_stop_loss_before_signal() -> None:
    engine = BacktestEngine(
        signal_generator=ScriptedSignalGenerator({1: SignalAction.BUY}),  # type: ignore[arg-type]
        risk_engine=RiskEngine(RiskConfig(max_trade_size_percent=100, risk_per_trade_percent=10, stop_loss_percent=10)),
    )
    candles = make_candles([100.0, 89.0])
    candles[1]["low"] = 89.0

    result = engine.run(candles, "BTCUSDT", "1h", 1000.0)

    assert result.total_trades == 1
    assert result.losing_trades == 1
    assert result.profit == -100.0
    assert result.trades[0].exit_price == 90.0
    assert result.trades[0].exit_reason == "stop loss hit"


def test_backtest_service_reads_stored_candles(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}", paper_initial_balance=1000.0)
    initialize_database(settings)
    with get_connection(settings) as connection:
        upsert_candles(
            connection,
            [
                Candle(
                    exchange="binance",
                    symbol="BTCUSDT",
                    interval="1h",
                    open_time=index,
                    close_time=index + 1,
                    open=100.0,
                    high=100.0,
                    low=100.0,
                    close=100.0,
                    volume=100.0,
                )
                for index in range(5)
            ],
        )

    engine = BacktestEngine(signal_generator=ScriptedSignalGenerator({1: SignalAction.HOLD}))  # type: ignore[arg-type]
    result = BacktestService(settings, engine).run("BTCUSDT", "1h", 1000.0, limit=5)

    assert result.candles == 5
    assert result.total_trades == 0
