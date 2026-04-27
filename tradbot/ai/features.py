from dataclasses import dataclass

from tradbot.strategy.indicators import ema, rsi, simple_moving_average


FEATURE_COLUMNS = [
    "return_1",
    "return_3",
    "ema_50_distance",
    "ema_200_distance",
    "rsi_14",
    "volume_ratio",
    "atr_14_percent",
]


@dataclass(frozen=True)
class FeatureRow:
    symbol: str
    interval: str
    open_time: int
    close: float
    features: dict[str, float]
    target: int | None
    future_return: float | None


def build_feature_rows(
    candles: list[dict[str, object]],
    horizon: int = 3,
    target_return_threshold: float = 0.005,
) -> list[FeatureRow]:
    if horizon <= 0:
        raise ValueError("horizon must be positive")

    closes = [float(candle["close"]) for candle in candles]
    highs = [float(candle["high"]) for candle in candles]
    lows = [float(candle["low"]) for candle in candles]
    volumes = [float(candle["volume"]) for candle in candles]
    ema_50_values = ema(closes, 50)
    ema_200_values = ema(closes, 200)
    rsi_values = rsi(closes, 14)
    volume_sma_values = simple_moving_average(volumes, 20)
    atr_values = atr(highs, lows, closes, 14)

    rows: list[FeatureRow] = []
    for index, candle in enumerate(candles):
        if index < 200 or index + horizon >= len(candles):
            continue

        close = closes[index]
        if close <= 0:
            continue

        required = [ema_50_values[index], ema_200_values[index], rsi_values[index], volume_sma_values[index], atr_values[index]]
        if any(value is None for value in required):
            continue

        future_close = closes[index + horizon]
        future_return = (future_close - close) / close
        target = 1 if future_return >= target_return_threshold else 0
        volume_sma = float(volume_sma_values[index] or 0)
        features = {
            "return_1": _return(closes, index, 1),
            "return_3": _return(closes, index, 3),
            "ema_50_distance": (close - float(ema_50_values[index] or close)) / close,
            "ema_200_distance": (close - float(ema_200_values[index] or close)) / close,
            "rsi_14": float(rsi_values[index] or 0) / 100,
            "volume_ratio": (volumes[index] / volume_sma) if volume_sma else 0.0,
            "atr_14_percent": float(atr_values[index] or 0) / close,
        }
        rows.append(
            FeatureRow(
                symbol=str(candle["symbol"]).upper(),
                interval=str(candle["interval"]),
                open_time=int(candle["open_time"]),
                close=close,
                features=features,
                target=target,
                future_return=future_return,
            )
        )

    return rows


def atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> list[float | None]:
    if period <= 0:
        raise ValueError("ATR period must be positive")
    results: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return results

    true_ranges: list[float] = []
    for index in range(len(closes)):
        if index == 0:
            true_ranges.append(highs[index] - lows[index])
            continue
        true_ranges.append(
            max(
                highs[index] - lows[index],
                abs(highs[index] - closes[index - 1]),
                abs(lows[index] - closes[index - 1]),
            )
        )

    current_atr = sum(true_ranges[1 : period + 1]) / period
    results[period] = current_atr
    for index in range(period + 1, len(closes)):
        current_atr = ((current_atr * (period - 1)) + true_ranges[index]) / period
        results[index] = current_atr
    return results


def feature_vector(row: FeatureRow) -> list[float]:
    return [row.features[column] for column in FEATURE_COLUMNS]


def _return(values: list[float], index: int, lookback: int) -> float:
    if index < lookback or values[index - lookback] == 0:
        return 0.0
    return (values[index] - values[index - lookback]) / values[index - lookback]
