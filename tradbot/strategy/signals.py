from dataclasses import asdict, dataclass
from enum import StrEnum

from tradbot.strategy.indicators import IndicatorSnapshot, latest_indicator_snapshot


class SignalAction(StrEnum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass(frozen=True)
class StrategyConfig:
    min_candles: int = 200
    rsi_buy_min: float = 45.0
    rsi_buy_max: float = 70.0
    rsi_sell_min: float = 75.0
    volume_ratio_min: float = 0.8
    sell_when_below_ema_200: bool = True


@dataclass(frozen=True)
class TradeSignal:
    action: SignalAction
    confidence: float
    reason: str
    indicators: IndicatorSnapshot | None
    ai_prediction: dict[str, object] | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "action": self.action.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "indicators": asdict(self.indicators) if self.indicators else None,
            "ai_prediction": self.ai_prediction,
        }


class SignalGenerator:
    def __init__(self, config: StrategyConfig | None = None) -> None:
        self.config = config or StrategyConfig()

    def generate(self, candles: list[dict[str, object]]) -> TradeSignal:
        if len(candles) < self.config.min_candles:
            return TradeSignal(
                action=SignalAction.HOLD,
                confidence=0.0,
                reason=f"Need at least {self.config.min_candles} candles; got {len(candles)}",
                indicators=latest_indicator_snapshot(candles),
            )

        indicators = latest_indicator_snapshot(candles)
        if indicators is None:
            return TradeSignal(SignalAction.HOLD, 0.0, "No candle data available", None)

        missing = [
            name
            for name, value in {
                "ema_50": indicators.ema_50,
                "ema_200": indicators.ema_200,
                "rsi_14": indicators.rsi_14,
                "volume_sma_20": indicators.volume_sma_20,
            }.items()
            if value is None
        ]
        if missing:
            return TradeSignal(
                SignalAction.HOLD,
                0.0,
                f"Indicators not ready: {', '.join(missing)}",
                indicators,
            )

        assert indicators.ema_50 is not None
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        assert indicators.volume_ratio is not None

        if self._should_sell(indicators):
            confidence = self._sell_confidence(indicators)
            return TradeSignal(SignalAction.SELL, confidence, self._sell_reason(indicators), indicators)

        if self._should_buy(indicators):
            confidence = self._buy_confidence(indicators)
            return TradeSignal(SignalAction.BUY, confidence, "Bullish trend with safe RSI and enough volume", indicators)

        return TradeSignal(SignalAction.HOLD, 0.35, "No complete buy or sell setup", indicators)

    def _should_buy(self, indicators: IndicatorSnapshot) -> bool:
        assert indicators.ema_50 is not None
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        assert indicators.volume_ratio is not None
        return (
            indicators.close > indicators.ema_200
            and indicators.ema_50 > indicators.ema_200
            and self.config.rsi_buy_min <= indicators.rsi_14 <= self.config.rsi_buy_max
            and indicators.volume_ratio >= self.config.volume_ratio_min
        )

    def _should_sell(self, indicators: IndicatorSnapshot) -> bool:
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        return (
            indicators.rsi_14 >= self.config.rsi_sell_min
            or (self.config.sell_when_below_ema_200 and indicators.close < indicators.ema_200)
        )

    def _buy_confidence(self, indicators: IndicatorSnapshot) -> float:
        assert indicators.ema_50 is not None
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        assert indicators.volume_ratio is not None
        trend_score = min(max((indicators.ema_50 / indicators.ema_200 - 1) * 20, 0.0), 0.25)
        rsi_score = 0.25 if 50 <= indicators.rsi_14 <= 65 else 0.15
        volume_score = min(max((indicators.volume_ratio - self.config.volume_ratio_min) * 0.25, 0.0), 0.2)
        return round(min(0.45 + trend_score + rsi_score + volume_score, 0.95), 4)

    def _sell_confidence(self, indicators: IndicatorSnapshot) -> float:
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        overbought_score = min(max((indicators.rsi_14 - self.config.rsi_sell_min) / 50, 0.0), 0.25)
        trend_break_score = 0.3 if indicators.close < indicators.ema_200 else 0.0
        return round(min(0.55 + overbought_score + trend_break_score, 0.95), 4)

    def _sell_reason(self, indicators: IndicatorSnapshot) -> str:
        assert indicators.ema_200 is not None
        assert indicators.rsi_14 is not None
        if indicators.close < indicators.ema_200:
            return "Price is below EMA 200"
        return "RSI is overbought"
