"""Finding mpv and building its command line (plain Python, no Qt)."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

from ..config import FitMode

log = logging.getLogger(__name__)

EXE_NAME = "mpv.exe" if sys.platform == "win32" else "mpv"

# mpv properties for each fit mode: (keepaspect, panscan, video-unscaled)
FIT_PROPERTIES: dict[FitMode, dict[str, object]] = {
    FitMode.FILL: {"keepaspect": True, "panscan": 1.0, "video-unscaled": "no"},
    FitMode.SPAN: {"keepaspect": True, "panscan": 1.0, "video-unscaled": "no"},
    FitMode.FIT: {"keepaspect": True, "panscan": 0.0, "video-unscaled": "no"},
    FitMode.TILE: {"keepaspect": True, "panscan": 0.0, "video-unscaled": "no"},
    FitMode.STRETCH: {"keepaspect": False, "panscan": 0.0, "video-unscaled": "no"},
    FitMode.CENTER: {"keepaspect": True, "panscan": 0.0, "video-unscaled": "downscale-big"},
}

# Options every supported mpv build has.
CORE_OPTIONS = [
    "--no-config",
    "--loop-file=inf",
    "--keep-open=yes",
    "--force-window=yes",
    "--hwdec=auto-safe",
    "--input-default-bindings=no",
    "--input-cursor=no",
    "--cursor-autohide=no",
    "--osd-level=0",
    "--stop-screensaver=no",
    "--msg-level=all=warn",
    "--title=Wallcraft live wallpaper",
]
# Options that only exist in newer or platform-specific builds; added only if supported.
OPTIONAL_OPTIONS = [
    "--osc=no",  # only in builds with Lua
    "--media-controls=no",
    "--auto-window-resize=no",
    "--keepaspect-window=no",
    "--input-vo-keyboard=no",
    "--snap-window=no",
    "--taskbar-progress=no",
    "--window-dragging=no",
]
EMBEDDED_OPTIONS = [
    "--border=no",
    "--ontop=no",
    "--window-minimized=yes",  # never steal focus; the backend un-minimizes after embedding
    "--geometry=-9999:0",      # and stay off-screen until then
]


def find_mpv() -> str | None:
    """Bundled mpv first, then $WALLCRAFT_MPV, then a dev copy in vendor/mpv, then PATH."""
    env = os.environ.get("WALLCRAFT_MPV")
    if env:
        return env if os.path.isfile(env) else None
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(getattr(sys, "_MEIPASS", "")) / "mpv" / EXE_NAME)
        candidates.append(Path(sys.executable).resolve().parent / "mpv" / EXE_NAME)
    else:
        candidates.append(Path(__file__).resolve().parents[3] / "vendor" / "mpv" / EXE_NAME)
    for c in candidates:
        if c.is_file():
            return str(c)
    return shutil.which("mpv")


def _no_window_flags() -> int:
    return 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW


@lru_cache(maxsize=4)
def supported_options(mpv: str) -> frozenset[str]:
    """Names of the options this mpv build accepts (unknown options make mpv refuse to start)."""
    try:
        out = subprocess.run([mpv, "--no-config", "--list-options"], capture_output=True, text=True,
                             timeout=15, creationflags=_no_window_flags()).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("Could not query mpv options: %s", exc)
        return frozenset()
    names = set()
    for line in out.splitlines():
        token = line.strip().split(" ", 1)[0]
        if token.startswith("--"):
            names.add(token[2:])
    return frozenset(names)


def option_name(arg: str) -> str:
    name = arg[2:].split("=", 1)[0]
    return name[3:] if name.startswith("no-") else name


def build_args(path: str, ipc: str, fit: FitMode, muted: bool, volume: int, embedded: bool,
               supported: frozenset[str], wid: int = 0) -> list[str]:
    """mpv command line. ``wid``: draw into that existing window (X11) instead of opening one."""
    args = list(CORE_OPTIONS)
    args.append(f"--input-ipc-server={ipc}")
    args += [f"--volume={clamp_volume(volume)}", f"--mute={'yes' if muted else 'no'}"]
    if muted:
        args.append("--aid=no")  # don't decode audio at all while muted
    if wid:
        args.append(f"--wid={wid}")
    elif embedded:
        args += EMBEDDED_OPTIONS
    else:
        args.append("--geometry=960x540")
    args += [a for a in OPTIONAL_OPTIONS if option_name(a) in supported]
    for name, value in FIT_PROPERTIES[fit].items():
        args.append(f"--{name}={_option_value(value)}")
    args += ["--", path]
    return args


def mpvpaper_args(path: str, ipc: str, fit: FitMode, muted: bool, volume: int, output: str) -> list[str]:
    """mpvpaper (Wayland layer-shell wallpaper) command line; mpv options go through -o."""
    opts = ["loop-file=inf", "hwdec=auto-safe", "input-default-bindings=no", "osd-level=0",
            "msg-level=all=warn", f"input-ipc-server={ipc}", f"volume={clamp_volume(volume)}",
            f"mute={'yes' if muted else 'no'}"]
    if muted:
        opts.append("aid=no")
    opts += [f"{name}={_option_value(value)}" for name, value in FIT_PROPERTIES[fit].items()]
    return ["-o", " ".join(opts), output or "*", path]


def clamp_volume(volume: int) -> int:
    return max(0, min(100, volume))


def _option_value(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)
