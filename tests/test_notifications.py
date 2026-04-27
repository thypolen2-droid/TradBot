from pathlib import Path

from tradbot.config import Settings
from tradbot.notifications.models import Notification, NotificationSeverity
from tradbot.notifications.service import NotificationService
from tradbot.risk.service import RiskService
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.notifications import list_notification_events
from tradbot.trading.models import ExecutionStatus
from tradbot.trading.paper import PaperTradingEngine


class FakeResponse:
    def raise_for_status(self) -> None:
        return None


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "database_url": f"sqlite:///{tmp_path / 'tradbot.db'}",
        "paper_initial_balance": 1000.0,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_notification_logs_event_without_channels(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)

    result = NotificationService(settings).send(
        Notification("test", "Hello", "World", NotificationSeverity.INFO)
    )

    assert result.event_id == 1
    assert [channel.channel for channel in result.channels] == ["telegram", "push_webhook"]
    assert result.channels[0].delivered is False
    with get_connection(settings) as connection:
        events = list_notification_events(connection)
    assert events[0]["event_type"] == "test"


def test_notification_delivers_to_configured_channels(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    def fake_post(url: str, json: dict[str, object], timeout: float) -> FakeResponse:
        calls.append((url, json))
        return FakeResponse()

    monkeypatch.setattr("tradbot.notifications.service.httpx.post", fake_post)
    settings = make_settings(
        tmp_path,
        telegram_bot_token="token",
        telegram_chat_id="chat",
        push_webhook_url="https://example.test/push",
    )

    result = NotificationService(settings).send_test()

    assert all(channel.delivered for channel in result.channels)
    assert len(calls) == 2


def test_paper_trade_emits_trade_executed_notification(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)

    result = PaperTradingEngine(settings).buy("BTCUSDT", 100.0)

    assert result.status == ExecutionStatus.FILLED
    with get_connection(settings) as connection:
        events = list_notification_events(connection)
    assert events[0]["event_type"] == "trade_executed"


def test_emergency_stop_emits_notification(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)

    RiskService(settings).set_emergency_stop(True)

    with get_connection(settings) as connection:
        events = list_notification_events(connection)
    assert events[0]["event_type"] == "emergency_stop"
    assert events[0]["severity"] == "CRITICAL"


def test_daily_loss_limit_rejection_emits_alert(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    initialize_database(settings)
    with get_connection(settings) as connection:
        connection.execute(
            """
            INSERT INTO trades (
                exchange, symbol, mode, side, quantity, price, realized_pnl,
                status, reason, closed_at
            )
            VALUES ('binance', 'BTCUSDT', 'paper', 'BUY', 1, 100, -31, 'CLOSED', 'seed loss', CURRENT_TIMESTAMP)
            """
        )

    result = PaperTradingEngine(settings).buy("BTCUSDT", 100.0)

    assert result.status == ExecutionStatus.REJECTED
    assert result.reason == "Daily loss limit reached"
    with get_connection(settings) as connection:
        events = list_notification_events(connection)
    assert events[0]["event_type"] == "loss_limit_hit"
