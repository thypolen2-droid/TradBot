from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from tradbot import __version__
from tradbot.ai.retrain import AutoRetrainService
from tradbot.ai.service import AiService
from tradbot.analytics.service import AnalyticsService
from tradbot.backtesting.service import BacktestService
from tradbot.config import Settings, get_settings
from tradbot.deployment.readiness import DeploymentReadinessService
from tradbot.logging_config import configure_logging
from tradbot.notifications.service import NotificationService
from tradbot.risk.models import TradeProposal
from tradbot.security.credentials import validate_real_trading_security
from tradbot.security.crypto import encrypt_secret, generate_secret_key
from tradbot.security.rate_limit import RateLimitMiddleware
from tradbot.risk.service import RiskService
from tradbot.storage.candles import count_candles, get_candle_summary, list_candles, normalize_candle
from tradbot.storage.database import get_connection, initialize_database, resolve_sqlite_path
from tradbot.storage.prices import get_latest_prices
from tradbot.strategy.service import StrategyService
from tradbot.strategy.comparison import StrategyComparisonService
from tradbot.market_data.multipair import MultiPairService
from tradbot.testing.readiness import ReadinessService
from tradbot.trading.service import TradingService


class PaperBuyRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    entry_price: float = Field(gt=0)
    signal_confidence: float = Field(default=0.0, ge=0, le=1)
    reason: str = Field(default="paper buy", max_length=200)


class PaperCloseRequest(BaseModel):
    trade_id: int = Field(gt=0)
    exit_price: float = Field(gt=0)
    reason: str = Field(default="manual close", max_length=200)


class PaperEvaluateRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    current_price: float = Field(gt=0)


class RealOrderRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    side: str = Field(pattern=r"^(BUY|SELL)$")
    quantity: float = Field(gt=0)


class BacktestRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    interval: str | None = Field(default=None, max_length=10)
    starting_balance: float | None = None
    limit: int = Field(default=10_000, ge=1, le=200_000)


class AiDatasetRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    interval: str | None = Field(default=None, max_length=10)
    limit: int = Field(default=20_000, ge=1, le=200_000)
    horizon: int = Field(default=3, ge=1, le=500)
    target_return_threshold: float = Field(default=0.005, gt=0, le=1)


class AiTrainRequest(AiDatasetRequest):
    pass


class MultiPairRequest(BaseModel):
    symbols: list[str] | None = None
    interval: str | None = Field(default=None, max_length=10)
    limit: int = Field(default=250, ge=1, le=10_000)


class StrategyCompareRequest(BaseModel):
    symbol: str = Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9]+$")
    interval: str | None = Field(default=None, max_length=10)
    starting_balance: float | None = Field(default=None, gt=0)
    limit: int = Field(default=10_000, ge=1, le=200_000)
    strategies: list[str] | None = None


class AutoRetrainRequest(BaseModel):
    symbols: list[str] | None = None
    interval: str | None = Field(default=None, max_length=10)
    limit: int = Field(default=20_000, ge=1, le=200_000)
    horizon: int = Field(default=3, ge=1, le=500)
    target_return_threshold: float = Field(default=0.005, gt=0, le=1)
    min_rows: int = Field(default=50, ge=10)


class EncryptSecretRequest(BaseModel):
    plaintext: str = Field(min_length=1, max_length=10_000)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)
    package_root = Path(__file__).resolve().parents[1]
    ui_dir = package_root / "ui"

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        initialize_database(settings)
        yield

    app = FastAPI(title="TradBot API", version=__version__, lifespan=lifespan)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=settings.rate_limit_per_minute)
    app.mount("/ui", StaticFiles(directory=ui_dir), name="ui")

    @app.get("/")
    def dashboard() -> FileResponse:
        return FileResponse(ui_dir / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/status")
    def status() -> dict[str, object]:
        with get_connection(settings) as connection:
            total_candles = count_candles(connection)

        return {
            "app_env": settings.app_env,
            "exchange": settings.exchange_name,
            "symbols": settings.trading_symbols,
            "default_interval": settings.default_interval,
            "trading_mode": settings.trading_mode,
            "real_trading_allowed": settings.real_trading_allowed,
            "database_path": str(resolve_sqlite_path(settings)),
            "candles": total_candles,
        }

    @app.get("/market/candles/summary")
    def candle_summary() -> list[dict[str, object]]:
        with get_connection(settings) as connection:
            return get_candle_summary(connection)

    @app.get("/market/candles/{symbol}")
    def candles(symbol: str, interval: str | None = None, limit: int = 500) -> list[dict[str, object]]:
        active_interval = interval or settings.default_interval
        active_limit = min(max(limit, 1), 5000)
        with get_connection(settings) as connection:
            rows = list_candles(connection, symbol, active_interval, active_limit)
        return [normalize_candle(row) for row in rows]

    @app.get("/market/latest-prices")
    def latest_prices() -> list[dict[str, object]]:
        with get_connection(settings) as connection:
            return get_latest_prices(connection)

    @app.post("/market/multi-pair")
    def multi_pair(request: MultiPairRequest) -> list[dict[str, object]]:
        return MultiPairService(settings).analyze(request.symbols, request.interval, request.limit)

    @app.get("/strategy/signal/{symbol}")
    def strategy_signal(symbol: str, interval: str | None = None, limit: int = 250) -> dict[str, object]:
        active_limit = min(max(limit, 1), 5000)
        signal = StrategyService(settings).generate_signal(symbol, interval, active_limit)
        return signal.to_dict()

    @app.post("/strategy/compare")
    def strategy_compare(request: StrategyCompareRequest) -> list[dict[str, object]]:
        return StrategyComparisonService(settings).compare(
            request.symbol,
            request.interval,
            request.starting_balance,
            request.limit,
            request.strategies,
        )

    @app.get("/risk/status")
    def risk_status() -> dict[str, object]:
        return RiskService(settings).status()

    @app.post("/risk/check")
    def risk_check(proposal: TradeProposal) -> dict[str, object]:
        return RiskService(settings).assess_trade(proposal).to_dict()

    @app.post("/risk/emergency-stop/{enabled}")
    def emergency_stop(enabled: bool) -> dict[str, object]:
        service = RiskService(settings)
        service.set_emergency_stop(enabled)
        return service.status()

    @app.get("/trading/paper/status")
    def paper_status() -> dict[str, object]:
        return TradingService(settings).paper.status()

    @app.get("/analytics/paper")
    def paper_analytics(limit: int = 500) -> dict[str, object]:
        return AnalyticsService(settings).paper_summary(min(max(limit, 1), 5000))

    @app.post("/trading/paper/buy")
    def paper_buy(request: PaperBuyRequest) -> dict[str, object]:
        result = TradingService(settings).paper.buy(
            request.symbol,
            request.entry_price,
            request.signal_confidence,
            request.reason,
        )
        return result.to_dict()

    @app.post("/trading/paper/close")
    def paper_close(request: PaperCloseRequest) -> dict[str, object]:
        return TradingService(settings).paper.close(request.trade_id, request.exit_price, request.reason).to_dict()

    @app.post("/trading/paper/evaluate-exits")
    def paper_evaluate_exits(request: PaperEvaluateRequest) -> list[dict[str, object]]:
        results = TradingService(settings).paper.evaluate_exits(request.symbol, request.current_price)
        return [result.to_dict() for result in results]

    @app.get("/trading/real/balances")
    async def real_balances() -> dict[str, object]:
        return await TradingService(settings).validate_real_balances()

    @app.post("/trading/real/order")
    async def real_order(request: RealOrderRequest) -> dict[str, object]:
        result = await TradingService(settings).place_real_market_order(request.symbol, request.side, request.quantity)
        return result.to_dict()

    @app.post("/backtest/run")
    def run_backtest(request: BacktestRequest) -> dict[str, object]:
        active_limit = min(max(request.limit, 1), 200_000)
        result = BacktestService(settings).run(
            request.symbol,
            request.interval,
            request.starting_balance,
            active_limit,
        )
        return result.to_dict()

    @app.post("/ai/dataset")
    def ai_dataset(request: AiDatasetRequest) -> dict[str, object]:
        rows = AiService(settings).build_dataset(
            request.symbol,
            request.interval,
            request.limit,
            request.horizon,
            request.target_return_threshold,
        )
        return {"rows": len(rows), "preview": rows[-5:]}

    @app.post("/ai/train")
    def ai_train(request: AiTrainRequest) -> dict[str, object]:
        metrics = AiService(settings).train(
            request.symbol,
            request.interval,
            request.limit,
            request.horizon,
            request.target_return_threshold,
        )
        return metrics.__dict__

    @app.get("/ai/predict/{symbol}")
    def ai_predict(symbol: str, interval: str | None = None, limit: int = 250) -> dict[str, object]:
        prediction = AiService(settings).predict(symbol, interval, limit)
        if prediction is None:
            return {"available": False, "reason": "Model or feature rows not available"}
        return {"available": True, "prediction": prediction.__dict__}

    @app.post("/ai/auto-retrain")
    def ai_auto_retrain(request: AutoRetrainRequest) -> list[dict[str, object]]:
        return AutoRetrainService(settings).run(
            request.symbols,
            request.interval,
            request.limit,
            request.horizon,
            request.target_return_threshold,
            request.min_rows,
        )

    @app.get("/notifications/status")
    def notifications_status() -> dict[str, object]:
        return NotificationService(settings).status()

    @app.get("/notifications/events")
    def notifications_events(limit: int = 50) -> list[dict[str, object]]:
        return NotificationService(settings).recent_events(min(max(limit, 1), 500))

    @app.post("/notifications/test")
    def notifications_test() -> dict[str, object]:
        return NotificationService(settings).send_test().to_dict()

    @app.get("/testing/paper-readiness")
    def paper_readiness() -> dict[str, object]:
        return ReadinessService(settings).paper_trading().to_dict()

    @app.get("/deployment/readiness")
    def deployment_readiness() -> dict[str, object]:
        return DeploymentReadinessService(settings).check().to_dict()

    @app.get("/security/status")
    def security_status() -> dict[str, object]:
        issues = validate_real_trading_security(settings)
        return {
            "rate_limit_per_minute": settings.rate_limit_per_minute,
            "secret_key_configured": bool(settings.secret_key),
            "encrypted_binance_key_configured": bool(settings.binance_encrypted_api_key),
            "encrypted_binance_secret_configured": bool(settings.binance_encrypted_api_secret),
            "real_trading_allowed": settings.real_trading_allowed,
            "real_trading_security_ok": not issues,
            "issues": issues,
            "withdrawals_supported": False,
        }

    @app.post("/security/generate-secret-key")
    def security_generate_secret_key() -> dict[str, str]:
        return {"secret_key": generate_secret_key()}

    @app.post("/security/encrypt-secret")
    def security_encrypt_secret(request: EncryptSecretRequest) -> dict[str, str]:
        return {"encrypted": encrypt_secret(request.plaintext, settings.secret_key)}

    return app
