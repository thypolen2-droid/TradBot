from pathlib import Path

from tradbot.config import Settings
from tradbot.testing.readiness import ReadinessService


def test_paper_readiness_passes_for_safe_defaults(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'readiness.db'}", paper_initial_balance=1000.0)

    readiness = ReadinessService(settings).paper_trading()

    assert readiness.ready is True
    assert readiness.recommended_duration == "2-4 weeks"
    assert all(check.passed for check in readiness.checks)


def test_paper_readiness_fails_when_real_trading_enabled(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'readiness.db'}",
        trading_mode="real",
        enable_real_trading=True,
    )

    readiness = ReadinessService(settings).paper_trading()

    assert readiness.ready is False
    assert any(check.name == "paper_mode" and not check.passed for check in readiness.checks)
