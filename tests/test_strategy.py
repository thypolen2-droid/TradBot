from tradbot.strategy.indicators import ema, latest_indicator_snapshot, rsi, simple_moving_average
from tradbot.strategy.signals import SignalAction, SignalGenerator, StrategyConfig


def make_candles(
    closes: list[float],
    volumes: list[float] | None = None,
) -> list[dict[str, object]]:
    active_volumes = volumes or [100.0] * len(closes)
    return [
        {
            "exchange": "binance",
            "symbol": "BTCUSDT",
            "interval": "1h",
            "open_time": index,
            "close_time": index + 1,
            "open": close,
            "high": close + 1,
            "low": close - 1,
            "close": close,
            "volume": active_volumes[index],
            "quote_volume": None,
            "trade_count": None,
        }
        for index, close in enumerate(closes)
    ]


def test_ema_calculation() -> None:
    values = [10.0, 11.0, 12.0, 13.0, 14.0]

    result = ema(values, 3)

    assert result[:2] == [None, None]
    assert result[2] == 11.0
    assert result[3] == 12.0
    assert result[4] == 13.0


def test_rsi_reaches_100_when_no_losses() -> None:
    values = [float(value) for value in range(1, 20)]

    result = rsi(values, 14)

    assert result[-1] == 100.0


def test_volume_ratio_snapshot() -> None:
    candles = make_candles([100.0 + index for index in range(210)], [100.0] * 209 + [150.0])

    snapshot = latest_indicator_snapshot(candles)

    assert snapshot is not None
    assert snapshot.ema_50 is not None
    assert snapshot.ema_200 is not None
    assert snapshot.volume_sma_20 == 102.5
    assert round(snapshot.volume_ratio or 0, 4) == 1.4634


def test_sma_calculation() -> None:
    assert simple_moving_average([1.0, 2.0, 3.0, 4.0], 2) == [None, 1.5, 2.5, 3.5]


def test_signal_holds_until_enough_candles() -> None:
    signal = SignalGenerator().generate(make_candles([100.0] * 10))

    assert signal.action == SignalAction.HOLD
    assert "Need at least" in signal.reason


def test_signal_buys_in_uptrend_with_safe_rsi_and_volume() -> None:
    closes = [100.0 + (index * 0.05) - (0.5 if index % 5 == 0 else 0.0) for index in range(220)]
    volumes = [100.0] * 219 + [130.0]
    signal = SignalGenerator().generate(make_candles(closes, volumes))

    assert signal.action == SignalAction.BUY
    assert signal.confidence > 0.6


def test_signal_sells_below_ema_200() -> None:
    closes = [200.0 - (index * 0.5) for index in range(220)]
    signal = SignalGenerator().generate(make_candles(closes))

    assert signal.action == SignalAction.SELL
    assert "EMA 200" in signal.reason


def test_signal_sells_when_overbought() -> None:
    closes = [100.0 + index for index in range(220)]
    signal = SignalGenerator(StrategyConfig(volume_ratio_min=0.0)).generate(make_candles(closes))

    assert signal.action == SignalAction.SELL
    assert signal.reason == "RSI is overbought"
