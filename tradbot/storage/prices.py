from dataclasses import dataclass
from sqlite3 import Connection


@dataclass(frozen=True)
class PriceTick:
    exchange: str
    symbol: str
    price: float
    event_time: int


def insert_price_tick(connection: Connection, tick: PriceTick) -> None:
    connection.execute(
        """
        INSERT INTO price_ticks (exchange, symbol, price, event_time)
        VALUES (?, ?, ?, ?)
        """,
        (tick.exchange, tick.symbol, tick.price, tick.event_time),
    )


def upsert_latest_price(connection: Connection, tick: PriceTick) -> None:
    connection.execute(
        """
        INSERT INTO latest_prices (exchange, symbol, price, event_time)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(exchange, symbol) DO UPDATE SET
            price = excluded.price,
            event_time = excluded.event_time,
            updated_at = CURRENT_TIMESTAMP
        """,
        (tick.exchange, tick.symbol, tick.price, tick.event_time),
    )


def store_price_tick(connection: Connection, tick: PriceTick) -> None:
    insert_price_tick(connection, tick)
    upsert_latest_price(connection, tick)


def get_latest_prices(connection: Connection) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT exchange, symbol, price, event_time, updated_at
        FROM latest_prices
        ORDER BY symbol
        """
    ).fetchall()
    return [dict(row) for row in rows]
