from tradbot.backtesting.models import BacktestResult, BacktestTrade
from tradbot.risk.engine import RiskEngine
from tradbot.risk.models import RiskConfig, RiskDecision, TradeProposal
from tradbot.strategy.signals import SignalAction, SignalGenerator


class BacktestEngine:
    def __init__(
        self,
        signal_generator: SignalGenerator | None = None,
        risk_engine: RiskEngine | None = None,
    ) -> None:
        self.signal_generator = signal_generator or SignalGenerator()
        self.risk_engine = risk_engine or RiskEngine(RiskConfig(max_open_trades=1))

    def run(
        self,
        candles: list[dict[str, object]],
        symbol: str,
        interval: str,
        starting_balance: float,
    ) -> BacktestResult:
        if starting_balance <= 0:
            raise ValueError("starting_balance must be positive")

        cash = starting_balance
        open_trade: BacktestTrade | None = None
        closed_trades: list[BacktestTrade] = []
        equity_curve: list[float] = [starting_balance]

        for index, candle in enumerate(candles):
            close_price = float(candle["close"])
            high_price = float(candle["high"])
            low_price = float(candle["low"])
            open_time = int(candle["open_time"])

            if open_trade is not None:
                closed = self._maybe_close_for_exit(open_trade, low_price, high_price, open_time)
                if closed is not None:
                    cash += closed.quantity * (closed.exit_price or close_price)
                    closed_trades.append(closed)
                    open_trade = None
                    equity_curve.append(cash)
                    continue

            signal = self.signal_generator.generate(candles[: index + 1])
            if open_trade is not None and signal.action == SignalAction.SELL:
                closed = self._close_trade(open_trade, close_price, open_time, signal.reason)
                cash += closed.quantity * close_price
                closed_trades.append(closed)
                open_trade = None
            elif open_trade is None and signal.action == SignalAction.BUY:
                proposal = TradeProposal(
                    symbol=symbol,
                    side="BUY",
                    entry_price=close_price,
                    wallet_balance=cash,
                    signal_confidence=signal.confidence,
                )
                assessment = self.risk_engine.assess(
                    proposal,
                    open_trades=0,
                    daily_realized_pnl=0.0,
                    emergency_stop=False,
                )
                if assessment.decision == RiskDecision.APPROVED:
                    cash -= assessment.notional
                    open_trade = BacktestTrade(
                        symbol=symbol.upper(),
                        side="BUY",
                        entry_time=open_time,
                        entry_price=close_price,
                        quantity=assessment.quantity,
                        notional=assessment.notional,
                        stop_loss_price=float(assessment.stop_loss_price or 0),
                        take_profit_price=float(assessment.take_profit_price or 0),
                    )

            equity_curve.append(cash + self._open_trade_value(open_trade, close_price))

        if open_trade is not None and candles:
            last = candles[-1]
            close_price = float(last["close"])
            closed = self._close_trade(open_trade, close_price, int(last["open_time"]), "end of backtest")
            cash += closed.quantity * close_price
            closed_trades.append(closed)
            equity_curve.append(cash)

        return self._result(symbol, interval, starting_balance, cash, equity_curve, closed_trades, len(candles))

    def _maybe_close_for_exit(
        self,
        trade: BacktestTrade,
        low_price: float,
        high_price: float,
        open_time: int,
    ) -> BacktestTrade | None:
        if low_price <= trade.stop_loss_price:
            return self._close_trade(trade, trade.stop_loss_price, open_time, "stop loss hit")
        if high_price >= trade.take_profit_price:
            return self._close_trade(trade, trade.take_profit_price, open_time, "take profit hit")
        return None

    def _close_trade(
        self,
        trade: BacktestTrade,
        exit_price: float,
        exit_time: int,
        reason: str,
    ) -> BacktestTrade:
        return BacktestTrade(
            symbol=trade.symbol,
            side=trade.side,
            entry_time=trade.entry_time,
            entry_price=trade.entry_price,
            quantity=trade.quantity,
            notional=trade.notional,
            stop_loss_price=trade.stop_loss_price,
            take_profit_price=trade.take_profit_price,
            exit_time=exit_time,
            exit_price=exit_price,
            realized_pnl=round((exit_price - trade.entry_price) * trade.quantity, 8),
            exit_reason=reason,
        )

    def _open_trade_value(self, trade: BacktestTrade | None, close_price: float) -> float:
        if trade is None:
            return 0.0
        return trade.quantity * close_price

    def _result(
        self,
        symbol: str,
        interval: str,
        starting_balance: float,
        ending_balance: float,
        equity_curve: list[float],
        trades: list[BacktestTrade],
        candle_count: int,
    ) -> BacktestResult:
        profit = ending_balance - starting_balance
        wins = [trade for trade in trades if trade.realized_pnl > 0]
        losses = [trade for trade in trades if trade.realized_pnl < 0]
        max_drawdown = self._max_drawdown(equity_curve)
        return BacktestResult(
            symbol=symbol.upper(),
            interval=interval,
            starting_balance=round(starting_balance, 8),
            ending_balance=round(ending_balance, 8),
            profit=round(profit, 8),
            profit_percent=round((profit / starting_balance) * 100, 4),
            win_rate=round((len(wins) / len(trades)) * 100, 4) if trades else 0.0,
            max_drawdown=round(max_drawdown, 8),
            max_drawdown_percent=round((max_drawdown / starting_balance) * 100, 4),
            total_trades=len(trades),
            winning_trades=len(wins),
            losing_trades=len(losses),
            candles=candle_count,
            trades=trades,
        )

    def _max_drawdown(self, equity_curve: list[float]) -> float:
        peak = equity_curve[0] if equity_curve else 0.0
        max_drawdown = 0.0
        for equity in equity_curve:
            peak = max(peak, equity)
            max_drawdown = max(max_drawdown, peak - equity)
        return max_drawdown
