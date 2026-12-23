"""Fallback backend for systems without one of their own (and macOS without PyObjC).

Lets the UI and engine run for development: live wallpapers open in normal preview windows,
and static wallpapers are only logged.
"""

from __future__ import annotations

import logging

from ..config import FitMode
from .base import Backend, Monitor, qt_monitors, qt_theme

log = logging.getLogger(__name__)


class DevBackend(Backend):
    name = "dev"

    def __init__(self) -> None:
        self._current: dict[str, str] = {}

    def list_monitors(self) -> list[Monitor]:
        return qt_monitors()

    def set_static_wallpaper(self, path: str, fit: FitMode, monitor_id: str | None = None) -> None:
        self._current[monitor_id or "*"] = path
        log.info("[dev] static wallpaper %s -> %s (%s)", monitor_id or "all", path, fit.value)

    def current_static_wallpaper(self, monitor_id: str | None = None) -> str | None:
        return self._current.get(monitor_id or "*") or self._current.get("*")

    def os_theme(self) -> str:
        return qt_theme()
