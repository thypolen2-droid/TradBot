from pathlib import Path

from fastapi.testclient import TestClient

from tradbot.api.app import create_app
from tradbot.config import Settings
from tradbot.deployment.readiness import DeploymentReadinessService


def test_deployment_readiness_passes_for_backend_defaults(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'deploy.db'}")

    readiness = DeploymentReadinessService(settings).check()

    assert readiness.deployable is True
    assert readiness.real_trading_ready is False
    assert any(check.name == "database" and check.passed for check in readiness.checks)


def test_deployment_readiness_endpoint(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'deploy.db'}")
    client = TestClient(create_app(settings))

    response = client.get("/deployment/readiness")

    assert response.status_code == 200
    assert response.json()["deployable"] is True


def test_pwa_assets_are_served(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'deploy.db'}")
    client = TestClient(create_app(settings))

    manifest = client.get("/ui/manifest.webmanifest")
    worker = client.get("/ui/service-worker.js")
    icon = client.get("/ui/icon.svg")

    assert manifest.status_code == 200
    assert manifest.json()["display"] == "standalone"
    assert worker.status_code == 200
    assert "CACHE_NAME" in worker.text
    assert icon.status_code == 200
