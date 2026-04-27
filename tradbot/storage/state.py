from sqlite3 import Connection


def get_state(connection: Connection, key: str, default: str | None = None) -> str | None:
    row = connection.execute("SELECT value FROM bot_state WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row else default


def set_state(connection: Connection, key: str, value: str) -> None:
    connection.execute(
        """
        INSERT INTO bot_state (key, value)
        VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            updated_at = CURRENT_TIMESTAMP
        """,
        (key, value),
    )


def is_emergency_stop_enabled(connection: Connection) -> bool:
    return get_state(connection, "emergency_stop", "false") == "true"


def set_emergency_stop(connection: Connection, enabled: bool) -> None:
    set_state(connection, "emergency_stop", "true" if enabled else "false")
