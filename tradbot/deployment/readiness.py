from dataclasses import asdict, dataclass
from pathlib import Path

from tradbot.config import Settings
from tradbot.notifications.service import NotificationService
from tradbot.security.credentials import validate_real_trading_security
from tradbot.storage.candles import get_candle_summary
from tradbot.storage.database import get_connection, initialize_database, resolve_sqlite_path
from tradbot.testing.readiness import ReadinessService


@dataclass(frozen=True)
class DeploymentCheck:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class DeploymentReadiness:
    deployable: bool
    real_trading_ready: bool
    checks: list[DeploymentCheck]

    def to_dict(self) -> dict[str, object]:
        return {
            "deployable": self.deployable,
            "real_trading_ready": self.real_trading_ready,
            "checks": [asdict(check) for check in self.checks],
        }


class DeploymentReadinessService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def check(self) -> DeploymentReadiness:
        initialize_database(self.settings)
        db_path = resolve_sqlite_path(self.settings)
        paper = ReadinessService(self.settings).paper_trading()
        notifications = NotificationService(self.settings).status()
        security_issues = validate_real_trading_security(self.settings)
        with get_connection(self.settings) as connection:
            candle_summary = get_candle_summary(connection)

        checks = [
            DeploymentCheck(
                "database",
                db_path.exists(),
                f"path={db_path}",
            ),
            DeploymentCheck(
                "data_directory",
                Path("data").exists(),
                "data directory exists" if Path("data").exists() else "data directory missing",
            ),
            DeploymentCheck(
                "paper_trading_ready",
                paper.ready,
                f"recommended_duration={paper.recommended_duration}",
            ),
            DeploymentCheck(
                "security",
                not security_issues or not self.settings.real_trading_allowed,
                "; ".join(security_issues) if security_issues else "security checks passed",
            ),
            DeploymentCheck(
                "notifications",
                bool(notifications.get("enabled")),
                (
                    f"enabled={notifications.get('enabled')}, "
                    f"telegram={notifications.get('telegram_configured')}, "
                    f"push_webhook={notifications.get('push_webhook_configured')}"
                ),
            ),
            DeploymentCheck(
                "market_data",
                True,
                f"stored_candle_sets={len(candle_summary)}; backfill recommended before production paper run",
            ),
            DeploymentCheck(
                "real_trading_default",
                not self.settings.real_trading_allowed,
                f"real_trading_allowed={self.settings.real_trading_allowed}",
            ),
        ]

        deployable = all(check.passed for check in checks if check.name != "real_trading_default")
        real_trading_ready = self.settings.real_trading_allowed and not security_issues and bool(candle_summary)
        return DeploymentReadiness(deployable=deployable, real_trading_ready=real_trading_ready, checks=checks)
