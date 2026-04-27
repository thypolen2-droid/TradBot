from tradbot.ai.features import FeatureRow, build_feature_rows
from tradbot.config import Settings
from tradbot.storage.candles import list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database


class DatasetBuilder:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def build(
        self,
        symbol: str,
        interval: str | None = None,
        limit: int = 20_000,
        horizon: int = 3,
        target_return_threshold: float = 0.005,
    ) -> list[FeatureRow]:
        initialize_database(self.settings)
        active_interval = interval or self.settings.default_interval
        with get_connection(self.settings) as connection:
            rows = list_candles(connection, symbol, active_interval, limit)
        candles = [normalize_candle(row) for row in rows]
        return build_feature_rows(candles, horizon, target_return_threshold)
