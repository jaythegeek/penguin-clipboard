# Penguin Clipboard

A small, secure Linux clipboard bridge for iPhone Shortcuts.

It gives you the good bit of Apple Universal Clipboard for Linux without touching iCloud, your MacBook, or any cloud service. Your iPhone talks directly to your Linux machine over your local network.

## Features

- iPhone to Linux clipboard push
- Linux to iPhone clipboard pull
- QR pairing page for easy iOS setup
- Bearer-token auth for every clipboard endpoint
- Setup token separate from the clipboard token
- Private-network-only guard enabled by default
- No unauthenticated token leak
- No self-update endpoint
- No Windows support, by design
- Does not interfere with macOS Universal Clipboard

## Requirements

- Linux
- Python 3.12+
- `uv`
- Clipboard backend:
  - Wayland: `wl-clipboard`
  - X11: `xclip` or `xsel`

Ubuntu/X11 example:

```bash
sudo apt install xclip
```

Wayland example:

```bash
sudo apt install wl-clipboard
```

## Install for development

```bash
cd ~/code/projects/penguin-clipboard
uv sync --extra dev
uv run penguin-clipboard status
```

## Run

```bash
uv run penguin-clipboard serve
```

The service listens on port `8765` by default. Config is created at:

```text
~/.config/penguin-clipboard/config.json
```

## Pair your iPhone

In another terminal:

```bash
uv run penguin-clipboard pair
```

Scan the QR code with your iPhone. It opens a local pairing page with the URLs and token needed for Shortcuts.

### Shortcut 1: send iPhone clipboard to Linux

1. Open Shortcuts on iOS.
2. Create a new shortcut called `Send to Linux`.
3. Add `Get Clipboard`.
4. Add `Get Contents of URL`.
5. URL: use the `push_url` shown on the pairing page.
6. Method: `POST`.
7. Request Body: `JSON`.
8. JSON body:

```json
{
  "type": "text",
  "content": "Clipboard"
}
```

Use the `Clipboard` magic variable for `content`.

9. Add header:

```text
Authorization: Bearer <bearer_token>
```

### Shortcut 2: pull Linux clipboard to iPhone

1. Create a shortcut called `Pull from Linux`.
2. Add `Get Contents of URL`.
3. URL: use the `pull_url` shown on the pairing page.
4. Method: `GET`.
5. Add header:

```text
Authorization: Bearer <bearer_token>
```

6. Add `Get Dictionary Value`, key `content`.
7. Add `Copy to Clipboard`.

Tip: bind these shortcuts to Back Tap in iOS settings.

## Install as a user service

```bash
./scripts/install-user-service.sh
```

Check logs:

```bash
journalctl --user -u penguin-clipboard -f
```

Uninstall the service:

```bash
./scripts/uninstall-user-service.sh
```

## Rotate tokens

If your iPhone setup link or clipboard token leaks:

```bash
uv run penguin-clipboard rotate setup
uv run penguin-clipboard rotate api
```

After rotating the API token, update your iOS Shortcuts.

## Security model

Penguin Clipboard assumes your local network is semi-trusted, not fully trusted.

Defences:

- Clipboard endpoints require `Authorization: Bearer <api_token>`.
- Pairing requires a separate `setup_token`.
- Non-private IP clients are blocked by default.
- Tokens are stored in a `0600` config file.
- CORS is not opened to random browsers.
- There is no endpoint that returns tokens without setup auth.
- There is no remote update or command execution API.

Limitations:

- Traffic is plain HTTP on the LAN. Anyone who can sniff your local network could see clipboard content and tokens.
- For hostile networks, use Tailscale, a trusted Wi-Fi network, or a reverse proxy with TLS.
- iOS Shortcuts cannot provide true automatic background clipboard sync. You trigger sync via Shortcut, Back Tap, widget, or share sheet.

## MacBook compatibility

This does not integrate with Apple Continuity or iCloud clipboard. It only changes the Linux clipboard when you explicitly run your iOS Shortcut, and only reads the Linux clipboard when you explicitly pull it. Your MacBook Universal Clipboard should continue working exactly as before.

## Development

```bash
uv sync --extra dev
uv run ruff check .
uv run mypy .
uv run pytest
```
