from dataclasses import asdict, dataclass

from tradbot.config import Settings
from tradbot.notifications.service import NotificationService
from tradbot.risk.service import RiskService
from tradbot.storage.candles import get_candle_summary
from tradbot.storage.database import get_connection, initialize_database
from tradbot.trading.service import TradingService


@dataclass(frozen=True)
class ReadinessCheck:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class PaperTradingReadiness:
    ready: bool
    checks: list[ReadinessCheck]
    recommended_duration: str = "2-4 weeks"

    def to_dict(self) -> dict[str, object]:
        return {
            "ready": self.ready,
            "recommended_duration": self.recommended_duration,
            "checks": [asdict(check) for check in self.checks],
        }


class ReadinessService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def paper_trading(self) -> PaperTradingReadiness:
        initialize_database(self.settings)
        risk = RiskService(self.settings).status()
        paper = TradingService(self.settings).paper.status()
        notifications = NotificationService(self.settings).status()
        with get_connection(self.settings) as connection:
            candle_summary = get_candle_summary(connection)

        checks = [
            ReadinessCheck(
                "paper_mode",
                self.settings.trading_mode == "paper" and not self.settings.real_trading_allowed,
                f"trading_mode={self.settings.trading_mode}, real_trading_allowed={self.settings.real_trading_allowed}",
            ),
            ReadinessCheck(
                "risk_limits",
                self.settings.risk_per_trade_percent <= 2
                and self.settings.daily_loss_limit_percent <= 3
                and self.settings.max_open_trades == 1,
                (
                    f"risk_per_trade={self.settings.risk_per_trade_percent}%, "
                    f"daily_loss_limit={self.settings.daily_loss_limit_percent}%, "
                    f"max_open_trades={self.settings.max_open_trades}"
                ),
            ),
            ReadinessCheck(
                "emergency_stop_available",
                "emergency_stop" in risk,
                f"emergency_stop={risk.get('emergency_stop')}",
            ),
            ReadinessCheck(
                "paper_wallet",
                bool(paper.get("balances")),
                f"balances={len(paper.get('balances', []))}",
            ),
            ReadinessCheck(
                "market_data_optional",
                True,
                f"candle_sets={len(candle_summary)}; backfill recommended before continuous paper trading",
            ),
            ReadinessCheck(
                "notifications_configured_or_logged",
                bool(notifications.get("enabled")),
                (
                    f"enabled={notifications.get('enabled')}, "
                    f"telegram={notifications.get('telegram_configured')}, "
                    f"push_webhook={notifications.get('push_webhook_configured')}"
                ),
            ),
        ]
        return PaperTradingReadiness(ready=all(check.passed for check in checks), checks=checks)
