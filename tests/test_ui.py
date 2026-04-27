from fastapi.testclient import TestClient

from tradbot.api.app import create_app


def test_dashboard_route_serves_html() -> None:
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert "TradBot" in response.text
    assert "/ui/app.js" in response.text
    assert "/ui/manifest.webmanifest" in response.text
    assert "Insights" in response.text


def test_ui_static_assets_are_served() -> None:
    client = TestClient(create_app())

    app_response = client.get("/ui/app.js")
    css_response = client.get("/ui/styles.css")

    assert app_response.status_code == 200
    assert "refreshAll" in app_response.text
    assert css_response.status_code == 200
    assert "metrics-grid" in css_response.text
