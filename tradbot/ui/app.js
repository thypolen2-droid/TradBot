const state = {
  status: null,
  risk: null,
  paper: null,
  signal: null,
  ai: null,
  latestPrices: [],
  candles: [],
};

const $ = (id) => document.getElementById(id);

const formatMoney = (value) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 2 }).format(Number(value || 0));

const formatNumber = (value, digits = 4) =>
  Number(value || 0).toLocaleString("en-US", { maximumFractionDigits: digits });

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${response.status} ${text}`);
  }
  return response.json();
}

function activeSymbol() {
  return $("symbolSelect").value || "BTCUSDT";
}

function activeInterval() {
  return $("intervalSelect").value || "1h";
}

async function refreshAll() {
  try {
    $("apiState").textContent = "Refreshing";
    state.status = await api("/status");
    syncSymbolOptions();
    const symbol = activeSymbol();
    const interval = activeInterval();
    const [risk, paper, signal, latestPrices, candles, ai] = await Promise.all([
      api("/risk/status"),
      api("/trading/paper/status"),
      api(`/strategy/signal/${symbol}?interval=${interval}&limit=250`),
      api("/market/latest-prices"),
      api(`/market/candles/${symbol}?interval=${interval}&limit=240`),
      api(`/ai/predict/${symbol}?interval=${interval}&limit=250`),
    ]);
    Object.assign(state, { risk, paper, signal, latestPrices, candles, ai });
    render();
    $("apiState").textContent = "Online";
  } catch (error) {
    $("apiState").textContent = "Error";
    console.error(error);
  }
}

function syncSymbolOptions() {
  const select = $("symbolSelect");
  if (select.options.length) return;
  const symbols = state.status?.symbols?.length ? state.status.symbols : ["BTCUSDT", "ETHUSDT"];
  for (const symbol of symbols) {
    const option = document.createElement("option");
    option.value = symbol;
    option.textContent = symbol;
    select.append(option);
  }
  $("intervalSelect").value = state.status?.default_interval || "1h";
}

function render() {
  renderDashboard();
  renderBot();
  renderTrade();
  renderHistory();
  renderChart();
}

function renderDashboard() {
  const balances = state.paper?.balances || [];
  const quote = balances.find((balance) => balance.asset === "USDT");
  const trades = state.paper?.recent_trades || [];
  const profit = trades.reduce((sum, trade) => sum + Number(trade.realized_pnl || 0), 0);
  const signal = state.signal || {};
  const aiPrediction = signal.ai_prediction || state.ai?.prediction;
  const latest = state.latestPrices.find((price) => price.symbol === activeSymbol());

  $("walletBalance").textContent = formatMoney(quote?.free || 0);
  $("profitValue").textContent = formatMoney(profit);
  $("profitValue").className = profit > 0 ? "positive" : profit < 0 ? "negative" : "";
  $("signalAction").textContent = `${signal.action || "HOLD"} ${formatNumber((signal.confidence || 0) * 100, 1)}%`;
  $("signalAction").className = signal.action === "BUY" ? "positive" : signal.action === "SELL" ? "negative" : "neutral";
  $("aiSignal").textContent = aiPrediction
    ? `${aiPrediction.recommendation} ${formatNumber((aiPrediction.probability_up || 0) * 100, 1)}%`
    : "Unavailable";
  $("latestPrice").textContent = latest ? `${latest.symbol} ${formatMoney(latest.price)}` : "No live price";
}

function renderBot() {
  const risk = state.risk || {};
  $("emergencyState").textContent = risk.emergency_stop ? "Stopped" : "Running";
  $("emergencyState").className = `pill ${risk.emergency_stop ? "negative" : "positive"}`;

  const config = risk.config || {};
  $("riskSettings").innerHTML = Object.entries(config)
    .map(([key, value]) => `<dt>${labelize(key)}</dt><dd>${value}</dd>`)
    .join("");
}

function renderTrade() {
  const openTrades = state.paper?.open_trades || [];
  $("openTradeCount").textContent = String(openTrades.length);
  $("openTrades").innerHTML = openTrades.length
    ? openTrades.map(renderOpenTrade).join("")
    : `<p class="muted">No open paper trades.</p>`;

  document.querySelectorAll("[data-close-trade]").forEach((button) => {
    button.addEventListener("click", async () => {
      const tradeId = Number(button.dataset.closeTrade);
      const price = Number(prompt("Exit price"));
      if (!price) return;
      const result = await api("/trading/paper/close", {
        method: "POST",
        body: JSON.stringify({ trade_id: tradeId, exit_price: price, reason: "manual UI close" }),
      });
      $("tradeOutput").textContent = JSON.stringify(result, null, 2);
      await refreshAll();
    });
  });
}

function renderOpenTrade(trade) {
  return `
    <article class="trade-item">
      <header><strong>#${trade.id} ${trade.symbol}</strong><button data-close-trade="${trade.id}">Close</button></header>
      <dl>
        <div><dt>Entry</dt><dd>${formatMoney(trade.price)}</dd></div>
        <div><dt>Quantity</dt><dd>${formatNumber(trade.quantity, 8)}</dd></div>
        <div><dt>Stop</dt><dd>${formatMoney(trade.stop_loss_price)}</dd></div>
        <div><dt>Take</dt><dd>${formatMoney(trade.take_profit_price)}</dd></div>
        <div><dt>Status</dt><dd>${trade.status}</dd></div>
        <div><dt>Opened</dt><dd>${trade.opened_at}</dd></div>
      </dl>
    </article>
  `;
}

function renderHistory() {
  const trades = state.paper?.recent_trades || [];
  const closed = trades.filter((trade) => trade.status === "CLOSED");
  const wins = closed.filter((trade) => Number(trade.realized_pnl) > 0).length;
  const pnl = closed.reduce((sum, trade) => sum + Number(trade.realized_pnl || 0), 0);
  $("historyCount").textContent = String(trades.length);
  $("historyTable").innerHTML = trades
    .map(
      (trade) => `
      <tr>
        <td>${trade.id}</td>
        <td>${trade.symbol}</td>
        <td>${trade.status}</td>
        <td>${formatMoney(trade.price)}</td>
        <td>${trade.exit_price ? formatMoney(trade.exit_price) : "-"}</td>
        <td class="${Number(trade.realized_pnl) > 0 ? "positive" : Number(trade.realized_pnl) < 0 ? "negative" : ""}">
          ${formatMoney(trade.realized_pnl)}
        </td>
      </tr>
    `,
    )
    .join("");
  $("analyticsList").innerHTML = `
    <dt>Closed trades</dt><dd>${closed.length}</dd>
    <dt>Win rate</dt><dd>${closed.length ? formatNumber((wins / closed.length) * 100, 1) : 0}%</dd>
    <dt>Realized PnL</dt><dd class="${pnl > 0 ? "positive" : pnl < 0 ? "negative" : ""}">${formatMoney(pnl)}</dd>
    <dt>Open trades</dt><dd>${state.paper?.open_trades?.length || 0}</dd>
  `;
}

function renderChart() {
  const canvas = $("priceChart");
  const ctx = canvas.getContext("2d");
  const rect = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.floor(rect.width * scale));
  canvas.height = Math.max(1, Math.floor(rect.height * scale));
  ctx.scale(scale, scale);
  ctx.clearRect(0, 0, rect.width, rect.height);
  ctx.fillStyle = "#090c11";
  ctx.fillRect(0, 0, rect.width, rect.height);

  if (!state.candles.length) {
    $("chartMeta").textContent = "No candles loaded";
    ctx.fillStyle = "#8d99a8";
    ctx.fillText("Backfill candles to render chart", 18, 32);
    return;
  }

  const closes = state.candles.map((candle) => Number(candle.close));
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const range = max - min || 1;
  $("chartMeta").textContent = `${state.candles.length} candles, ${formatMoney(min)} - ${formatMoney(max)}`;

  ctx.strokeStyle = "#27303c";
  ctx.lineWidth = 1;
  for (let i = 1; i < 4; i += 1) {
    const y = (rect.height / 4) * i;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(rect.width, y);
    ctx.stroke();
  }

  ctx.strokeStyle = closes[closes.length - 1] >= closes[0] ? "#18c37e" : "#ff5b62";
  ctx.lineWidth = 2;
  ctx.beginPath();
  closes.forEach((close, index) => {
    const x = (index / Math.max(closes.length - 1, 1)) * rect.width;
    const y = rect.height - ((close - min) / range) * (rect.height - 22) - 11;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

function labelize(value) {
  return value.replaceAll("_", " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

function setView(view) {
  document.querySelectorAll(".view").forEach((element) => element.classList.remove("active"));
  document.querySelectorAll(".nav-button").forEach((button) => button.classList.remove("active"));
  $(`${view}View`).classList.add("active");
  document.querySelector(`[data-view="${view}"]`).classList.add("active");
  $("viewTitle").textContent = labelize(view);
}

function wireEvents() {
  document.querySelectorAll(".nav-button").forEach((button) => {
    button.addEventListener("click", () => setView(button.dataset.view));
  });
  $("refreshButton").addEventListener("click", refreshAll);
  $("symbolSelect").addEventListener("change", refreshAll);
  $("intervalSelect").addEventListener("change", refreshAll);
  $("stopOnButton").addEventListener("click", async () => {
    await api("/risk/emergency-stop/true", { method: "POST" });
    await refreshAll();
  });
  $("stopOffButton").addEventListener("click", async () => {
    await api("/risk/emergency-stop/false", { method: "POST" });
    await refreshAll();
  });
  $("riskCheckButton").addEventListener("click", runRiskCheck);
  $("paperBuyButton").addEventListener("click", runPaperBuy);
  $("aiDatasetButton").addEventListener("click", runAiDataset);
  $("aiTrainButton").addEventListener("click", runAiTrain);
  $("aiPredictButton").addEventListener("click", runAiPredict);
  $("analyticsRefreshButton").addEventListener("click", runAnalytics);
  $("strategyCompareButton").addEventListener("click", runStrategyCompare);
  $("multiPairButton").addEventListener("click", runMultiPair);
}

async function runRiskCheck() {
  const body = {
    symbol: activeSymbol(),
    side: "BUY",
    entry_price: Number($("entryPriceInput").value),
    wallet_balance: Number((state.paper?.balances || []).find((balance) => balance.asset === "USDT")?.free || 0),
    signal_confidence: Number($("confidenceInput").value || 0),
  };
  const result = await api("/risk/check", { method: "POST", body: JSON.stringify(body) });
  $("tradeOutput").textContent = JSON.stringify(result, null, 2);
}

async function runPaperBuy() {
  const body = {
    symbol: activeSymbol(),
    entry_price: Number($("entryPriceInput").value),
    signal_confidence: Number($("confidenceInput").value || 0),
    reason: "manual UI paper buy",
  };
  const result = await api("/trading/paper/buy", { method: "POST", body: JSON.stringify(body) });
  $("tradeOutput").textContent = JSON.stringify(result, null, 2);
  await refreshAll();
}

function aiPayload() {
  return {
    symbol: activeSymbol(),
    interval: activeInterval(),
    limit: Number($("aiLimitInput").value || 20000),
    horizon: Number($("aiHorizonInput").value || 3),
    target_return_threshold: Number($("aiThresholdInput").value || 0.005),
  };
}

async function runAiDataset() {
  const result = await api("/ai/dataset", { method: "POST", body: JSON.stringify(aiPayload()) });
  $("aiOutput").textContent = JSON.stringify(result, null, 2);
}

async function runAiTrain() {
  try {
    const result = await api("/ai/train", { method: "POST", body: JSON.stringify(aiPayload()) });
    $("aiOutput").textContent = JSON.stringify(result, null, 2);
  } catch (error) {
    $("aiOutput").textContent = String(error);
  }
}

async function runAiPredict() {
  const result = await api(`/ai/predict/${activeSymbol()}?interval=${activeInterval()}&limit=250`);
  $("aiOutput").textContent = JSON.stringify(result, null, 2);
}

async function runAnalytics() {
  const result = await api("/analytics/paper?limit=500");
  $("insightsOutput").textContent = JSON.stringify(result, null, 2);
}

async function runStrategyCompare() {
  const result = await api("/strategy/compare", {
    method: "POST",
    body: JSON.stringify({ symbol: activeSymbol(), interval: activeInterval(), limit: 10000 }),
  });
  $("insightsOutput").textContent = JSON.stringify(result, null, 2);
}

async function runMultiPair() {
  const result = await api("/market/multi-pair", {
    method: "POST",
    body: JSON.stringify({ interval: activeInterval(), limit: 250 }),
  });
  $("insightsOutput").textContent = JSON.stringify(result, null, 2);
}

wireEvents();
refreshAll();
window.addEventListener("resize", renderChart);

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/ui/service-worker.js").catch((error) => console.warn("Service worker registration failed", error));
  });
}
