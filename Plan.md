# AI Crypto Trading App – System Plan

## 1. Overview

This project is a personal AI-powered crypto trading application designed to:

- Automatically trade BTC/USDT and ETH/USDT
- Provide real-time market tracking
- Use AI + rule-based strategies
- Prioritize capital protection and controlled growth
- Support both paper trading and real trading

This system is built for a **single user (private use)** with a focus on:
- Profit tracking
- Bot automation
- Transparency of AI decisions
- Strong risk management

---

## 2. Core Objectives

### Primary Goals
- Automate trading decisions using AI + indicators
- Track profit and trading performance in real time
- Provide safe trading with strict risk controls
- Enable testing before real deployment

### Non-Goals
- No guaranteed profit
- No high-risk strategies (martingale, leverage, futures)
- No multi-user system (single user only)

---

## 3. System Architecture

### High-Level Architecture

Frontend (Mobile + Desktop)
↓
Backend API (Node.js / FastAPI)
↓
Trading Engine (Bot + Strategy)
↓
Exchange API (Binance / Coinbase)
↓
Database (SQLite / PostgreSQL)

---

### Core Modules

#### 1. Market Data Module
- Fetch real-time prices (WebSocket)
- Fetch historical OHLCV data (1 year)
- Store locally for AI training

#### 2. Strategy Engine
- Technical indicators:
  - EMA 50 / EMA 200
  - RSI
  - Volume analysis
- Generate buy/sell signals

#### 3. AI Engine
- Train model using historical data
- Predict short-term price movement (0.5%–1.5%)
- Output:
  - Confidence score
  - Risk level
  - Trade recommendation

#### 4. Trading Engine
- Execute orders via API
- Support:
  - Paper trading
  - Real trading
- Manage trade lifecycle

#### 5. Risk Management Engine
- Max 1–2% risk per trade
- Stop-loss required for every trade
- Daily loss limit
- Emergency stop system

> Proper risk management is critical because bots can rapidly lose funds without constraints :contentReference[oaicite:1]{index=1}

#### 6. Analytics Engine
- Track:
  - Profit/Loss
  - Win rate
  - Trade history
- Provide dashboard insights

---

## 4. Features

### Core Features

- Live BTC/ETH price tracking
- AI trading bot (auto)
- Manual trading panel
- Paper trading mode
- Real trading mode
- Portfolio dashboard
- Trade history
- Notifications (Telegram / push)
- Strategy configuration

---

## 5. UI/UX Principles

### Design Style
- Dark trading UI (Binance style)
- Clean minimal layout (Apple style)
- Data-first interface

### UX Priorities
1. Profit visibility
2. Bot status (ON/OFF)
3. AI signal transparency
4. Fast actions (start/stop)

---

## 6. Trading Strategy Approach

### Hybrid Strategy

AI + Rules:

BUY when:
- AI confidence > threshold (e.g., 70%)
- Price above EMA 200
- RSI in safe zone

SELL when:
- Take profit reached (1–2%)
- Stop loss hit (0.5–1%)
- AI confidence drops

---

## 7. Risk Management Rules

- Max risk per trade: 1–2%
- Max trade size: 10–25% wallet
- Max open trades: 1
- Daily loss limit: 3%
- No leverage
- No futures

---

## 8. Development Phases

### Phase 1 – Core System
- Backend API
- Market data integration
- Basic UI

### Phase 2 – Trading Engine
- Paper trading
- Strategy logic
- Risk system

### Phase 3 – AI Integration
- Data collection
- Model training
- Prediction system

### Phase 4 – Testing
- Backtesting (1 year data)
- Paper trading (2–4 weeks)

### Phase 5 – Deployment
- Enable real trading (small capital)
- Monitor performance

---

## 9. Security Considerations

- API keys encrypted
- No withdrawal permission
- IP whitelist
- Rate limit protection

---

## 10. Success Metrics

- Positive PnL over 30 days
- Drawdown < 20%
- Stable win rate (>50%)
- No major losses

---

## 11. Risks

- Market volatility
- Overfitting AI model
- API failures
- Strategy failure

Mitigation:
- Backtesting
- Paper trading
- Strict risk limits