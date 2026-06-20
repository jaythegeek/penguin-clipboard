from __future__ import annotations

import json
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

APP_NAME = "penguin-clipboard"
DEFAULT_PORT = 8765
DEFAULT_HOST = "0.0.0.0"


@dataclass(frozen=True)
class AppConfig:
    host: str
    port: int
    api_token: str
    setup_token: str
    allow_private_network_only: bool

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"


def config_dir() -> Path:
    return Path.home() / ".config" / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.json"


def _new_token() -> str:
    return secrets.token_urlsafe(32)


def _normalise(raw: dict[str, Any]) -> AppConfig:
    api_token = raw.get("api_token")
    setup_token = raw.get("setup_token")
    if not isinstance(api_token, str) or not api_token:
        api_token = _new_token()
    if not isinstance(setup_token, str) or not setup_token:
        setup_token = _new_token()

    return AppConfig(
        host=str(raw.get("host") or DEFAULT_HOST),
        port=int(raw.get("port") or DEFAULT_PORT),
        api_token=api_token,
        setup_token=setup_token,
        allow_private_network_only=bool(raw.get("allow_private_network_only", True)),
    )


def load_config() -> AppConfig:
    path = config_path()
    raw: dict[str, Any] = {}
    if path.exists():
        raw = json.loads(path.read_text())
    config = _normalise(raw)
    save_config(config)
    return config


def save_config(config: AppConfig) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "host": config.host,
                "port": config.port,
                "api_token": config.api_token,
                "setup_token": config.setup_token,
                "allow_private_network_only": config.allow_private_network_only,
            },
            indent=2,
        )
        + "\n"
    )
    path.chmod(0o600)


def rotate_api_token() -> AppConfig:
    current = load_config()
    updated = AppConfig(
        host=current.host,
        port=current.port,
        api_token=_new_token(),
        setup_token=current.setup_token,
        allow_private_network_only=current.allow_private_network_only,
    )
    save_config(updated)
    return updated


def rotate_setup_token() -> AppConfig:
    current = load_config()
    updated = AppConfig(
        host=current.host,
        port=current.port,
        api_token=current.api_token,
        setup_token=_new_token(),
        allow_private_network_only=current.allow_private_network_only,
    )
    save_config(updated)
    return updated
