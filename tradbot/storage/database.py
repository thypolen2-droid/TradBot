import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from tradbot.config import Settings, get_settings


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS candles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    interval TEXT NOT NULL,
    open_time INTEGER NOT NULL,
    close_time INTEGER NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    quote_volume REAL,
    trade_count INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(exchange, symbol, interval, open_time)
);

CREATE INDEX IF NOT EXISTS idx_candles_lookup
ON candles(exchange, symbol, interval, open_time);

CREATE TABLE IF NOT EXISTS price_ticks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    price REAL NOT NULL,
    event_time INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_price_ticks_lookup
ON price_ticks(exchange, symbol, event_time);

CREATE TABLE IF NOT EXISTS latest_prices (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    price REAL NOT NULL,
    event_time INTEGER NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(exchange, symbol)
);

CREATE TABLE IF NOT EXISTS bot_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    mode TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity REAL NOT NULL,
    price REAL NOT NULL,
    exit_price REAL,
    stop_loss_price REAL,
    take_profit_price REAL,
    realized_pnl REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    reason TEXT,
    opened_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TEXT
);

CREATE TABLE IF NOT EXISTS paper_balances (
    asset TEXT PRIMARY KEY,
    free REAL NOT NULL,
    locked REAL NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notification_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT NOT NULL,
    channel_results TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


TRADE_COLUMN_MIGRATIONS: dict[str, str] = {
    "stop_loss_price": "ALTER TABLE trades ADD COLUMN stop_loss_price REAL",
    "take_profit_price": "ALTER TABLE trades ADD COLUMN take_profit_price REAL",
    "realized_pnl": "ALTER TABLE trades ADD COLUMN realized_pnl REAL NOT NULL DEFAULT 0",
    "exit_price": "ALTER TABLE trades ADD COLUMN exit_price REAL",
}


def resolve_sqlite_path(settings: Settings | None = None) -> Path:
    active_settings = settings or get_settings()
    path = active_settings.sqlite_path
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def connect(settings: Settings | None = None) -> sqlite3.Connection:
    db_path = resolve_sqlite_path(settings)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def get_connection(settings: Settings | None = None) -> Iterator[sqlite3.Connection]:
    connection = connect(settings)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(settings: Settings | None = None) -> Path:
    with get_connection(settings) as connection:
        connection.executescript(SCHEMA_SQL)
        migrate_database(connection)
    return resolve_sqlite_path(settings)


def migrate_database(connection: sqlite3.Connection) -> None:
    trade_columns = {
        str(row["name"])
        for row in connection.execute("PRAGMA table_info(trades)").fetchall()
    }
    for column_name, statement in TRADE_COLUMN_MIGRATIONS.items():
        if column_name not in trade_columns:
            connection.execute(statement)
