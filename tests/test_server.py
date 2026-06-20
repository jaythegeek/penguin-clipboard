from __future__ import annotations

from fastapi.testclient import TestClient

from penguin_clipboard.config import AppConfig
from penguin_clipboard.server import create_app


def test_health_is_public() -> None:
    app = create_app(
        AppConfig(
            host="127.0.0.1",
            port=8765,
            api_token="api-token",
            setup_token="setup-token",
            allow_private_network_only=False,
        )
    )
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_status_requires_bearer_token() -> None:
    app = create_app(
        AppConfig(
            host="127.0.0.1",
            port=8765,
            api_token="api-token",
            setup_token="setup-token",
            allow_private_network_only=False,
        )
    )
    client = TestClient(app)

    response = client.get("/status")

    assert response.status_code == 401


def test_setup_requires_setup_token() -> None:
    app = create_app(
        AppConfig(
            host="127.0.0.1",
            port=8765,
            api_token="api-token",
            setup_token="setup-token",
            allow_private_network_only=False,
        )
    )
    client = TestClient(app)

    response = client.get("/setup", headers={"Authorization": "Bearer setup-token"})

    assert response.status_code == 200
    data = response.json()
    assert data["bearer_token"] == "api-token"
    assert data["push_url"].endswith("/clipboard/push")
    assert data["pull_url"].endswith("/clipboard/pull")


def test_pair_page_does_not_accept_wrong_token() -> None:
    app = create_app(
        AppConfig(
            host="127.0.0.1",
            port=8765,
            api_token="api-token",
            setup_token="setup-token",
            allow_private_network_only=False,
        )
    )
    client = TestClient(app)

    response = client.get("/pair?token=nope")

    assert response.status_code == 401
