from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Literal

ClipboardKind = Literal["text", "image"]


class ClipboardError(RuntimeError):
    pass


@dataclass(frozen=True)
class ClipboardContent:
    kind: ClipboardKind
    content: str
    mime_type: str


def _has(command: str) -> bool:
    return shutil.which(command) is not None


def _is_wayland() -> bool:
    return (
        bool(os.environ.get("WAYLAND_DISPLAY"))
        or os.environ.get("XDG_SESSION_TYPE") == "wayland"
    )


def _is_x11() -> bool:
    return bool(os.environ.get("DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "x11"


def available_backend() -> str:
    if _is_wayland() and _has("wl-copy") and _has("wl-paste"):
        return "wayland"
    if _is_x11() and _has("xclip"):
        return "x11-xclip"
    if _is_x11() and _has("xsel"):
        return "x11-xsel"
    raise ClipboardError(
        "No supported clipboard backend found. Install wl-clipboard for Wayland, "
        "or xclip/xsel for X11."
    )


def write_text(text: str) -> None:
    backend = available_backend()
    if backend == "wayland":
        subprocess.run(["wl-copy", "--type", "text/plain"], input=text.encode(), check=True)
        return
    if backend == "x11-xclip":
        subprocess.run(
            ["xclip", "-selection", "clipboard"], input=text.encode(), check=True
        )
        return
    subprocess.run(["xsel", "--clipboard", "--input"], input=text.encode(), check=True)


def read_text() -> str:
    backend = available_backend()
    if backend == "wayland":
        result = subprocess.run(
            ["wl-paste", "--no-newline"], check=True, capture_output=True, text=True
        )
        return result.stdout
    if backend == "x11-xclip":
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-out"],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout
    result = subprocess.run(
        ["xsel", "--clipboard", "--output"], check=True, capture_output=True, text=True
    )
    return result.stdout
