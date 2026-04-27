from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database
from tradbot.strategy.signals import SignalGenerator, TradeSignal
from tradbot.ai.service import AiService


class StrategyService:
    def __init__(self, settings: Settings, generator: SignalGenerator | None = None) -> None:
        self.settings = settings
        self.generator = generator or SignalGenerator()

    def generate_signal(self, symbol: str, interval: str | None = None, limit: int = 250) -> TradeSignal:
        initialize_database(self.settings)
        active_interval = interval or self.settings.default_interval
        with get_connection(self.settings) as connection:
            rows = list_candles(connection, symbol, active_interval, limit)
        candles = [normalize_candle(row) for row in rows]
        signal = self.generator.generate(candles)
        prediction = AiService(self.settings).predict(symbol, active_interval, limit)
        if prediction is None:
            return signal
        return TradeSignal(
            action=signal.action,
            confidence=signal.confidence,
            reason=signal.reason,
            indicators=signal.indicators,
            ai_prediction=prediction.__dict__,
        )
