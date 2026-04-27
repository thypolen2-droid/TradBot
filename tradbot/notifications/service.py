import httpx

from tradbot.config import Settings
from tradbot.notifications.models import ChannelResult, Notification, NotificationResult, NotificationSeverity
from tradbot.storage.database import get_connection, initialize_database
from tradbot.storage.notifications import list_notification_events, log_notification_event


class NotificationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def status(self) -> dict[str, object]:
        return {
            "enabled": self.settings.notifications_enabled,
            "telegram_configured": bool(self.settings.telegram_bot_token and self.settings.telegram_chat_id),
            "push_webhook_configured": bool(self.settings.push_webhook_url),
        }

    def recent_events(self, limit: int = 50) -> list[dict[str, object]]:
        initialize_database(self.settings)
        with get_connection(self.settings) as connection:
            return list_notification_events(connection, limit)

    def send(self, notification: Notification) -> NotificationResult:
        initialize_database(self.settings)
        channels = self._deliver(notification)
        with get_connection(self.settings) as connection:
            event_id = log_notification_event(
                connection,
                notification.event_type,
                notification.title,
                notification.message,
                notification.severity.value,
                [channel.to_dict() for channel in channels],
            )
        return NotificationResult(event_id=event_id, notification=notification, channels=channels)

    def notify_trade_executed(self, summary: str) -> NotificationResult:
        return self.send(
            Notification(
                event_type="trade_executed",
                title="Trade executed",
                message=summary,
                severity=NotificationSeverity.INFO,
            )
        )

    def notify_loss_limit_hit(self, summary: str) -> NotificationResult:
        return self.send(
            Notification(
                event_type="loss_limit_hit",
                title="Daily loss limit hit",
                message=summary,
                severity=NotificationSeverity.CRITICAL,
            )
        )

    def notify_emergency_stop(self, enabled: bool) -> NotificationResult:
        state = "enabled" if enabled else "disabled"
        return self.send(
            Notification(
                event_type="emergency_stop",
                title=f"Emergency stop {state}",
                message=f"Emergency stop was {state}.",
                severity=NotificationSeverity.CRITICAL if enabled else NotificationSeverity.WARNING,
            )
        )

    def send_test(self) -> NotificationResult:
        return self.send(
            Notification(
                event_type="test",
                title="TradBot notification test",
                message="Notification delivery is configured and reachable.",
                severity=NotificationSeverity.INFO,
            )
        )

    def _deliver(self, notification: Notification) -> list[ChannelResult]:
        if not self.settings.notifications_enabled:
            return [ChannelResult("all", False, "Notifications disabled")]

        return [self._send_telegram(notification), self._send_push_webhook(notification)]

    def _send_telegram(self, notification: Notification) -> ChannelResult:
        if not self.settings.telegram_bot_token or not self.settings.telegram_chat_id:
            return ChannelResult("telegram", False, "Telegram not configured")

        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        text = f"{notification.title}\n{notification.message}"
        try:
            response = httpx.post(
                url,
                json={"chat_id": self.settings.telegram_chat_id, "text": text},
                timeout=10.0,
            )
            response.raise_for_status()
        except Exception as exc:
            return ChannelResult("telegram", False, str(exc))
        return ChannelResult("telegram", True, "Delivered")

    def _send_push_webhook(self, notification: Notification) -> ChannelResult:
        if not self.settings.push_webhook_url:
            return ChannelResult("push_webhook", False, "Push webhook not configured")

        try:
            response = httpx.post(
                self.settings.push_webhook_url,
                json={
                    "event_type": notification.event_type,
                    "title": notification.title,
                    "message": notification.message,
                    "severity": notification.severity.value,
                },
                timeout=10.0,
            )
            response.raise_for_status()
        except Exception as exc:
            return ChannelResult("push_webhook", False, str(exc))
        return ChannelResult("push_webhook", True, "Delivered")
