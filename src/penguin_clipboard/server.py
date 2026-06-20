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
        auth_header = f"Authorization: Bearer {setup_data.bearer_token}"
        push_json = '{"type":"text","content":"Clipboard"}'
        html = f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Pair Penguin Clipboard</title>
  <style>
    body {{
      background: #f7f7fb;
      color: #1c1c1e;
      font-family: -apple-system, BlinkMacSystemFont, sans-serif;
      line-height: 1.5;
      margin: 0;
      padding: 1rem;
    }}
    main {{ margin: 0 auto; max-width: 720px; }}
    .card {{
      background: white;
      border: 1px solid #d1d1d6;
      border-radius: 18px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.06);
      margin: 1rem 0;
      padding: 1rem;
    }}
    .copy-row {{ display: grid; gap: 0.5rem; margin: 0.75rem 0; }}
    label {{ color: #3a3a3c; font-size: 0.9rem; font-weight: 700; }}
    textarea {{
      background: #f2f2f7;
      border: 1px solid #d1d1d6;
      border-radius: 12px;
      box-sizing: border-box;
      color: #111;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.9rem;
      min-height: 3rem;
      padding: 0.75rem;
      resize: vertical;
      width: 100%;
    }}
    button {{
      appearance: none;
      background: #007aff;
      border: 0;
      border-radius: 12px;
      color: white;
      cursor: pointer;
      font-size: 1rem;
      font-weight: 700;
      padding: 0.8rem 1rem;
      width: 100%;
    }}
    button.copied {{ background: #34c759; }}
    code {{ background: #f2f2f7; border-radius: 6px; padding: 0.1rem 0.3rem; }}
    ol {{ padding-left: 1.4rem; }}
  </style>
</head>
<body>
<main>
  <h1>Penguin Clipboard</h1>
  <p>Your Linux machine is ready. Create two iOS Shortcuts using the values below.</p>

  <div class=\"card\">
    <h2>Copy these bits</h2>
    <div class=\"copy-row\">
      <label for=\"push-url\">Push URL, iPhone to Linux</label>
      <textarea id=\"push-url\" readonly>{setup_data.push_url}</textarea>
      <button type=\"button\" data-copy=\"push-url\">Copy Push URL</button>
    </div>
    <div class=\"copy-row\">
      <label for=\"pull-url\">Pull URL, Linux to iPhone</label>
      <textarea id=\"pull-url\" readonly>{setup_data.pull_url}</textarea>
      <button type=\"button\" data-copy=\"pull-url\">Copy Pull URL</button>
    </div>
    <div class=\"copy-row\">
      <label for=\"auth-header\">Header</label>
      <textarea id=\"auth-header\" readonly>{auth_header}</textarea>
      <button type=\"button\" data-copy=\"auth-header\">Copy Header</button>
    </div>
    <div class=\"copy-row\">
      <label for=\"bearer-token\">Token only</label>
      <textarea id=\"bearer-token\" readonly>{setup_data.bearer_token}</textarea>
      <button type=\"button\" data-copy=\"bearer-token\">Copy Token</button>
    </div>
    <div class=\"copy-row\">
      <label for=\"push-json\">Push JSON body</label>
      <textarea id=\"push-json\" readonly>{push_json}</textarea>
      <button type=\"button\" data-copy=\"push-json\">Copy JSON Body</button>
    </div>
  </div>

  <div class=\"card\">
    <h2>Send iPhone clipboard to Linux</h2>
    <ol>
      <li>Add <strong>Get Clipboard</strong>.</li>
      <li>Add <strong>Get Contents of URL</strong>.</li>
      <li>URL: paste <strong>Push URL</strong>.</li>
      <li>Method: <strong>POST</strong>, Request Body: <strong>JSON</strong>.</li>
      <li>JSON keys: <code>type</code> = <code>text</code>, <code>content</code> = Clipboard.</li>
      <li>Header: paste <strong>Authorization</strong> with the bearer token.</li>
    </ol>
  </div>

  <div class=\"card\">
    <h2>Pull Linux clipboard to iPhone</h2>
    <ol>
      <li>Add <strong>Get Contents of URL</strong>.</li>
      <li>URL: paste <strong>Pull URL</strong>.</li>
      <li>Method: <strong>GET</strong>.</li>
      <li>Header: paste <strong>Authorization</strong> with the bearer token.</li>
      <li>Add <strong>Get Dictionary Value</strong> for <code>content</code>.</li>
      <li>Add <strong>Copy to Clipboard</strong>.</li>
    </ol>
  </div>

  <p>
    Tip: bind the shortcuts to Back Tap. Nothing touches iCloud, and your MacBook
    Universal Clipboard remains unchanged.
  </p>
</main>
<script>
  async function copyValue(id, button) {{
    const field = document.getElementById(id);
    field.focus();
    field.select();
    field.setSelectionRange(0, field.value.length);

    try {{
      if (navigator.clipboard && window.isSecureContext) {{
        await navigator.clipboard.writeText(field.value);
      }} else {{
        document.execCommand('copy');
      }}
      const original = button.textContent;
      button.textContent = 'Copied';
      button.classList.add('copied');
      setTimeout(() => {{
        button.textContent = original;
        button.classList.remove('copied');
      }}, 1400);
    }} catch (error) {{
      button.textContent = 'Select and copy manually';
    }}
  }}

  document.querySelectorAll('button[data-copy]').forEach((button) => {{
    button.addEventListener('click', () => copyValue(button.dataset.copy, button));
  }});
</script>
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
