from dataclasses import dataclass
from sqlite3 import Connection


@dataclass(frozen=True)
class Candle:
    exchange: str
    symbol: str
    interval: str
    open_time: int
    close_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    quote_volume: float | None = None
    trade_count: int | None = None


def upsert_candles(connection: Connection, candles: list[Candle]) -> int:
    if not candles:
        return 0

    before = connection.total_changes
    connection.executemany(
        """
        INSERT INTO candles (
            exchange, symbol, interval, open_time, close_time,
            open, high, low, close, volume, quote_volume, trade_count
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(exchange, symbol, interval, open_time) DO UPDATE SET
            close_time = excluded.close_time,
            open = excluded.open,
            high = excluded.high,
            low = excluded.low,
            close = excluded.close,
            volume = excluded.volume,
            quote_volume = excluded.quote_volume,
            trade_count = excluded.trade_count
        """,
        [
            (
                candle.exchange,
                candle.symbol,
                candle.interval,
                candle.open_time,
                candle.close_time,
                candle.open,
                candle.high,
                candle.low,
                candle.close,
                candle.volume,
                candle.quote_volume,
                candle.trade_count,
            )
            for candle in candles
        ],
    )
    return connection.total_changes - before


def count_candles(connection: Connection, symbol: str | None = None) -> int:
    if symbol:
        row = connection.execute("SELECT COUNT(*) AS count FROM candles WHERE symbol = ?", (symbol,)).fetchone()
    else:
        row = connection.execute("SELECT COUNT(*) AS count FROM candles").fetchone()
    return int(row["count"])


def get_candle_summary(connection: Connection) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT
            exchange,
            symbol,
            interval,
            COUNT(*) AS candle_count,
            MIN(open_time) AS first_open_time,
            MAX(open_time) AS last_open_time
        FROM candles
        GROUP BY exchange, symbol, interval
        ORDER BY symbol, interval
        """
    ).fetchall()
    return [dict(row) for row in rows]


def list_candles(
    connection: Connection,
    symbol: str,
    interval: str,
    limit: int = 500,
    exchange: str = "binance",
) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT
            exchange,
            symbol,
            interval,
            open_time,
            close_time,
            open,
            high,
            low,
            close,
            volume,
            quote_volume,
            trade_count
        FROM candles
        WHERE exchange = ? AND symbol = ? AND interval = ?
        ORDER BY open_time DESC
        LIMIT ?
        """,
        (exchange, symbol.upper(), interval, limit),
    ).fetchall()
    return [dict(row) for row in reversed(rows)]


def normalize_candle(row: dict[str, object]) -> dict[str, object]:
    return {
        "exchange": row["exchange"],
        "symbol": str(row["symbol"]).upper(),
        "interval": row["interval"],
        "open_time": int(row["open_time"]),
        "close_time": int(row["close_time"]),
        "open": float(row["open"]),
        "high": float(row["high"]),
        "low": float(row["low"]),
        "close": float(row["close"]),
        "volume": float(row["volume"]),
        "quote_volume": float(row["quote_volume"]) if row["quote_volume"] is not None else None,
        "trade_count": int(row["trade_count"]) if row["trade_count"] is not None else None,
    }
