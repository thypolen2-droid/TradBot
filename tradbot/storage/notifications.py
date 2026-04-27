import json
from sqlite3 import Connection


def log_notification_event(
    connection: Connection,
    event_type: str,
    title: str,
    message: str,
    severity: str,
    channel_results: list[dict[str, object]],
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO notification_events (event_type, title, message, severity, channel_results)
        VALUES (?, ?, ?, ?, ?)
        """,
        (event_type, title, message, severity, json.dumps(channel_results)),
    )
    return int(cursor.lastrowid)


def list_notification_events(connection: Connection, limit: int = 50) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT id, event_type, title, message, severity, channel_results, created_at
        FROM notification_events
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    events: list[dict[str, object]] = []
    for row in rows:
        event = dict(row)
        event["channel_results"] = json.loads(str(event["channel_results"]))
        events.append(event)
    return events
