from pathlib import Path

from tradbot.ai.features import FEATURE_COLUMNS, atr, build_feature_rows, feature_vector
from tradbot.ai.model import BaselineLogisticModel, load_model, save_model, train_validate_model
from tradbot.ai.service import AiService
from tradbot.config import Settings
from tradbot.storage.candles import Candle, upsert_candles
from tradbot.storage.database import get_connection, initialize_database
from tradbot.strategy.service import StrategyService


def make_candles(count: int = 230) -> list[dict[str, object]]:
    candles: list[dict[str, object]] = []
    price = 100.0
    for index in range(count):
        price += 0.1 if index % 4 else -0.05
        candles.append(
            {
                "exchange": "binance",
                "symbol": "BTCUSDT",
                "interval": "1h",
                "open_time": index,
                "close_time": index + 1,
                "open": price - 0.05,
                "high": price + 0.2,
                "low": price - 0.2,
                "close": price,
                "volume": 100.0 + (index % 10),
                "quote_volume": None,
                "trade_count": None,
            }
        )
    return candles


def seed_candles(settings: Settings, candles: list[dict[str, object]]) -> None:
    initialize_database(settings)
    with get_connection(settings) as connection:
        upsert_candles(
            connection,
            [
                Candle(
                    exchange=str(candle["exchange"]),
                    symbol=str(candle["symbol"]),
                    interval=str(candle["interval"]),
                    open_time=int(candle["open_time"]),
                    close_time=int(candle["close_time"]),
                    open=float(candle["open"]),
                    high=float(candle["high"]),
                    low=float(candle["low"]),
                    close=float(candle["close"]),
                    volume=float(candle["volume"]),
                )
                for candle in candles
            ],
        )


def test_atr_calculation() -> None:
    highs = [11.0] * 20
    lows = [9.0] * 20
    closes = [10.0] * 20

    result = atr(highs, lows, closes, 14)

    assert result[13] is None
    assert result[14] == 2.0
    assert result[-1] == 2.0


def test_build_feature_rows_contains_expected_features() -> None:
    rows = build_feature_rows(make_candles(230), horizon=3, target_return_threshold=0.001)

    assert rows
    assert set(rows[0].features) == set(FEATURE_COLUMNS)
    assert len(feature_vector(rows[0])) == len(FEATURE_COLUMNS)
    assert rows[0].target in {0, 1}


def test_train_validate_save_load_and_predict(tmp_path: Path) -> None:
    rows = build_feature_rows(make_candles(240), horizon=3, target_return_threshold=0.001)

    model, metrics = train_validate_model(rows)
    path = tmp_path / "model.json"
    save_model(model, metrics, path)
    loaded_model, loaded_metrics = load_model(path)
    prediction = loaded_model.predict_row(rows[-1])

    assert isinstance(model, BaselineLogisticModel)
    assert loaded_metrics.samples == metrics.samples
    assert 0.0 <= prediction.probability_up <= 1.0
    assert prediction.recommendation in {"BUY", "HOLD", "AVOID"}


def test_ai_service_train_predict_and_strategy_integration(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}", default_interval="1h")
    seed_candles(settings, make_candles(240))
    service = AiService(settings)

    metrics = service.train("BTCUSDT", "1h", limit=240, horizon=3, target_return_threshold=0.001)
    prediction = service.predict("BTCUSDT", "1h", limit=240, horizon=3, target_return_threshold=0.001)
    signal = StrategyService(settings).generate_signal("BTCUSDT", "1h", limit=240)

    assert metrics.samples > 0
    assert prediction is not None
    assert signal.ai_prediction is not None
