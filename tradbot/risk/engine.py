from tradbot.risk.models import RiskAssessment, RiskConfig, RiskDecision, TradeProposal


class RiskEngine:
    def __init__(self, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig()

    def assess(
        self,
        proposal: TradeProposal,
        open_trades: int,
        daily_realized_pnl: float,
        emergency_stop: bool,
    ) -> RiskAssessment:
        normalized_side = proposal.side.upper()
        if emergency_stop:
            return self._rejected(proposal, "Emergency stop is enabled", open_trades, daily_realized_pnl, True)
        if normalized_side != "BUY":
            return self._rejected(proposal, "Risk engine only sizes new BUY entries", open_trades, daily_realized_pnl, False)
        if proposal.entry_price <= 0:
            return self._rejected(proposal, "Entry price must be positive", open_trades, daily_realized_pnl, False)
        if proposal.wallet_balance <= 0:
            return self._rejected(proposal, "Wallet balance must be positive", open_trades, daily_realized_pnl, False)
        if open_trades >= self.config.max_open_trades:
            return self._rejected(proposal, "Maximum open trades limit reached", open_trades, daily_realized_pnl, False)

        daily_loss_limit_amount = self._daily_loss_limit_amount(proposal.wallet_balance)
        if daily_realized_pnl <= -daily_loss_limit_amount:
            return self._rejected(proposal, "Daily loss limit reached", open_trades, daily_realized_pnl, False)

        stop_loss_price = self.stop_loss_price(proposal.entry_price)
        take_profit_price = self.take_profit_price(proposal.entry_price)
        max_loss_amount = self._risk_amount(proposal.wallet_balance)
        stop_distance = proposal.entry_price - stop_loss_price
        risk_quantity = max_loss_amount / stop_distance
        max_notional = self._max_notional(proposal.wallet_balance)
        max_quantity = max_notional / proposal.entry_price
        quantity = max(0.0, min(risk_quantity, max_quantity))
        notional = quantity * proposal.entry_price

        if quantity <= 0:
            return self._rejected(proposal, "Position size is zero", open_trades, daily_realized_pnl, False)

        actual_max_loss = quantity * stop_distance
        return RiskAssessment(
            decision=RiskDecision.APPROVED,
            reason="Risk checks passed",
            symbol=proposal.symbol.upper(),
            side=normalized_side,
            entry_price=proposal.entry_price,
            quantity=round(quantity, 8),
            notional=round(notional, 8),
            max_loss_amount=round(actual_max_loss, 8),
            stop_loss_price=round(stop_loss_price, 8),
            take_profit_price=round(take_profit_price, 8),
            daily_loss_amount=round(abs(min(daily_realized_pnl, 0.0)), 8),
            daily_loss_limit_amount=round(daily_loss_limit_amount, 8),
            emergency_stop=emergency_stop,
            open_trades=open_trades,
        )

    def stop_loss_price(self, entry_price: float) -> float:
        return entry_price * (1 - (self.config.stop_loss_percent / 100))

    def take_profit_price(self, entry_price: float) -> float:
        return entry_price * (1 + (self.config.take_profit_percent / 100))

    def _risk_amount(self, wallet_balance: float) -> float:
        return wallet_balance * (self.config.risk_per_trade_percent / 100)

    def _max_notional(self, wallet_balance: float) -> float:
        return wallet_balance * (self.config.max_trade_size_percent / 100)

    def _daily_loss_limit_amount(self, wallet_balance: float) -> float:
        return wallet_balance * (self.config.daily_loss_limit_percent / 100)

    def _rejected(
        self,
        proposal: TradeProposal,
        reason: str,
        open_trades: int,
        daily_realized_pnl: float,
        emergency_stop: bool,
    ) -> RiskAssessment:
        daily_loss_limit_amount = self._daily_loss_limit_amount(max(proposal.wallet_balance, 0.0))
        return RiskAssessment(
            decision=RiskDecision.REJECTED,
            reason=reason,
            symbol=proposal.symbol.upper(),
            side=proposal.side.upper(),
            entry_price=proposal.entry_price,
            quantity=0.0,
            notional=0.0,
            max_loss_amount=0.0,
            stop_loss_price=None,
            take_profit_price=None,
            daily_loss_amount=round(abs(min(daily_realized_pnl, 0.0)), 8),
            daily_loss_limit_amount=round(daily_loss_limit_amount, 8),
            emergency_stop=emergency_stop,
            open_trades=open_trades,
        )
