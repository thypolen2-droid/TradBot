from sqlite3 import Connection


def initialize_paper_wallet(connection: Connection, initial_balance: float, quote_asset: str = "USDT") -> None:
    row = connection.execute("SELECT asset FROM paper_balances WHERE asset = ?", (quote_asset,)).fetchone()
    if row is None:
        connection.execute(
            "INSERT INTO paper_balances (asset, free, locked) VALUES (?, ?, 0)",
            (quote_asset, initial_balance),
        )


def get_balance(connection: Connection, asset: str) -> dict[str, float]:
    row = connection.execute(
        "SELECT asset, free, locked FROM paper_balances WHERE asset = ?",
        (asset.upper(),),
    ).fetchone()
    if row is None:
        return {"asset": asset.upper(), "free": 0.0, "locked": 0.0}
    return {"asset": str(row["asset"]), "free": float(row["free"]), "locked": float(row["locked"])}


def list_balances(connection: Connection) -> list[dict[str, float | str]]:
    rows = connection.execute("SELECT asset, free, locked FROM paper_balances ORDER BY asset").fetchall()
    return [{"asset": str(row["asset"]), "free": float(row["free"]), "locked": float(row["locked"])} for row in rows]


def add_balance(connection: Connection, asset: str, amount: float) -> None:
    active_asset = asset.upper()
    connection.execute(
        """
        INSERT INTO paper_balances (asset, free, locked)
        VALUES (?, ?, 0)
        ON CONFLICT(asset) DO UPDATE SET
            free = free + excluded.free,
            updated_at = CURRENT_TIMESTAMP
        """,
        (active_asset, amount),
    )


def subtract_balance(connection: Connection, asset: str, amount: float) -> None:
    active_asset = asset.upper()
    balance = get_balance(connection, active_asset)
    if float(balance["free"]) < amount:
        raise ValueError(f"Insufficient {active_asset} balance")
    connection.execute(
        """
        UPDATE paper_balances
        SET free = free - ?, updated_at = CURRENT_TIMESTAMP
        WHERE asset = ?
        """,
        (amount, active_asset),
    )
