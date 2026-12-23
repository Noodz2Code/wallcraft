"""The static layer: the regular desktop wallpaper, set through the operating system."""

from __future__ import annotations

from collections.abc import Iterable

from .config import FitMode
from .platform.base import Backend


class StaticLayer:
    """Sets static wallpapers and remembers what is on each monitor, so nothing is set twice."""

    def __init__(self, backend: Backend) -> None:
        self._backend = backend
        self._applied: dict[str, tuple[str, FitMode]] = {}  # monitor id -> what is on the desktop

    def forget(self) -> None:
        """Set everything again next time, even if it looks unchanged."""
        self._applied.clear()

    def is_applied(self, monitor_id: str, path: str, fit: FitMode) -> bool:
        return self._applied.get(monitor_id) == (path, fit)

    def apply(self, wallpapers: dict[str, str], fit: FitMode, all_monitors: Iterable[str]) -> None:
        """Set ``wallpapers`` (monitor id -> path). Raises OSError if the system refuses."""
        paths = set(wallpapers.values())
        if len(paths) == 1 and set(wallpapers) == set(all_monitors):
            self._backend.set_static_wallpaper(paths.pop(), fit, None)
        else:
            for monitor_id, path in wallpapers.items():
                self._backend.set_static_wallpaper(path, fit, monitor_id)
        self._applied.update({monitor_id: (path, fit) for monitor_id, path in wallpapers.items()})
