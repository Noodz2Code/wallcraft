"""What LiveHost needs from a player, whatever renders the wallpaper."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Signal

from ..config import FitMode
from ..library import MediaItem


class LivePlayer(QObject):
    """Shows one live wallpaper on one monitor.

    A player starts unattached: after ``start()`` it reports ``ready`` once its window exists, and
    only then does the host place it on the desktop.
    """

    ready = Signal()        # running, and ``hwnd`` can be attached to the desktop
    failed = Signal(str)    # could not start (reason)
    exited = Signal()       # ended unexpectedly after it was ready

    def __init__(self, item: MediaItem, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.item = item

    @property
    def hwnd(self) -> int | None:
        """Native window to place on the desktop, if there is one."""
        raise NotImplementedError

    @property
    def playing(self) -> bool:
        raise NotImplementedError

    def alive(self) -> bool:
        raise NotImplementedError

    # Lifecycle -------------------------------------------------------------------- #
    def start(self) -> None:
        raise NotImplementedError

    def place(self, rect: QRect) -> None:
        """Position the window (Qt device-independent coordinates)."""

    def show_embedded(self) -> None:
        """Show the window after it was attached to the desktop."""

    def shutdown(self) -> None:
        """Stop and hide. The process, if any, may take a moment to exit; see ``alive``."""
        raise NotImplementedError

    def wait_closed(self, timeout_ms: int = 1500) -> None:
        """Block until the player is really gone (used when Wallcraft quits)."""

    # Control ---------------------------------------------------------------------- #
    def play(self) -> None:
        raise NotImplementedError

    def pause(self) -> None:
        raise NotImplementedError

    def set_fit(self, fit: FitMode) -> None:
        raise NotImplementedError

    def set_audio(self, enabled: bool, volume: int) -> None:
        raise NotImplementedError
