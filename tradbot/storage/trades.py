from sqlite3 import Connection


def create_open_trade(
    connection: Connection,
    exchange: str,
    symbol: str,
    mode: str,
    side: str,
    quantity: float,
    price: float,
    stop_loss_price: float | None,
    take_profit_price: float | None,
    reason: str,
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO trades (
            exchange, symbol, mode, side, quantity, price,
            stop_loss_price, take_profit_price, status, reason
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """,
        (
            exchange,
            symbol.upper(),
            mode,
            side.upper(),
            quantity,
            price,
            stop_loss_price,
            take_profit_price,
            reason,
        ),
    )
    return int(cursor.lastrowid)


def get_trade(connection: Connection, trade_id: int) -> dict[str, object] | None:
    row = connection.execute(
        """
        SELECT id, exchange, symbol, mode, side, quantity, price, exit_price,
               stop_loss_price, take_profit_price, realized_pnl, status,
               reason, opened_at, closed_at
        FROM trades
        WHERE id = ?
        """,
        (trade_id,),
    ).fetchone()
    return dict(row) if row else None


def list_trades(connection: Connection, status: str | None = None, limit: int = 100) -> list[dict[str, object]]:
    if status:
        rows = connection.execute(
            """
            SELECT id, exchange, symbol, mode, side, quantity, price, exit_price,
                   stop_loss_price, take_profit_price, realized_pnl, status,
                   reason, opened_at, closed_at
            FROM trades
            WHERE status = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (status.upper(), limit),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT id, exchange, symbol, mode, side, quantity, price, exit_price,
                   stop_loss_price, take_profit_price, realized_pnl, status,
                   reason, opened_at, closed_at
            FROM trades
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def close_trade(connection: Connection, trade_id: int, exit_price: float, realized_pnl: float, reason: str) -> None:
    connection.execute(
        """
        UPDATE trades
        SET status = 'CLOSED',
            exit_price = ?,
            realized_pnl = ?,
            reason = ?,
            closed_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status = 'OPEN'
        """,
        (exit_price, realized_pnl, reason, trade_id),
    )


def count_open_trades(connection: Connection, symbol: str | None = None) -> int:
    if symbol:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM trades WHERE status = 'OPEN' AND symbol = ?",
            (symbol.upper(),),
        ).fetchone()
    else:
        row = connection.execute("SELECT COUNT(*) AS count FROM trades WHERE status = 'OPEN'").fetchone()
    return int(row["count"])


def get_daily_realized_pnl(connection: Connection) -> float:
    row = connection.execute(
        """
        SELECT COALESCE(SUM(realized_pnl), 0) AS pnl
        FROM trades
        WHERE closed_at IS NOT NULL
          AND date(closed_at) = date('now')
        """
    ).fetchone()
    return float(row["pnl"])
