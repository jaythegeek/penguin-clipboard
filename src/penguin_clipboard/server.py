from __future__ import annotations

import hmac
import logging
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from penguin_clipboard import clipboard
from penguin_clipboard.config import AppConfig, load_config
from penguin_clipboard.network import is_private_or_loopback, local_lan_ip

logger = logging.getLogger(__name__)


class ClipboardPush(BaseModel):
    type: Literal["text", "url"] = "text"
    content: str = Field(min_length=1, max_length=200_000)


class ClipboardPull(BaseModel):
    type: Literal["text"]
    content: str


class StatusResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    backend: str | None
    lan_ip: str
    port: int


class SetupResponse(BaseModel):
    status: Literal["ok"]
    service: str
    push_url: str
    pull_url: str
    bearer_token: str
    ios_shortcuts: dict[str, str]


def _bearer_value(authorization: str | None) -> str | None:
    if not authorization:
        return None
    prefix = "Bearer "
    if not authorization.startswith(prefix):
        return None
    return authorization[len(prefix) :]


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def create_app(config: AppConfig | None = None) -> FastAPI:
    active_config = config or load_config()

    app = FastAPI(
        title="Penguin Clipboard",
        description="A secure local clipboard bridge for iPhone shortcuts and Linux.",
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    async def require_private_network(request: Request) -> None:
        ip = _client_ip(request)
        if active_config.allow_private_network_only and not is_private_or_loopback(ip):
            logger.warning("Blocked non-private client: %s", ip)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only private network clients are allowed.",
            )

    async def require_api_token(
        request: Request,
        private_network: None = Depends(require_private_network),
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        del private_network
        supplied = _bearer_value(authorization)
        if not supplied or not hmac.compare_digest(supplied, active_config.api_token):
            logger.warning("Rejected API auth from %s", _client_ip(request))
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorised")

    async def require_setup_token(
        request: Request,
        private_network: None = Depends(require_private_network),
        authorization: Annotated[str | None, Header()] = None,
    ) -> None:
        del private_network
        supplied = _bearer_value(authorization)
        if not supplied or not hmac.compare_digest(supplied, active_config.setup_token):
            logger.warning("Rejected setup auth from %s", _client_ip(request))
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorised")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/status", response_model=StatusResponse)
    async def status_endpoint(api_token: None = Depends(require_api_token)) -> StatusResponse:
        del api_token
        backend: str | None
        try:
            backend = clipboard.available_backend()
        except clipboard.ClipboardError:
            backend = None
        return StatusResponse(
            status="ok",
            service="penguin-clipboard",
            version="0.1.0",
            backend=backend,
            lan_ip=local_lan_ip(),
            port=active_config.port,
        )

    def setup_response() -> SetupResponse:
        ip = local_lan_ip()
        base_url = f"http://{ip}:{active_config.port}"
        return SetupResponse(
            status="ok",
            service="penguin-clipboard",
            push_url=f"{base_url}/clipboard/push",
            pull_url=f"{base_url}/clipboard/pull",
            bearer_token=active_config.api_token,
            ios_shortcuts={
                "push": (
                    "Create a shortcut that gets clipboard, then POSTs JSON to push_url "
                    "with Authorization: Bearer bearer_token."
                ),
                "pull": (
                    "Create a shortcut that GETs pull_url with Authorization: Bearer "
                    "bearer_token, then copies content to clipboard."
                ),
            },
        )

    @app.get("/setup", response_model=SetupResponse)
    async def setup(setup_token: None = Depends(require_setup_token)) -> SetupResponse:
        del setup_token
        return setup_response()

    @app.get("/pair", response_class=HTMLResponse)
    async def pair_page(
        request: Request,
        token: Annotated[str, Query(min_length=1)],
        private_network: None = Depends(require_private_network),
    ) -> HTMLResponse:
        del private_network
        if not hmac.compare_digest(token, active_config.setup_token):
            logger.warning("Rejected pairing page auth from %s", _client_ip(request))
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorised")

        setup_data = setup_response()
        html = f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Pair Penguin Clipboard</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, sans-serif;
      margin: 2rem;
      line-height: 1.5;
    }}
    code, pre {{
      background: #f2f2f7;
      border-radius: 8px;
      padding: 0.75rem;
      display: block;
      overflow-x: auto;
    }}
    .card {{ border: 1px solid #d1d1d6; border-radius: 16px; padding: 1rem; margin: 1rem 0; }}
  </style>
</head>
<body>
  <h1>Penguin Clipboard</h1>
  <p>Your Linux machine is ready. Create two iOS Shortcuts using the values below.</p>
  <div class=\"card\">
    <h2>Send iPhone clipboard to Linux</h2>
    <ol>
      <li>Add <strong>Get Clipboard</strong>.</li>
      <li>Add <strong>Get Contents of URL</strong>.</li>
      <li>URL: <code>{setup_data.push_url}</code></li>
      <li>Method: <strong>POST</strong>, Request Body: <strong>JSON</strong>.</li>
      <li>JSON: <code>{{\"type\": \"text\", \"content\": Clipboard}}</code></li>
      <li>Header: <code>Authorization: Bearer {setup_data.bearer_token}</code></li>
    </ol>
  </div>
  <div class=\"card\">
    <h2>Pull Linux clipboard to iPhone</h2>
    <ol>
      <li>Add <strong>Get Contents of URL</strong>.</li>
      <li>URL: <code>{setup_data.pull_url}</code></li>
      <li>Method: <strong>GET</strong>.</li>
      <li>Header: <code>Authorization: Bearer {setup_data.bearer_token}</code></li>
      <li>Add <strong>Get Dictionary Value</strong> for <code>content</code>.</li>
      <li>Add <strong>Copy to Clipboard</strong>.</li>
    </ol>
  </div>
  <p>
    Tip: bind the shortcuts to Back Tap. Nothing touches iCloud, and your MacBook
    Universal Clipboard remains unchanged.
  </p>
</body>
</html>"""
        return HTMLResponse(html)

    @app.post("/clipboard/push")
    async def push_clipboard(
        payload: ClipboardPush,
        api_token: None = Depends(require_api_token),
    ) -> dict[str, str | int]:
        del api_token
        clipboard.write_text(payload.content)
        logger.info(
            "Accepted %s clipboard payload with %d chars", payload.type, len(payload.content)
        )
        return {"status": "ok", "chars": len(payload.content)}

    @app.get("/clipboard/pull", response_model=ClipboardPull)
    async def pull_clipboard(api_token: None = Depends(require_api_token)) -> ClipboardPull:
        del api_token
        return ClipboardPull(type="text", content=clipboard.read_text())

    return app


app = create_app()
