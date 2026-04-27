from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BacktestTrade:
    symbol: str
    side: str
    entry_time: int
    entry_price: float
    quantity: float
    notional: float
    stop_loss_price: float
    take_profit_price: float
    exit_time: int | None = None
    exit_price: float | None = None
    realized_pnl: float = 0.0
    exit_reason: str | None = None


@dataclass(frozen=True)
class BacktestResult:
    symbol: str
    interval: str
    starting_balance: float
    ending_balance: float
    profit: float
    profit_percent: float
    win_rate: float
    max_drawdown: float
    max_drawdown_percent: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    candles: int
    trades: list[BacktestTrade]

    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["trades"] = [asdict(trade) for trade in self.trades]
        return payload
