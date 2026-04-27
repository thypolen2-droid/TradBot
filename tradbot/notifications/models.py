from dataclasses import asdict, dataclass
from enum import StrEnum


class NotificationSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class Notification:
    event_type: str
    title: str
    message: str
    severity: NotificationSeverity = NotificationSeverity.INFO


@dataclass(frozen=True)
class ChannelResult:
    channel: str
    delivered: bool
    reason: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class NotificationResult:
    event_id: int
    notification: Notification
    channels: list[ChannelResult]

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "notification": {
                "event_type": self.notification.event_type,
                "title": self.notification.title,
                "message": self.notification.message,
                "severity": self.notification.severity.value,
            },
            "channels": [channel.to_dict() for channel in self.channels],
        }
