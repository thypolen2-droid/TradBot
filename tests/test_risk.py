from pathlib import Path

from tradbot.config import Settings
from tradbot.risk.engine import RiskEngine
from tradbot.risk.models import RiskConfig, RiskDecision, TradeProposal
from tradbot.risk.service import RiskService
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.state import set_emergency_stop


def test_risk_approves_and_caps_position_size() -> None:
    engine = RiskEngine(RiskConfig(risk_per_trade_percent=1, max_trade_size_percent=25, stop_loss_percent=1))
    proposal = TradeProposal(symbol="BTCUSDT", side="BUY", entry_price=100.0, wallet_balance=1000.0)

    assessment = engine.assess(proposal, open_trades=0, daily_realized_pnl=0.0, emergency_stop=False)

    assert assessment.decision == RiskDecision.APPROVED
    assert assessment.quantity == 2.5
    assert assessment.notional == 250.0
    assert assessment.max_loss_amount == 2.5
    assert assessment.stop_loss_price == 99.0
    assert assessment.take_profit_price == 102.0


def test_risk_rejects_when_open_trade_limit_reached() -> None:
    engine = RiskEngine(RiskConfig(max_open_trades=1))
    proposal = TradeProposal(symbol="BTCUSDT", side="BUY", entry_price=100.0, wallet_balance=1000.0)

    assessment = engine.assess(proposal, open_trades=1, daily_realized_pnl=0.0, emergency_stop=False)

    assert assessment.decision == RiskDecision.REJECTED
    assert assessment.reason == "Maximum open trades limit reached"


def test_risk_rejects_daily_loss_limit() -> None:
    engine = RiskEngine(RiskConfig(daily_loss_limit_percent=3))
    proposal = TradeProposal(symbol="BTCUSDT", side="BUY", entry_price=100.0, wallet_balance=1000.0)

    assessment = engine.assess(proposal, open_trades=0, daily_realized_pnl=-30.0, emergency_stop=False)

    assert assessment.decision == RiskDecision.REJECTED
    assert assessment.reason == "Daily loss limit reached"


def test_risk_rejects_emergency_stop() -> None:
    engine = RiskEngine()
    proposal = TradeProposal(symbol="BTCUSDT", side="BUY", entry_price=100.0, wallet_balance=1000.0)

    assessment = engine.assess(proposal, open_trades=0, daily_realized_pnl=0.0, emergency_stop=True)

    assert assessment.decision == RiskDecision.REJECTED
    assert assessment.reason == "Emergency stop is enabled"


def test_risk_service_reads_emergency_stop(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}")
    initialize_database(settings)
    with get_connection(settings) as connection:
        set_emergency_stop(connection, True)

    assessment = RiskService(settings).assess_trade(
        TradeProposal(symbol="ETHUSDT", side="BUY", entry_price=2000.0, wallet_balance=1000.0)
    )

    assert assessment.decision == RiskDecision.REJECTED
    assert assessment.emergency_stop is True
