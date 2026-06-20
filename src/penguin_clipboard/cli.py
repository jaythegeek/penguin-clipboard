from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import qrcode  # type: ignore[import-untyped]
import uvicorn

from penguin_clipboard.config import load_config, rotate_api_token, rotate_setup_token
from penguin_clipboard.network import local_lan_ip


def _pair_url() -> str:
    config = load_config()
    return f"http://{local_lan_ip()}:{config.port}/pair?token={config.setup_token}"


def _print_qr(value: str) -> None:
    qr = qrcode.QRCode(border=1)
    qr.add_data(value)
    qr.make(fit=True)
    qr.print_ascii(invert=True)


def cmd_serve(_: argparse.Namespace) -> int:
    config = load_config()
    uvicorn.run(
        "penguin_clipboard.server:create_app",
        factory=True,
        host=config.host,
        port=config.port,
        log_level="info",
    )
    return 0


def cmd_pair(args: argparse.Namespace) -> int:
    url = _pair_url()
    if args.qr:
        _print_qr(url)
    print(url)
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    config = load_config()
    print(f"Host: {config.host}")
    print(f"Port: {config.port}")
    print(f"LAN IP: {local_lan_ip()}")
    print(f"Pair URL: {_pair_url()}")
    print(f"Private-network-only: {config.allow_private_network_only}")
    return 0


def cmd_rotate(args: argparse.Namespace) -> int:
    if args.kind == "api":
        rotate_api_token()
        print("Rotated API token. Re-pair iOS shortcuts.")
    else:
        rotate_setup_token()
        print("Rotated setup token. Generate a fresh pairing QR code.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="penguin-clipboard")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve = subparsers.add_parser("serve", help="Run the clipboard bridge server")
    serve.set_defaults(func=cmd_serve)

    pair = subparsers.add_parser("pair", help="Print a pairing URL or QR code")
    pair.add_argument("--no-qr", dest="qr", action="store_false", help="Only print the URL")
    pair.set_defaults(func=cmd_pair, qr=True)

    status = subparsers.add_parser("status", help="Show local configuration")
    status.set_defaults(func=cmd_status)

    rotate = subparsers.add_parser("rotate", help="Rotate API or setup token")
    rotate.add_argument("kind", choices=["api", "setup"])
    rotate.set_defaults(func=cmd_rotate)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
