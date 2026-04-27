from tradbot.config import Settings
from tradbot.notifications.service import NotificationService
from tradbot.risk.models import RiskDecision, TradeProposal
from tradbot.risk.service import RiskService
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.trades import close_trade, create_open_trade, get_trade, list_trades
from tradbot.storage.wallet import add_balance, get_balance, initialize_paper_wallet, list_balances, subtract_balance
from tradbot.trading.models import ExecutionResult, ExecutionStatus
from tradbot.trading.symbols import split_symbol


class PaperTradingEngine:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.risk_service = RiskService(settings)

    def initialize_wallet(self) -> None:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            initialize_paper_wallet(connection, self.settings.paper_initial_balance)

    def status(self) -> dict[str, object]:
        self.initialize_wallet()
        with get_connection(self.settings) as connection:
            return {
                "balances": list_balances(connection),
                "open_trades": list_trades(connection, status="OPEN"),
                "recent_trades": list_trades(connection, limit=25),
            }

    def buy(
        self,
        symbol: str,
        entry_price: float,
        signal_confidence: float = 0.0,
        reason: str = "paper buy",
    ) -> ExecutionResult:
        self.initialize_wallet()
        base_asset, quote_asset = split_symbol(symbol)

        with get_connection(self.settings) as connection:
            wallet_balance = float(get_balance(connection, quote_asset)["free"])

        proposal = TradeProposal(
            symbol=symbol,
            side="BUY",
            entry_price=entry_price,
            wallet_balance=wallet_balance,
            signal_confidence=signal_confidence,
        )
        assessment = self.risk_service.assess_trade(proposal)
        if assessment.decision != RiskDecision.APPROVED:
            if assessment.reason == "Daily loss limit reached":
                NotificationService(self.settings).notify_loss_limit_hit(
                    f"Paper BUY rejected for {symbol.upper()} at {entry_price}: {assessment.reason}"
                )
            return ExecutionResult(
                status=ExecutionStatus.REJECTED,
                mode="paper",
                symbol=symbol.upper(),
                side="BUY",
                price=entry_price,
                quantity=0.0,
                notional=0.0,
                reason=assessment.reason,
            )

        with get_connection(self.settings) as connection:
            subtract_balance(connection, quote_asset, assessment.notional)
            add_balance(connection, base_asset, assessment.quantity)
            trade_id = create_open_trade(
                connection=connection,
                exchange=self.settings.exchange_name,
                symbol=symbol,
                mode="paper",
                side="BUY",
                quantity=assessment.quantity,
                price=entry_price,
                stop_loss_price=assessment.stop_loss_price,
                take_profit_price=assessment.take_profit_price,
                reason=reason,
            )

        result = ExecutionResult(
            status=ExecutionStatus.FILLED,
            mode="paper",
            symbol=symbol.upper(),
            side="BUY",
            price=entry_price,
            quantity=assessment.quantity,
            notional=assessment.notional,
            reason="Paper trade opened",
            trade_id=trade_id,
            stop_loss_price=assessment.stop_loss_price,
            take_profit_price=assessment.take_profit_price,
        )
        NotificationService(self.settings).notify_trade_executed(
            f"Paper BUY {result.symbol} qty={result.quantity} price={result.price} notional={result.notional}"
        )
        return result

    def close(self, trade_id: int, exit_price: float, reason: str = "manual close") -> ExecutionResult:
        self.initialize_wallet()
        with get_connection(self.settings) as connection:
            trade = get_trade(connection, trade_id)
            if trade is None or trade["status"] != "OPEN":
                return ExecutionResult(
                    status=ExecutionStatus.REJECTED,
                    mode="paper",
                    symbol="",
                    side="SELL",
                    price=exit_price,
                    quantity=0.0,
                    notional=0.0,
                    reason="Open trade not found",
                    trade_id=trade_id,
                )

            symbol = str(trade["symbol"])
            base_asset, quote_asset = split_symbol(symbol)
            quantity = float(trade["quantity"])
            entry_price = float(trade["price"])
            notional = quantity * exit_price
            realized_pnl = (exit_price - entry_price) * quantity

            subtract_balance(connection, base_asset, quantity)
            add_balance(connection, quote_asset, notional)
            close_trade(connection, trade_id, exit_price, realized_pnl, reason)

        result = ExecutionResult(
            status=ExecutionStatus.CLOSED,
            mode="paper",
            symbol=symbol,
            side="SELL",
            price=exit_price,
            quantity=quantity,
            notional=round(notional, 8),
            reason=reason,
            trade_id=trade_id,
            realized_pnl=round(realized_pnl, 8),
        )
        NotificationService(self.settings).notify_trade_executed(
            f"Paper SELL {result.symbol} qty={result.quantity} price={result.price} realized_pnl={result.realized_pnl}"
        )
        return result

    def evaluate_exits(self, symbol: str, current_price: float) -> list[ExecutionResult]:
        self.initialize_wallet()
        with get_connection(self.settings) as connection:
            open_trades = [
                trade
                for trade in list_trades(connection, status="OPEN", limit=500)
                if str(trade["symbol"]).upper() == symbol.upper()
            ]

        results: list[ExecutionResult] = []
        for trade in open_trades:
            stop_loss = trade["stop_loss_price"]
            take_profit = trade["take_profit_price"]
            if stop_loss is not None and current_price <= float(stop_loss):
                results.append(self.close(int(trade["id"]), current_price, "stop loss hit"))
            elif take_profit is not None and current_price >= float(take_profit):
                results.append(self.close(int(trade["id"]), current_price, "take profit hit"))

        if not results:
            results.append(
                ExecutionResult(
                    status=ExecutionStatus.SKIPPED,
                    mode="paper",
                    symbol=symbol.upper(),
                    side="SELL",
                    price=current_price,
                    quantity=0.0,
                    notional=0.0,
                    reason="No exit condition hit",
                )
            )
        return results
