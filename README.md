# TradBot

Private, paper-first crypto trading bot for BTC/USDT and ETH/USDT.

TradBot is a FastAPI application with a static web dashboard, SQLite storage, Binance market-data integration, rule-based strategy signals, risk controls, paper trading, backtesting, offline AI prediction, notifications, security controls, and deployment tooling.

The default mode is paper trading. Real trading is deliberately blocked unless multiple explicit safety settings and encrypted credentials are configured.

## Current Status

Implemented phases:

- Phase 1: backend foundation, config, SQLite, Binance REST/WebSocket clients
- Phase 2: market data service, historical backfill, normalized candles, live price storage
- Phase 3: strategy engine with EMA 50, EMA 200, RSI, volume checks, BUY/SELL/HOLD signals
- Phase 4: risk engine with position sizing, stop loss, take profit, daily loss limit, emergency stop
- Phase 5: trading engine with paper wallet, paper trade lifecycle, guarded real Binance client
- Phase 6: offline AI feature engineering, baseline model, validation, prediction integration
- Phase 7: backtesting engine with PnL, win rate, drawdown, and trade history
- Phase 8: FastAPI-served dashboard and installable mobile PWA
- Phase 9: Telegram/webhook notifications and local notification log
- Phase 10: security controls, encrypted secrets, rate limiting, input validation
- Phase 11: unit/integration tests and paper-trading readiness checks
- Phase 12: deployment files, Docker support, PWA mobile app, deployment readiness checks
- Optional P2: multi-strategy comparison, AI auto-retrain, advanced analytics, multi-pair analysis

Still intentionally not complete:

- Real trading with small funds is not enabled. It must wait until the paper-trading run has enough evidence.
- The native mobile app is represented by the installable PWA dashboard. A separate iOS/Android app can be a later enhancement.
- Binance connectivity may fail from some networks. The code handles failures cleanly, but historical candles must be available before backtesting and AI training become meaningful.

## Architecture

```text
Browser/PWA dashboard
  -> FastAPI API
    -> SQLite storage
    -> Market data service
    -> Strategy engine
    -> Risk engine
    -> Paper/real trading services
    -> Backtesting service
    -> AI service
    -> Notifications
```

Important modules:

- `tradbot/api/app.py`: FastAPI app, routes, static dashboard serving, middleware
- `tradbot/market_data/`: Binance REST/WebSocket market data and backfill service
- `tradbot/storage/`: SQLite schema, candles, prices, trades, wallet, state, notifications
- `tradbot/strategy/`: indicators and rule-based signal generator
- `tradbot/risk/`: risk sizing, stop loss, take profit, daily loss, emergency stop
- `tradbot/trading/`: paper trading and guarded Binance real-order client
- `tradbot/backtesting/`: isolated backtest simulator
- `tradbot/ai/`: features, dataset builder, baseline logistic model, prediction service
- `tradbot/notifications/`: Telegram/webhook/local notification logging
- `tradbot/security/`: encryption, credential validation, rate limiting
- `tradbot/testing/`: paper trading readiness
- `tradbot/deployment/`: deployment readiness
- `tradbot/ui/`: dashboard, mobile PWA manifest, service worker

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m tradbot.cli init-db
```

Run the API locally:

```powershell
uvicorn tradbot.api.app:create_app --factory --reload
```

Open:

```text
http://127.0.0.1:8000/
```

The dashboard is installable as a mobile PWA from supported mobile browsers.

## Environment

Core settings live in `.env`.

Important defaults:

```env
TRADING_MODE=paper
ENABLE_REAL_TRADING=false
RISK_PER_TRADE_PERCENT=1.0
MAX_TRADE_SIZE_PERCENT=25.0
STOP_LOSS_PERCENT=1.0
TAKE_PROFIT_PERCENT=2.0
DAILY_LOSS_LIMIT_PERCENT=3.0
MAX_OPEN_TRADES=1
PAPER_INITIAL_BALANCE=10000
RATE_LIMIT_PER_MINUTE=120
```

Notification settings:

```env
NOTIFICATIONS_ENABLED=true
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
PUSH_WEBHOOK_URL=
```

Real trading credential settings:

```env
SECRET_KEY=
BINANCE_API_KEY=
BINANCE_API_SECRET=
BINANCE_ENCRYPTED_API_KEY=
BINANCE_ENCRYPTED_API_SECRET=
BINANCE_TESTNET=false
```

For real trading, prefer encrypted credentials. Plain Binance credentials are allowed only for development helpers, and real trading rejects them unless encrypted equivalents are present.

## Testing

Run everything:

```powershell
.\scripts\test.ps1 -Suite all
```

Run unit tests:

```powershell
.\scripts\test.ps1 -Suite unit
```

Run integration tests:

```powershell
.\scripts\test.ps1 -Suite integration
```

Current expected result after Phase 12:

```text
54 passed
```

The integration tests use isolated temporary SQLite databases. They do not mutate the local `data/tradbot.db`.

## Deployment

### Local Production Run

```powershell
.\scripts\run-prod.ps1 -HostAddress 127.0.0.1 -Port 8000
```

Smoke check:

```powershell
.\scripts\deploy-smoke.ps1 -BaseUrl http://127.0.0.1:8000
```

### Docker

Build:

```powershell
.\scripts\docker-build.ps1
```

Run with Docker Compose:

```powershell
.\scripts\docker-up.ps1
```

Manual Docker Compose command:

```powershell
docker compose up -d --build
```

The compose file mounts local `./data` into the container as `/app/data`, so SQLite state survives container restarts.

### Deployment Readiness

CLI:

```powershell
python -m tradbot.cli deploy-readiness
```

API:

```text
GET /deployment/readiness
```

This checks:

- SQLite database initialization
- Data directory availability
- Paper trading readiness
- Security posture
- Notification status
- Market-data presence
- Real trading default-off posture

Deployable means the backend can be safely deployed for dashboard, paper trading, backtesting, AI preparation, and monitoring. It does not mean real trading should be enabled.

## Dashboard And Mobile PWA

Dashboard:

```text
GET /
```

Static UI assets:

```text
/ui/app.js
/ui/styles.css
/ui/manifest.webmanifest
/ui/service-worker.js
/ui/icon.svg
```

Dashboard screens:

- Dashboard: wallet balance, realized profit, strategy signal, AI signal, chart
- Bot: emergency stop, risk settings, AI dataset/train/predict controls
- Trade: manual paper BUY, risk check, open trade close
- History: recent trades and paper analytics

Mobile app status:

- Implemented as an installable PWA.
- Native mobile app is not currently built.

## Market Data

Fetch recent candles:

```powershell
python -m tradbot.cli fetch-ohlcv --symbol BTCUSDT --interval 1m --limit 500
```

Backfill historical candles:

```powershell
python -m tradbot.cli backfill-history --symbols BTCUSDT,ETHUSDT --interval 1h --days 365
```

Store live price ticks:

```powershell
python -m tradbot.cli stream-prices --symbols BTCUSDT,ETHUSDT --max-events 20 --store
```

Show local summary:

```powershell
python -m tradbot.cli market-summary
```

Backtesting and AI need stored historical candles. Without candles, commands return safe empty results.

## Strategy

Generate a rule-based signal:

```powershell
python -m tradbot.cli strategy-signal --symbol BTCUSDT --interval 1h --limit 250
```

Rules currently use:

- EMA 50
- EMA 200
- RSI 14
- Volume ratio

The AI prediction is advisory and appears inside strategy output only when a trained model exists.

## Risk

Check proposed trade sizing:

```powershell
python -m tradbot.cli risk-check --symbol BTCUSDT --entry-price 65000 --wallet-balance 1000
```

Emergency stop:

```powershell
python -m tradbot.cli emergency-stop --on
python -m tradbot.cli emergency-stop --off
```

Risk rules:

- Max risk per trade defaults to 1 percent
- Max trade size defaults to 25 percent wallet
- Stop loss defaults to 1 percent
- Take profit defaults to 2 percent
- Daily loss limit defaults to 3 percent
- Max open trades defaults to 1

## Paper Trading

Open, inspect, and close paper trades:

```powershell
python -m tradbot.cli paper-buy --symbol BTCUSDT --entry-price 65000
python -m tradbot.cli paper-status
python -m tradbot.cli paper-close --trade-id 1 --exit-price 66000
```

Evaluate stop-loss/take-profit exits:

```powershell
python -m tradbot.cli paper-evaluate --symbol BTCUSDT --current-price 66300
```

Paper trading readiness:

```powershell
python -m tradbot.cli paper-readiness
```

The Phase 11 task "Paper trading (2-4 weeks)" remains incomplete until the app has actually run in paper mode for that period.

## Backtesting

Run a backtest from stored candles:

```powershell
python -m tradbot.cli backtest --symbol BTCUSDT --interval 1h --limit 8760 --show-trades
```

Backtest output includes:

- Starting and ending balance
- Profit and profit percent
- Total trades
- Win rate
- Max drawdown
- Trade history

Backtests are isolated. They do not mutate the paper wallet or live trade tables.

## AI

Build features:

```powershell
python -m tradbot.cli ai-dataset --symbol BTCUSDT --interval 1h --limit 20000
```

Train baseline model:

```powershell
python -m tradbot.cli ai-train --symbol BTCUSDT --interval 1h --limit 20000
```

Predict:

```powershell
python -m tradbot.cli ai-predict --symbol BTCUSDT --interval 1h
```

Auto-retrain configured symbols:

```powershell
python -m tradbot.cli ai-auto-retrain --symbols BTCUSDT,ETHUSDT --interval 1h --limit 20000 --min-rows 50
```

Feature set:

- Return 1
- Return 3
- EMA 50 distance
- EMA 200 distance
- RSI 14
- Volume ratio
- ATR 14 percent

Model:

- Current model is a pure-Python baseline logistic classifier.
- LightGBM or CatBoost can replace the model later while keeping the dataset and service interfaces.

Auto-retrain behavior:

- Runs per symbol.
- Skips symbols with too few feature rows.
- Writes trained models to `data/models/`.
- Does not automatically affect real trading.

## P2 Enhancements

The optional enhancement set is implemented as backend services, CLI commands, API routes, and dashboard insights.

### Multi-Strategy Comparison

Compare the built-in strategy presets:

```powershell
python -m tradbot.cli strategy-compare --symbol BTCUSDT --interval 1h --limit 8760
```

Presets:

- `conservative`: stricter RSI and volume requirements
- `balanced`: default rule strategy
- `aggressive`: wider RSI range and lower volume threshold

API:

```text
POST /strategy/compare
```

The comparison runs isolated backtests for each preset and returns profit, profit percent, win rate, max drawdown, trade count, symbol, interval, and candle count.

### AI Model Auto-Retrain

Run batch retraining across configured or provided symbols:

```powershell
python -m tradbot.cli ai-auto-retrain --symbols BTCUSDT,ETHUSDT --interval 1h --limit 20000 --min-rows 50
```

API:

```text
POST /ai/auto-retrain
```

This is safe to schedule later. It skips symbols without enough data and reports why.

### Advanced Analytics

Show paper trading analytics:

```powershell
python -m tradbot.cli analytics --limit 500
```

API:

```text
GET /analytics/paper
```

Analytics include:

- Balances
- Total/closed/open trades
- Win/loss counts
- Win rate
- Realized PnL
- Gross profit and gross loss
- Profit factor
- Max realized drawdown
- Per-symbol breakdown

The dashboard History screen includes an Insights panel that can load analytics, strategy comparison, and multi-pair analysis.

### Multi-Pair Trading Analysis

Analyze configured or provided pairs:

```powershell
python -m tradbot.cli multi-pair --symbols BTCUSDT,ETHUSDT --interval 1h --limit 250
```

API:

```text
POST /market/multi-pair
```

This returns one row per symbol with candle count, latest close, percent change, strategy signal, and signal confidence. Actual multi-pair real trading is still constrained by risk settings, especially `MAX_OPEN_TRADES`.

## Notifications

Check status:

```powershell
python -m tradbot.cli notifications
```

Send test notification:

```powershell
python -m tradbot.cli notification-test
```

Notification events are logged locally even when external channels are not configured.

Alerts currently include:

- Trade executed
- Daily loss limit hit
- Emergency stop changed

## Security

Security status:

```powershell
python -m tradbot.cli security-status --show-issues
```

Generate secret key:

```powershell
python -m tradbot.cli security-generate-secret-key
```

Encrypt secret:

```powershell
python -m tradbot.cli security-encrypt-secret --value "your-binance-key"
```

Security controls:

- API key encryption support
- Encrypted Binance credentials required for real trading
- Real trading disabled by default
- Withdrawal support is not implemented
- Rate limiting is enabled
- API input validation uses Pydantic constraints

## Real Trading Gate

Real trading remains manual and gated.

Do not enable real trading until:

- Phase 11 paper trading has run for 2-4 weeks
- Backtest results are understood
- Paper trading drawdown is acceptable
- Notifications are configured
- `SECRET_KEY` is configured
- Encrypted Binance credentials are configured
- Binance API key has withdrawal permission disabled
- Prefer Binance IP allowlisting
- Start with small funds only

Required settings for real trading:

```env
TRADING_MODE=real
ENABLE_REAL_TRADING=true
SECRET_KEY=...
BINANCE_ENCRYPTED_API_KEY=...
BINANCE_ENCRYPTED_API_SECRET=...
```

Then check:

```powershell
python -m tradbot.cli security-status --show-issues
python -m tradbot.cli deploy-readiness
```

The app does not support withdrawals. The Binance client only implements account lookup and market spot orders.

## API Highlights

Health/status:

```text
GET /health
GET /status
GET /deployment/readiness
GET /testing/paper-readiness
```

Market:

```text
GET /market/candles/summary
GET /market/candles/{symbol}
GET /market/latest-prices
```

Strategy/risk/trading:

```text
GET  /strategy/signal/{symbol}
GET  /risk/status
POST /risk/check
POST /risk/emergency-stop/{enabled}
GET  /trading/paper/status
POST /trading/paper/buy
POST /trading/paper/close
POST /trading/paper/evaluate-exits
GET  /trading/real/balances
POST /trading/real/order
```

Backtest/AI:

```text
POST /backtest/run
POST /ai/dataset
POST /ai/train
GET  /ai/predict/{symbol}
POST /ai/auto-retrain
```

Enhancements:

```text
GET  /analytics/paper
POST /strategy/compare
POST /market/multi-pair
```

Notifications/security:

```text
GET  /notifications/status
GET  /notifications/events
POST /notifications/test
GET  /security/status
POST /security/generate-secret-key
POST /security/encrypt-secret
```

## Known Operational Notes

- SQLite is appropriate for this private single-user version. PostgreSQL can be added later.
- The dashboard chart requires local candle data.
- AI training requires enough feature rows. Empty market data will skip training.
- Binance network access may fail depending on region/network.
- The rate limiter is in-memory. For multi-instance deployment, replace it with Redis or another shared store.
- The PWA gives mobile installability, not native push notifications.
- Real trading should remain off until the paper trading period is complete.
