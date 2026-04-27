from tradbot.config import Settings
from tradbot.trading.binance import BinanceTradingClient
from tradbot.trading.models import ExecutionResult, ExecutionStatus
from tradbot.trading.paper import PaperTradingEngine


class TradingService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.paper = PaperTradingEngine(settings)
        self.real = BinanceTradingClient(settings)

    async def place_real_market_order(self, symbol: str, side: str, quantity: float) -> ExecutionResult:
        if not self.settings.real_trading_allowed:
            return ExecutionResult(
                status=ExecutionStatus.REJECTED,
                mode="real",
                symbol=symbol.upper(),
                side=side.upper(),
                price=0.0,
                quantity=quantity,
                notional=0.0,
                reason="Real trading is disabled",
            )

        try:
            order = await self.real.place_market_order(symbol, side, quantity)
        except Exception as exc:
            return ExecutionResult(
                status=ExecutionStatus.REJECTED,
                mode="real",
                symbol=symbol.upper(),
                side=side.upper(),
                price=0.0,
                quantity=quantity,
                notional=0.0,
                reason=f"Binance order failed: {exc}",
            )

        executed_qty = float(order.get("executedQty", quantity))
        quote_qty = float(order.get("cummulativeQuoteQty", 0.0))
        average_price = quote_qty / executed_qty if executed_qty else 0.0
        return ExecutionResult(
            status=ExecutionStatus.FILLED,
            mode="real",
            symbol=symbol.upper(),
            side=side.upper(),
            price=round(average_price, 8),
            quantity=executed_qty,
            notional=quote_qty,
            reason="Real market order placed",
        )

    async def validate_real_balances(self) -> dict[str, object]:
        if not self.settings.real_trading_allowed:
            return {"ok": False, "reason": "Real trading is disabled", "balances": []}
        try:
            account = await self.real.get_account()
        except Exception as exc:
            return {"ok": False, "reason": f"Could not fetch Binance account: {exc}", "balances": []}
        balances = [
            balance
            for balance in account.get("balances", [])
            if float(balance.get("free", 0.0)) > 0 or float(balance.get("locked", 0.0)) > 0
        ]
        return {"ok": True, "reason": "Balances fetched", "balances": balances}
