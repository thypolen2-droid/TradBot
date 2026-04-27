from collections import defaultdict

from tradbot.config import Settings
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.trades import list_trades
from tradbot.storage.wallet import list_balances


class AnalyticsService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def paper_summary(self, limit: int = 500) -> dict[str, object]:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            trades = list_trades(connection, limit=limit)
            balances = list_balances(connection)

        closed = [trade for trade in trades if trade["status"] == "CLOSED"]
        open_trades = [trade for trade in trades if trade["status"] == "OPEN"]
        wins = [trade for trade in closed if float(trade["realized_pnl"]) > 0]
        losses = [trade for trade in closed if float(trade["realized_pnl"]) < 0]
        realized_pnl = sum(float(trade["realized_pnl"]) for trade in closed)
        gross_profit = sum(float(trade["realized_pnl"]) for trade in wins)
        gross_loss = abs(sum(float(trade["realized_pnl"]) for trade in losses))
        profit_factor = (gross_profit / gross_loss) if gross_loss else None
        drawdown = self._realized_drawdown(list(reversed(closed)))

        by_symbol: dict[str, dict[str, object]] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "losses": 0, "realized_pnl": 0.0}
        )
        for trade in closed:
            row = by_symbol[str(trade["symbol"])]
            row["trades"] = int(row["trades"]) + 1
            row["realized_pnl"] = float(row["realized_pnl"]) + float(trade["realized_pnl"])
            if float(trade["realized_pnl"]) > 0:
                row["wins"] = int(row["wins"]) + 1
            elif float(trade["realized_pnl"]) < 0:
                row["losses"] = int(row["losses"]) + 1

        return {
            "balances": balances,
            "total_trades": len(trades),
            "closed_trades": len(closed),
            "open_trades": len(open_trades),
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate": round((len(wins) / len(closed)) * 100, 4) if closed else 0.0,
            "realized_pnl": round(realized_pnl, 8),
            "gross_profit": round(gross_profit, 8),
            "gross_loss": round(gross_loss, 8),
            "profit_factor": round(profit_factor, 6) if profit_factor is not None else None,
            "max_realized_drawdown": round(drawdown, 8),
            "by_symbol": dict(by_symbol),
        }

    def _realized_drawdown(self, closed_trades: list[dict[str, object]]) -> float:
        equity = 0.0
        peak = 0.0
        max_drawdown = 0.0
        for trade in closed_trades:
            equity += float(trade["realized_pnl"])
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
        return max_drawdown
