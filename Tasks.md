# AI Crypto Trading App – Task List

## Priority Levels

- P0 = Critical
- P1 = Important
- P2 = Enhancement

---

# Phase 1 – Setup (P0)

## Backend Setup
- [x] Initialize Node.js / Python backend
- [x] Setup environment config (.env)
- [x] Connect database (SQLite/Postgres)

## API Integration
- [x] Integrate Binance API
- [x] Setup WebSocket for live prices
- [x] Implement OHLCV historical fetch

Dependencies:
- None

---

# Phase 2 – Market Data (P0)

- [x] Build price streaming service
- [x] Store historical data (1 year)
- [x] Normalize data format

Dependencies:
- API integration

---

# Phase 3 – Strategy Engine (P0)

- [x] Implement indicators:
  - [x] EMA 50
  - [x] EMA 200
  - [x] RSI
  - [x] Volume

- [x] Build signal generator
- [x] Add buy/sell logic

Dependencies:
- Market data

---

# Phase 4 – Risk Engine (P0)

- [x] Implement position sizing (1–2%)
- [x] Add stop-loss system
- [x] Add take-profit logic
- [x] Add daily loss limiter
- [x] Build emergency stop

Dependencies:
- Strategy engine

---

# Phase 5 – Trading Engine (P0)

## Paper Trading
- [x] Simulate trades
- [x] Track balance
- [x] Log trades

## Real Trading
- [x] Place spot orders
- [x] Handle API errors
- [x] Validate balances

Dependencies:
- Risk engine

---

# Phase 6 – AI System (P1)

- [x] Feature engineering:
  - [x] RSI
  - [x] EMA
  - [x] Volume
  - [x] ATR

- [x] Train model (baseline logistic; LightGBM / CatBoost can replace later)
- [x] Validate model
- [x] Integrate predictions into strategy

Dependencies:
- Historical data

---

# Phase 7 – Backtesting (P0)

- [x] Build backtest engine
- [x] Run on 1 year data
- [x] Output:
  - [x] Win rate
  - [x] Profit
  - [x] Drawdown

Dependencies:
- Strategy + data

---

# Phase 8 – UI Development (P0)

## Dashboard
- [x] Wallet balance
- [x] Profit display
- [x] AI signals
- [x] Chart

## Bot Screen
- [x] Toggle ON/OFF
- [x] Risk settings
- [x] AI settings

## Trade Screen
- [x] Manual buy/sell
- [x] Order input

## History Screen
- [x] Trade list
- [x] Analytics

Dependencies:
- Backend APIs

---

# Phase 9 – Notifications (P1)

- [x] Telegram integration
- [x] Push notifications
- [x] Alerts:
  - [x] Trade executed
  - [x] Loss limit hit

Dependencies:
- Trading engine

---

# Phase 10 – Security (P0)

- [x] Encrypt API keys
- [x] Disable withdrawals
- [x] Add rate limiting
- [x] Validate inputs

Dependencies:
- Backend

---

# Phase 11 – Testing (P0)

- [x] Unit tests
- [x] Integration tests
- [ ] Paper trading (2–4 weeks)
  - [x] Paper trading readiness check
  - [ ] Continuous paper trading run

Dependencies:
- All modules

---

# Phase 12 – Deployment (P1)

- [x] Deploy backend
- [x] Build mobile app
- [ ] Enable real trading (small funds)
  - [x] Add guarded readiness checks
  - [ ] Manual go-live after successful paper trading

Dependencies:
- Testing complete

---

# Optional Enhancements (P2)

- [x] Multi-strategy comparison
- [x] AI model auto-retrain
- [x] Advanced analytics dashboard
- [x] Multi-pair trading
