import argparse
import asyncio
import logging

from tradbot.ai.retrain import AutoRetrainService
from tradbot.ai.service import AiService
from tradbot.analytics.service import AnalyticsService
from tradbot.backtesting.service import BacktestService
from tradbot.config import get_settings
from tradbot.deployment.readiness import DeploymentReadinessService
from tradbot.logging_config import configure_logging
from tradbot.market_data.service import MarketDataService
from tradbot.market_data.multipair import MultiPairService
from tradbot.notifications.service import NotificationService
from tradbot.risk.models import TradeProposal
from tradbot.risk.service import RiskService
from tradbot.security.credentials import validate_real_trading_security
from tradbot.security.crypto import encrypt_secret, generate_secret_key
from tradbot.storage.candles import get_candle_summary
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.prices import get_latest_prices
from tradbot.strategy.service import StrategyService
from tradbot.strategy.comparison import StrategyComparisonService
from tradbot.testing.readiness import ReadinessService
from tradbot.trading.service import TradingService


logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tradbot", description="TradBot utilities")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Create or migrate the SQLite database")

    fetch_parser = subparsers.add_parser("fetch-ohlcv", help="Fetch and store Binance OHLCV candles")
    fetch_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    fetch_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    fetch_parser.add_argument("--limit", type=int, default=500, help="Number of candles to fetch, max 1000")

    backfill_parser = subparsers.add_parser("backfill-history", help="Fetch and store historical candles")
    backfill_parser.add_argument("--symbols", default=None, help="Comma-separated symbols, defaults to settings")
    backfill_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    backfill_parser.add_argument("--days", type=int, default=365, help="Days of history to backfill")
    backfill_parser.add_argument("--limit-per-request", type=int, default=1000, help="Binance request page size")

    stream_parser = subparsers.add_parser("stream-prices", help="Print live trade prices from Binance")
    stream_parser.add_argument("--symbols", default=None, help="Comma-separated symbols, defaults to settings")
    stream_parser.add_argument("--max-events", type=int, default=20, help="Stop after this many price events")
    stream_parser.add_argument("--store", action="store_true", help="Persist stream ticks and latest prices")

    subparsers.add_parser("market-summary", help="Show stored candle and latest-price summary")

    signal_parser = subparsers.add_parser("strategy-signal", help="Generate a strategy signal from stored candles")
    signal_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    signal_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    signal_parser.add_argument("--limit", type=int, default=250, help="Number of recent candles to evaluate")

    risk_parser = subparsers.add_parser("risk-check", help="Assess a proposed BUY trade against risk rules")
    risk_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    risk_parser.add_argument("--side", default="BUY", help="Trade side, currently BUY for new entries")
    risk_parser.add_argument("--entry-price", type=float, required=True, help="Proposed entry price")
    risk_parser.add_argument("--wallet-balance", type=float, required=True, help="Wallet balance in quote currency")
    risk_parser.add_argument("--signal-confidence", type=float, default=0.0, help="Signal confidence from strategy")

    emergency_parser = subparsers.add_parser("emergency-stop", help="Enable, disable, or view emergency stop")
    emergency_group = emergency_parser.add_mutually_exclusive_group()
    emergency_group.add_argument("--on", action="store_true", help="Enable emergency stop")
    emergency_group.add_argument("--off", action="store_true", help="Disable emergency stop")

    paper_buy_parser = subparsers.add_parser("paper-buy", help="Open a risk-gated paper BUY trade")
    paper_buy_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    paper_buy_parser.add_argument("--entry-price", type=float, required=True, help="Paper entry price")
    paper_buy_parser.add_argument("--signal-confidence", type=float, default=0.0, help="Strategy signal confidence")
    paper_buy_parser.add_argument("--reason", default="paper buy", help="Trade reason")

    paper_close_parser = subparsers.add_parser("paper-close", help="Close an open paper trade")
    paper_close_parser.add_argument("--trade-id", type=int, required=True, help="Trade id to close")
    paper_close_parser.add_argument("--exit-price", type=float, required=True, help="Paper exit price")
    paper_close_parser.add_argument("--reason", default="manual close", help="Close reason")

    paper_evaluate_parser = subparsers.add_parser("paper-evaluate", help="Evaluate stop-loss/take-profit exits")
    paper_evaluate_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    paper_evaluate_parser.add_argument("--current-price", type=float, required=True, help="Current market price")

    subparsers.add_parser("paper-status", help="Show paper balances and trades")

    real_order_parser = subparsers.add_parser("real-order", help="Place a guarded Binance real market order")
    real_order_parser.add_argument("--symbol", required=True, help="Symbol such as BTCUSDT")
    real_order_parser.add_argument("--side", required=True, choices=["BUY", "SELL"], help="Order side")
    real_order_parser.add_argument("--quantity", type=float, required=True, help="Base asset quantity")

    subparsers.add_parser("real-balances", help="Validate Binance real account balances")

    backtest_parser = subparsers.add_parser("backtest", help="Run a backtest from stored candles")
    backtest_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    backtest_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    backtest_parser.add_argument("--starting-balance", type=float, default=None, help="Starting quote balance")
    backtest_parser.add_argument("--limit", type=int, default=10000, help="Recent candle limit to replay")
    backtest_parser.add_argument("--show-trades", action="store_true", help="Print individual backtest trades")

    ai_dataset_parser = subparsers.add_parser("ai-dataset", help="Build an AI feature dataset preview")
    ai_dataset_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    ai_dataset_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    ai_dataset_parser.add_argument("--limit", type=int, default=20000, help="Recent candle limit")
    ai_dataset_parser.add_argument("--horizon", type=int, default=3, help="Forward candles used for target label")
    ai_dataset_parser.add_argument("--threshold", type=float, default=0.005, help="Target return threshold")

    ai_train_parser = subparsers.add_parser("ai-train", help="Train and validate the baseline AI model")
    ai_train_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    ai_train_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    ai_train_parser.add_argument("--limit", type=int, default=20000, help="Recent candle limit")
    ai_train_parser.add_argument("--horizon", type=int, default=3, help="Forward candles used for target label")
    ai_train_parser.add_argument("--threshold", type=float, default=0.005, help="Target return threshold")

    ai_predict_parser = subparsers.add_parser("ai-predict", help="Run an advisory AI prediction")
    ai_predict_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    ai_predict_parser.add_argument("--interval", default=None, help="Kline interval such as 1m, 5m, 1h, 1d")
    ai_predict_parser.add_argument("--limit", type=int, default=250, help="Recent candle limit")

    auto_retrain_parser = subparsers.add_parser("ai-auto-retrain", help="Auto-retrain AI models for one or more symbols")
    auto_retrain_parser.add_argument("--symbols", default=None, help="Comma-separated symbols, defaults to settings")
    auto_retrain_parser.add_argument("--interval", default=None, help="Kline interval")
    auto_retrain_parser.add_argument("--limit", type=int, default=20000, help="Recent candle limit")
    auto_retrain_parser.add_argument("--horizon", type=int, default=3, help="Forward candles used for target label")
    auto_retrain_parser.add_argument("--threshold", type=float, default=0.005, help="Target return threshold")
    auto_retrain_parser.add_argument("--min-rows", type=int, default=50, help="Minimum feature rows required")

    compare_parser = subparsers.add_parser("strategy-compare", help="Compare strategy presets with backtests")
    compare_parser.add_argument("--symbol", default=None, help="Symbol such as BTCUSDT")
    compare_parser.add_argument("--interval", default=None, help="Kline interval")
    compare_parser.add_argument("--limit", type=int, default=10000, help="Recent candle limit")

    multipair_parser = subparsers.add_parser("multi-pair", help="Analyze configured or provided trading pairs")
    multipair_parser.add_argument("--symbols", default=None, help="Comma-separated symbols, defaults to settings")
    multipair_parser.add_argument("--interval", default=None, help="Kline interval")
    multipair_parser.add_argument("--limit", type=int, default=250, help="Recent candle limit")

    analytics_parser = subparsers.add_parser("analytics", help="Show advanced paper trading analytics")
    analytics_parser.add_argument("--limit", type=int, default=500, help="Recent trade limit")

    notifications_parser = subparsers.add_parser("notifications", help="Show notification status and recent events")
    notifications_parser.add_argument("--limit", type=int, default=10, help="Recent event limit")

    subparsers.add_parser("notification-test", help="Send a test notification")

    subparsers.add_parser("paper-readiness", help="Check readiness for the 2-4 week paper trading run")

    subparsers.add_parser("deploy-readiness", help="Check backend deployment readiness")

    security_parser = subparsers.add_parser("security-status", help="Show security posture")
    security_parser.add_argument("--show-issues", action="store_true", help="Print detailed issues")

    subparsers.add_parser("security-generate-secret-key", help="Generate a SECRET_KEY value")

    encrypt_parser = subparsers.add_parser("security-encrypt-secret", help="Encrypt a secret using SECRET_KEY")
    encrypt_parser.add_argument("--value", required=True, help="Secret value to encrypt")

    return parser


async def fetch_ohlcv(symbol: str | None, interval: str | None, limit: int) -> None:
    settings = get_settings()
    service = MarketDataService(settings)
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    active_interval = interval or settings.default_interval

    try:
        result = await service.fetch_recent(active_symbol, active_interval, limit=limit)
    except Exception as exc:
        logger.error("Could not fetch Binance candles for %s %s: %s", active_symbol, active_interval, exc)
        return

    logger.info(
        "Fetched %s and stored %s candle rows for %s %s",
        result.fetched,
        result.stored,
        result.symbol,
        result.interval,
    )


async def backfill_history(
    symbols_arg: str | None,
    interval: str | None,
    days: int,
    limit_per_request: int,
) -> None:
    settings = get_settings()
    symbols = parse_symbols(symbols_arg) if symbols_arg else settings.trading_symbols
    active_interval = interval or settings.default_interval
    service = MarketDataService(settings)

    try:
        results = await service.backfill_history(symbols, active_interval, days, limit_per_request)
    except Exception as exc:
        logger.error("Could not backfill Binance history: %s", exc)
        return

    for result in results:
        logger.info(
            "Backfill result %s %s: fetched=%s stored=%s",
            result.symbol,
            result.interval,
            result.fetched,
            result.stored,
        )


async def stream_prices(symbols_arg: str | None, max_events: int, store: bool) -> None:
    settings = get_settings()
    symbols = parse_symbols(symbols_arg) if symbols_arg else settings.trading_symbols
    service = MarketDataService(settings)

    seen = 0
    try:
        async for event in service.client.stream_ticker(symbols):
            if store:
                service.store_ticker_event(event)
            print(f"{event.symbol} {event.price:.8f} event_time={event.event_time}")
            seen += 1
            if seen >= max_events:
                break
    except Exception as exc:
        logger.error("Could not stream Binance prices: %s", exc)


def parse_symbols(symbols_arg: str) -> list[str]:
    return [symbol.strip().upper() for symbol in symbols_arg.split(",") if symbol.strip()]


def show_market_summary() -> None:
    settings = get_settings()
    initialize_database(settings)
    with get_connection(settings) as connection:
        candle_rows = get_candle_summary(connection)
        price_rows = get_latest_prices(connection)

    print("Candles:")
    if candle_rows:
        for row in candle_rows:
            print(
                f"- {row['exchange']} {row['symbol']} {row['interval']}: "
                f"{row['candle_count']} candles "
                f"({row['first_open_time']} -> {row['last_open_time']})"
            )
    else:
        print("- none")

    print("Latest prices:")
    if price_rows:
        for row in price_rows:
            print(f"- {row['exchange']} {row['symbol']}: {row['price']} event_time={row['event_time']}")
    else:
        print("- none")


def show_strategy_signal(symbol: str | None, interval: str | None, limit: int) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    signal = StrategyService(settings).generate_signal(active_symbol, interval, limit)
    payload = signal.to_dict()
    indicators = payload["indicators"] or {}

    print(f"Signal: {payload['action']} confidence={payload['confidence']}")
    print(f"Reason: {payload['reason']}")
    if indicators:
        print(
            "Indicators: "
            f"close={indicators['close']} "
            f"ema50={indicators['ema_50']} "
            f"ema200={indicators['ema_200']} "
            f"rsi14={indicators['rsi_14']} "
            f"volume_ratio={indicators['volume_ratio']}"
        )


def show_risk_check(
    symbol: str | None,
    side: str,
    entry_price: float,
    wallet_balance: float,
    signal_confidence: float,
) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    proposal = TradeProposal(
        symbol=active_symbol,
        side=side,
        entry_price=entry_price,
        wallet_balance=wallet_balance,
        signal_confidence=signal_confidence,
    )
    assessment = RiskService(settings).assess_trade(proposal).to_dict()
    print(f"Risk: {assessment['decision']}")
    print(f"Reason: {assessment['reason']}")
    print(
        "Sizing: "
        f"quantity={assessment['quantity']} "
        f"notional={assessment['notional']} "
        f"max_loss={assessment['max_loss_amount']}"
    )
    print(
        "Exit levels: "
        f"stop_loss={assessment['stop_loss_price']} "
        f"take_profit={assessment['take_profit_price']}"
    )


def handle_emergency_stop(enable: bool, disable: bool) -> None:
    settings = get_settings()
    service = RiskService(settings)
    if enable:
        service.set_emergency_stop(True)
    elif disable:
        service.set_emergency_stop(False)
    status = service.status()
    print(f"Emergency stop: {status['emergency_stop']}")
    print(f"Open trades: {status['open_trades']}")
    print(f"Daily realized PnL: {status['daily_realized_pnl']}")


def show_paper_buy(symbol: str | None, entry_price: float, signal_confidence: float, reason: str) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    result = TradingService(settings).paper.buy(active_symbol, entry_price, signal_confidence, reason)
    print_execution_result(result.to_dict())


def show_paper_close(trade_id: int, exit_price: float, reason: str) -> None:
    result = TradingService(get_settings()).paper.close(trade_id, exit_price, reason)
    print_execution_result(result.to_dict())


def show_paper_evaluate(symbol: str | None, current_price: float) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    results = TradingService(settings).paper.evaluate_exits(active_symbol, current_price)
    for result in results:
        print_execution_result(result.to_dict())


def show_paper_status() -> None:
    status = TradingService(get_settings()).paper.status()
    print("Balances:")
    for balance in status["balances"]:
        print(f"- {balance['asset']}: free={balance['free']} locked={balance['locked']}")
    print("Open trades:")
    open_trades = status["open_trades"]
    if open_trades:
        for trade in open_trades:
            print(
                f"- #{trade['id']} {trade['symbol']} qty={trade['quantity']} "
                f"entry={trade['price']} stop={trade['stop_loss_price']} take={trade['take_profit_price']}"
            )
    else:
        print("- none")


async def show_real_order(symbol: str, side: str, quantity: float) -> None:
    result = await TradingService(get_settings()).place_real_market_order(symbol, side, quantity)
    print_execution_result(result.to_dict())


async def show_real_balances() -> None:
    result = await TradingService(get_settings()).validate_real_balances()
    print(f"Real balances: ok={result['ok']} reason={result['reason']}")
    for balance in result["balances"]:
        print(f"- {balance['asset']}: free={balance['free']} locked={balance['locked']}")


def show_backtest(
    symbol: str | None,
    interval: str | None,
    starting_balance: float | None,
    limit: int,
    show_trades: bool,
) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    result = BacktestService(settings).run(active_symbol, interval, starting_balance, limit)
    print(f"Backtest: {result.symbol} {result.interval} candles={result.candles}")
    print(
        "Performance: "
        f"start={result.starting_balance} end={result.ending_balance} "
        f"profit={result.profit} ({result.profit_percent}%)"
    )
    print(
        "Trades: "
        f"total={result.total_trades} wins={result.winning_trades} "
        f"losses={result.losing_trades} win_rate={result.win_rate}%"
    )
    print(f"Drawdown: {result.max_drawdown} ({result.max_drawdown_percent}%)")
    if show_trades:
        for trade in result.trades:
            print(
                f"- {trade.symbol} entry={trade.entry_price} exit={trade.exit_price} "
                f"qty={trade.quantity} pnl={trade.realized_pnl} reason={trade.exit_reason}"
            )


def show_ai_dataset(symbol: str | None, interval: str | None, limit: int, horizon: int, threshold: float) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    rows = AiService(settings).build_dataset(active_symbol, interval, limit, horizon, threshold)
    print(f"AI dataset: {active_symbol} rows={len(rows)}")
    for row in rows[-5:]:
        print(f"- time={row['open_time']} target={row['target']} future_return={row['future_return']}")


def show_ai_train(symbol: str | None, interval: str | None, limit: int, horizon: int, threshold: float) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    try:
        metrics = AiService(settings).train(active_symbol, interval, limit, horizon, threshold)
    except ValueError as exc:
        print(f"AI training skipped: {exc}")
        return
    print(
        "AI validation: "
        f"samples={metrics.samples} train={metrics.train_samples} validation={metrics.validation_samples} "
        f"accuracy={metrics.accuracy} precision={metrics.precision} recall={metrics.recall} "
        f"positive_rate={metrics.positive_rate}"
    )


def show_ai_predict(symbol: str | None, interval: str | None, limit: int) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    prediction = AiService(settings).predict(active_symbol, interval, limit)
    if prediction is None:
        print("AI prediction: unavailable")
        return
    print(
        "AI prediction: "
        f"recommendation={prediction.recommendation} probability_up={prediction.probability_up} "
        f"confidence={prediction.confidence}"
    )


def show_ai_auto_retrain(
    symbols_arg: str | None,
    interval: str | None,
    limit: int,
    horizon: int,
    threshold: float,
    min_rows: int,
) -> None:
    symbols = parse_symbols(symbols_arg) if symbols_arg else None
    results = AutoRetrainService(get_settings()).run(symbols, interval, limit, horizon, threshold, min_rows)
    for result in results:
        status = "trained" if result["trained"] else "skipped"
        print(f"- {result['symbol']} {result['interval']}: {status}, rows={result['rows']}, reason={result['reason']}")


def show_strategy_compare(symbol: str | None, interval: str | None, limit: int) -> None:
    settings = get_settings()
    active_symbol = (symbol or settings.trading_symbols[0]).upper()
    rows = StrategyComparisonService(settings).compare(active_symbol, interval, None, limit)
    for row in rows:
        print(
            f"- {row['strategy']}: profit={row['profit']} ({row['profit_percent']}%) "
            f"win_rate={row['win_rate']}% drawdown={row['max_drawdown']} trades={row['total_trades']}"
        )


def show_multi_pair(symbols_arg: str | None, interval: str | None, limit: int) -> None:
    symbols = parse_symbols(symbols_arg) if symbols_arg else None
    rows = MultiPairService(get_settings()).analyze(symbols, interval, limit)
    for row in rows:
        print(
            f"- {row['symbol']} {row['interval']}: signal={row['signal']} confidence={row['confidence']} "
            f"candles={row['candles']} change={row['change_percent']}%"
        )


def show_analytics(limit: int) -> None:
    summary = AnalyticsService(get_settings()).paper_summary(limit)
    print(
        "Analytics: "
        f"closed={summary['closed_trades']} open={summary['open_trades']} "
        f"pnl={summary['realized_pnl']} win_rate={summary['win_rate']}% "
        f"profit_factor={summary['profit_factor']} drawdown={summary['max_realized_drawdown']}"
    )
    for symbol, row in summary["by_symbol"].items():
        print(f"- {symbol}: trades={row['trades']} wins={row['wins']} losses={row['losses']} pnl={row['realized_pnl']}")


def show_notifications(limit: int) -> None:
    service = NotificationService(get_settings())
    status = service.status()
    print(
        "Notifications: "
        f"enabled={status['enabled']} telegram={status['telegram_configured']} "
        f"push_webhook={status['push_webhook_configured']}"
    )
    events = service.recent_events(limit)
    if not events:
        print("Recent events: none")
        return
    print("Recent events:")
    for event in events:
        print(f"- #{event['id']} {event['severity']} {event['event_type']}: {event['title']}")


def send_notification_test() -> None:
    result = NotificationService(get_settings()).send_test().to_dict()
    print(f"Notification event #{result['event_id']}: {result['notification']['title']}")
    for channel in result["channels"]:
        print(f"- {channel['channel']}: delivered={channel['delivered']} reason={channel['reason']}")


def show_paper_readiness() -> None:
    readiness = ReadinessService(get_settings()).paper_trading()
    print(f"Paper trading ready: {readiness.ready}")
    print(f"Recommended duration: {readiness.recommended_duration}")
    for check in readiness.checks:
        status = "PASS" if check.passed else "FAIL"
        print(f"- {status} {check.name}: {check.detail}")


def show_deploy_readiness() -> None:
    readiness = DeploymentReadinessService(get_settings()).check()
    print(f"Deployable: {readiness.deployable}")
    print(f"Real trading ready: {readiness.real_trading_ready}")
    for check in readiness.checks:
        status = "PASS" if check.passed else "FAIL"
        print(f"- {status} {check.name}: {check.detail}")


def show_security_status(show_issues: bool) -> None:
    settings = get_settings()
    issues = validate_real_trading_security(settings)
    print(f"Rate limit per minute: {settings.rate_limit_per_minute}")
    print(f"SECRET_KEY configured: {bool(settings.secret_key)}")
    print(f"Encrypted Binance API key configured: {bool(settings.binance_encrypted_api_key)}")
    print(f"Encrypted Binance API secret configured: {bool(settings.binance_encrypted_api_secret)}")
    print("Withdrawals supported: False")
    print(f"Real trading security ok: {not issues}")
    if show_issues and issues:
        for issue in issues:
            print(f"- {issue}")


def show_generated_secret_key() -> None:
    print(generate_secret_key())


def show_encrypted_secret(value: str) -> None:
    settings = get_settings()
    try:
        print(encrypt_secret(value, settings.secret_key))
    except ValueError as exc:
        print(f"Encryption failed: {exc}")


def print_execution_result(result: dict[str, object]) -> None:
    print(f"Execution: {result['status']} mode={result['mode']} trade_id={result['trade_id']}")
    print(f"Reason: {result['reason']}")
    print(
        "Order: "
        f"{result['side']} {result['symbol']} "
        f"quantity={result['quantity']} price={result['price']} notional={result['notional']}"
    )
    print(
        "Risk exits: "
        f"stop_loss={result['stop_loss_price']} take_profit={result['take_profit_price']} "
        f"realized_pnl={result['realized_pnl']}"
    )


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "init-db":
        path = initialize_database(settings)
        logger.info("Database initialized at %s", path)
        return

    if args.command == "fetch-ohlcv":
        asyncio.run(fetch_ohlcv(args.symbol, args.interval, args.limit))
        return

    if args.command == "backfill-history":
        asyncio.run(backfill_history(args.symbols, args.interval, args.days, args.limit_per_request))
        return

    if args.command == "stream-prices":
        asyncio.run(stream_prices(args.symbols, args.max_events, args.store))
        return

    if args.command == "market-summary":
        show_market_summary()
        return

    if args.command == "strategy-signal":
        show_strategy_signal(args.symbol, args.interval, args.limit)
        return

    if args.command == "risk-check":
        show_risk_check(args.symbol, args.side, args.entry_price, args.wallet_balance, args.signal_confidence)
        return

    if args.command == "emergency-stop":
        handle_emergency_stop(args.on, args.off)
        return

    if args.command == "paper-buy":
        show_paper_buy(args.symbol, args.entry_price, args.signal_confidence, args.reason)
        return

    if args.command == "paper-close":
        show_paper_close(args.trade_id, args.exit_price, args.reason)
        return

    if args.command == "paper-evaluate":
        show_paper_evaluate(args.symbol, args.current_price)
        return

    if args.command == "paper-status":
        show_paper_status()
        return

    if args.command == "real-order":
        asyncio.run(show_real_order(args.symbol, args.side, args.quantity))
        return

    if args.command == "real-balances":
        asyncio.run(show_real_balances())
        return

    if args.command == "backtest":
        show_backtest(args.symbol, args.interval, args.starting_balance, args.limit, args.show_trades)
        return

    if args.command == "ai-dataset":
        show_ai_dataset(args.symbol, args.interval, args.limit, args.horizon, args.threshold)
        return

    if args.command == "ai-train":
        show_ai_train(args.symbol, args.interval, args.limit, args.horizon, args.threshold)
        return

    if args.command == "ai-predict":
        show_ai_predict(args.symbol, args.interval, args.limit)
        return

    if args.command == "ai-auto-retrain":
        show_ai_auto_retrain(args.symbols, args.interval, args.limit, args.horizon, args.threshold, args.min_rows)
        return

    if args.command == "strategy-compare":
        show_strategy_compare(args.symbol, args.interval, args.limit)
        return

    if args.command == "multi-pair":
        show_multi_pair(args.symbols, args.interval, args.limit)
        return

    if args.command == "analytics":
        show_analytics(args.limit)
        return

    if args.command == "notifications":
        show_notifications(args.limit)
        return

    if args.command == "notification-test":
        send_notification_test()
        return

    if args.command == "paper-readiness":
        show_paper_readiness()
        return

    if args.command == "deploy-readiness":
        show_deploy_readiness()
        return

    if args.command == "security-status":
        show_security_status(args.show_issues)
        return

    if args.command == "security-generate-secret-key":
        show_generated_secret_key()
        return

    if args.command == "security-encrypt-secret":
        show_encrypted_secret(args.value)
        return

    parser.error(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
