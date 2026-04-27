from dataclasses import dataclass


@dataclass(frozen=True)
class IndicatorSnapshot:
    close: float
    volume: float
    ema_50: float | None
    ema_200: float | None
    rsi_14: float | None
    volume_sma_20: float | None
    volume_ratio: float | None


def ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("EMA period must be positive")
    if not values:
        return []

    results: list[float | None] = [None] * len(values)
    if len(values) < period:
        return results

    multiplier = 2 / (period + 1)
    current = sum(values[:period]) / period
    results[period - 1] = current

    for index in range(period, len(values)):
        current = ((values[index] - current) * multiplier) + current
        results[index] = current

    return results


def rsi(values: list[float], period: int = 14) -> list[float | None]:
    if period <= 0:
        raise ValueError("RSI period must be positive")
    results: list[float | None] = [None] * len(values)
    if len(values) <= period:
        return results

    gains: list[float] = []
    losses: list[float] = []
    for index in range(1, period + 1):
        change = values[index] - values[index - 1]
        gains.append(max(change, 0.0))
        losses.append(abs(min(change, 0.0)))

    average_gain = sum(gains) / period
    average_loss = sum(losses) / period
    results[period] = _rsi_from_averages(average_gain, average_loss)

    for index in range(period + 1, len(values)):
        change = values[index] - values[index - 1]
        gain = max(change, 0.0)
        loss = abs(min(change, 0.0))
        average_gain = ((average_gain * (period - 1)) + gain) / period
        average_loss = ((average_loss * (period - 1)) + loss) / period
        results[index] = _rsi_from_averages(average_gain, average_loss)

    return results


def simple_moving_average(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("SMA period must be positive")
    results: list[float | None] = [None] * len(values)
    rolling_sum = 0.0

    for index, value in enumerate(values):
        rolling_sum += value
        if index >= period:
            rolling_sum -= values[index - period]
        if index >= period - 1:
            results[index] = rolling_sum / period

    return results


def latest_indicator_snapshot(candles: list[dict[str, object]]) -> IndicatorSnapshot | None:
    if not candles:
        return None

    closes = [float(candle["close"]) for candle in candles]
    volumes = [float(candle["volume"]) for candle in candles]
    ema_50_values = ema(closes, 50)
    ema_200_values = ema(closes, 200)
    rsi_values = rsi(closes, 14)
    volume_sma_values = simple_moving_average(volumes, 20)

    latest_volume_sma = volume_sma_values[-1]
    latest_volume = volumes[-1]
    return IndicatorSnapshot(
        close=closes[-1],
        volume=latest_volume,
        ema_50=ema_50_values[-1],
        ema_200=ema_200_values[-1],
        rsi_14=rsi_values[-1],
        volume_sma_20=latest_volume_sma,
        volume_ratio=(latest_volume / latest_volume_sma) if latest_volume_sma else None,
    )


def _rsi_from_averages(average_gain: float, average_loss: float) -> float:
    if average_loss == 0:
        return 100.0
    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))
