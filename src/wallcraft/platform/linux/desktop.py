"""Which Linux desktop is running, and running its command-line tools.

All commands go through ``Runner`` so tests can check them without touching the real desktop.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess

GNOME_LIKE = ("gnome", "budgie")


def desktop_family(env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    names = (env.get("XDG_CURRENT_DESKTOP", "") + ":" + env.get("DESKTOP_SESSION", "")).lower()
    tokens = set(filter(None, re.split(r"[:;,\s]+", names)))
    for family, keys in (
        ("kde", {"kde", "plasma", "plasmawayland"}),
        ("xfce", {"xfce", "xubuntu"}),
        ("cinnamon", {"x-cinnamon", "cinnamon"}),
        ("mate", {"mate"}),
        ("lxqt", {"lxqt", "lubuntu"}),
        ("budgie", {"budgie", "budgie-desktop"}),
        ("sway", {"sway"}),
        ("hyprland", {"hyprland"}),
        ("gnome", {"gnome", "ubuntu", "unity", "pop", "gnome-xorg", "gnome-classic"}),
    ):
        if tokens & keys:
            return family
    return "unknown"


def session_type(env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    kind = env.get("XDG_SESSION_TYPE", "").lower()
    if kind in ("x11", "wayland"):
        return kind
    return "wayland" if env.get("WAYLAND_DISPLAY") else "x11"


class Runner:
    """Runs desktop commands. Tests replace this with a recorder."""

    def which(self, name: str) -> str | None:
        return shutil.which(name)

    def require(self, name: str) -> str:
        exe = self.which(name)
        if not exe:
            raise OSError(f"'{name}' is needed to change the wallpaper on this desktop but wasn't found.")
        return exe

    def run(self, cmd: list[str], check: bool = True) -> str:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OSError(f"{cmd[0]} failed: {exc}") from exc
        if check and proc.returncode != 0:
            raise OSError(f"{cmd[0]} failed: {(proc.stderr or proc.stdout).strip()[:200]}")
        return proc.stdout
