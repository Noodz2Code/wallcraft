"""The command that starts Wallcraft again, for "start at login" entries."""

from __future__ import annotations

import sys

AUTOSTART_FLAG = "--autostart"


def launch_args(executable: str | None = None) -> list[str]:
    """Program and arguments. ``executable`` replaces the current program or interpreter."""
    exe = executable or sys.executable
    if getattr(sys, "frozen", False):
        return [exe, AUTOSTART_FLAG]
    return [exe, "-m", "wallcraft", AUTOSTART_FLAG]
