import asyncio
from pathlib import Path

from tradbot.config import Settings
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.trades import count_open_trades, get_trade
from tradbot.storage.wallet import get_balance
from tradbot.trading.models import ExecutionStatus
from tradbot.trading.service import TradingService


def make_settings(tmp_path: Path) -> Settings:
    return Settings(database_url=f"sqlite:///{tmp_path / 'tradbot.db'}", paper_initial_balance=1000.0)


def test_paper_buy_opens_trade_and_updates_balances(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    result = TradingService(settings).paper.buy("BTCUSDT", entry_price=100.0)

    assert result.status == ExecutionStatus.FILLED
    assert result.quantity == 2.5
    assert result.notional == 250.0
    assert result.trade_id is not None

    with get_connection(settings) as connection:
        assert get_balance(connection, "USDT")["free"] == 750.0
        assert get_balance(connection, "BTC")["free"] == 2.5
        assert count_open_trades(connection) == 1


def test_paper_buy_rejects_when_open_trade_limit_reached(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    service = TradingService(settings).paper

    first = service.buy("BTCUSDT", entry_price=100.0)
    second = service.buy("ETHUSDT", entry_price=100.0)

    assert first.status == ExecutionStatus.FILLED
    assert second.status == ExecutionStatus.REJECTED
    assert second.reason == "Maximum open trades limit reached"


def test_paper_close_records_pnl_and_restores_quote(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    service = TradingService(settings).paper
    opened = service.buy("BTCUSDT", entry_price=100.0)

    closed = service.close(opened.trade_id or 0, exit_price=110.0)

    assert closed.status == ExecutionStatus.CLOSED
    assert closed.realized_pnl == 25.0
    with get_connection(settings) as connection:
        assert get_balance(connection, "USDT")["free"] == 1025.0
        assert get_balance(connection, "BTC")["free"] == 0.0
        trade = get_trade(connection, opened.trade_id or 0)
    assert trade is not None
    assert trade["status"] == "CLOSED"
    assert trade["realized_pnl"] == 25.0


def test_paper_evaluate_closes_take_profit(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    service = TradingService(settings).paper
    opened = service.buy("BTCUSDT", entry_price=100.0)

    results = service.evaluate_exits("BTCUSDT", current_price=102.0)

    assert results[0].status == ExecutionStatus.CLOSED
    assert results[0].trade_id == opened.trade_id
    assert results[0].reason == "take profit hit"


def test_real_order_is_rejected_by_default(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)

    result = asyncio.run(TradingService(settings).place_real_market_order("BTCUSDT", "BUY", 0.01))

    assert result.status == ExecutionStatus.REJECTED
    assert result.reason == "Real trading is disabled"


def test_database_migration_adds_phase_5_tables(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    initialize_database(settings)

    with get_connection(settings) as connection:
        tables = {
            str(row["name"])
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

    assert "paper_balances" in tables
