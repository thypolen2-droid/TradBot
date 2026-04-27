from pathlib import Path

from tradbot.ai.dataset import DatasetBuilder
from tradbot.ai.features import build_feature_rows
from tradbot.ai.model import Prediction, ValidationMetrics, load_model, save_model, train_validate_model
from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database


class AiService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def model_path(self, symbol: str, interval: str | None = None) -> Path:
        active_interval = interval or self.settings.default_interval
        return Path("data") / "models" / f"{symbol.upper()}_{active_interval}_baseline.json"

    def build_dataset(
        self,
        symbol: str,
        interval: str | None = None,
        limit: int = 20_000,
        horizon: int = 3,
        target_return_threshold: float = 0.005,
    ) -> list[dict[str, object]]:
        rows = DatasetBuilder(self.settings).build(symbol, interval, limit, horizon, target_return_threshold)
        return [
            {
                "symbol": row.symbol,
                "interval": row.interval,
                "open_time": row.open_time,
                "close": row.close,
                "features": row.features,
                "target": row.target,
                "future_return": row.future_return,
            }
            for row in rows
        ]

    def train(
        self,
        symbol: str,
        interval: str | None = None,
        limit: int = 20_000,
        horizon: int = 3,
        target_return_threshold: float = 0.005,
    ) -> ValidationMetrics:
        rows = DatasetBuilder(self.settings).build(symbol, interval, limit, horizon, target_return_threshold)
        model, metrics = train_validate_model(rows)
        save_model(model, metrics, self.model_path(symbol, interval))
        return metrics

    def predict(
        self,
        symbol: str,
        interval: str | None = None,
        limit: int = 250,
        horizon: int = 3,
        target_return_threshold: float = 0.005,
    ) -> Prediction | None:
        path = self.model_path(symbol, interval)
        if not path.exists():
            return None

        initialize_database(self.settings)
        active_interval = interval or self.settings.default_interval
        with get_connection(self.settings) as connection:
            rows = list_candles(connection, symbol, active_interval, limit)
        candles = [normalize_candle(row) for row in rows]
        feature_rows = build_feature_rows(candles, horizon, target_return_threshold)
        if not feature_rows:
            return None
        model, _ = load_model(path)
        return model.predict_row(feature_rows[-1])
