from dataclasses import asdict, dataclass
from enum import StrEnum


class ExecutionStatus(StrEnum):
    FILLED = "FILLED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"
    SKIPPED = "SKIPPED"


@dataclass(frozen=True)
class ExecutionResult:
    status: ExecutionStatus
    mode: str
    symbol: str
    side: str
    price: float
    quantity: float
    notional: float
    reason: str
    trade_id: int | None = None
    realized_pnl: float = 0.0
    stop_loss_price: float | None = None
    take_profit_price: float | None = None

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["status"] = self.status.value
        return payload
