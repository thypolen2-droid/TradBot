from tradbot.config import Settings
from tradbot.notifications.service import NotificationService
from tradbot.risk.engine import RiskEngine
from tradbot.risk.models import RiskAssessment, RiskConfig, TradeProposal
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.state import is_emergency_stop_enabled, set_emergency_stop
from tradbot.storage.trades import count_open_trades, get_daily_realized_pnl


class RiskService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = RiskEngine(
            RiskConfig(
                risk_per_trade_percent=settings.risk_per_trade_percent,
                max_trade_size_percent=settings.max_trade_size_percent,
                stop_loss_percent=settings.stop_loss_percent,
                take_profit_percent=settings.take_profit_percent,
                daily_loss_limit_percent=settings.daily_loss_limit_percent,
                max_open_trades=settings.max_open_trades,
            )
        )

    def assess_trade(self, proposal: TradeProposal) -> RiskAssessment:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            open_trades = count_open_trades(connection)
            daily_pnl = get_daily_realized_pnl(connection)
            emergency_stop = is_emergency_stop_enabled(connection)
        return self.engine.assess(proposal, open_trades, daily_pnl, emergency_stop)

    def set_emergency_stop(self, enabled: bool) -> None:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            set_emergency_stop(connection, enabled)
        NotificationService(self.settings).notify_emergency_stop(enabled)

    def status(self) -> dict[str, object]:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            return {
                "emergency_stop": is_emergency_stop_enabled(connection),
                "open_trades": count_open_trades(connection),
                "daily_realized_pnl": get_daily_realized_pnl(connection),
                "config": {
                    "risk_per_trade_percent": self.settings.risk_per_trade_percent,
                    "max_trade_size_percent": self.settings.max_trade_size_percent,
                    "stop_loss_percent": self.settings.stop_loss_percent,
                    "take_profit_percent": self.settings.take_profit_percent,
                    "daily_loss_limit_percent": self.settings.daily_loss_limit_percent,
                    "max_open_trades": self.settings.max_open_trades,
                },
            }
