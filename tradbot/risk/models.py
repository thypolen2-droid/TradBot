from dataclasses import asdict, dataclass
from enum import StrEnum


class RiskDecision(StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class RiskConfig:
    risk_per_trade_percent: float = 1.0
    max_trade_size_percent: float = 25.0
    stop_loss_percent: float = 1.0
    take_profit_percent: float = 2.0
    daily_loss_limit_percent: float = 3.0
    max_open_trades: int = 1


@dataclass(frozen=True)
class TradeProposal:
    symbol: str
    side: str
    entry_price: float
    wallet_balance: float
    signal_confidence: float = 0.0


@dataclass(frozen=True)
class RiskAssessment:
    decision: RiskDecision
    reason: str
    symbol: str
    side: str
    entry_price: float
    quantity: float
    notional: float
    max_loss_amount: float
    stop_loss_price: float | None
    take_profit_price: float | None
    daily_loss_amount: float
    daily_loss_limit_amount: float
    emergency_stop: bool
    open_trades: int

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["decision"] = self.decision.value
        return payload
