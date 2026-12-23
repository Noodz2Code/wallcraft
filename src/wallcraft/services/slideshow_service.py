"""Slideshow mode: which files take part, which one is showing, and when the next one is due."""

from __future__ import annotations

import os
import time

from ..config import Mode
from ..library import is_inside, is_live
from ..slideshow import Slideshow
from .config_store import ConfigStore
from .library_service import LibraryService


class SlideshowService:
    """Keeps a ``Slideshow`` in step with the settings, and its position saved across restarts."""

    def __init__(self, store: ConfigStore, library: LibraryService) -> None:
        self._store = store
        self._library = library
        self._playlist = Slideshow()

    @property
    def _cfg(self):
        return self._store.config.slideshow

    @property
    def _state(self):
        return self._store.config.state

    @property
    def _next_due(self) -> float:
        return self._state.slideshow_changed_at + self._cfg.interval_minutes * 60

    def items(self) -> list[str]:
        """Files in the slideshow: the library or the playlist, with folders expanded."""
        cfg = self._cfg
        if cfg.use_library or not cfg.items:
            paths = [i.path for i in self._library.items]
        else:
            paths = []
            for p in cfg.items:
                if os.path.isdir(p):
                    paths.extend(i.path for i in self._library.items if is_inside(i.path, p))
                else:
                    paths.append(p)
        return paths if cfg.include_live else [p for p in paths if not self._is_live(p)]

    def _is_live(self, path: str) -> bool:
        item = self._library.find(path)
        return item.is_live if item else is_live(path)

    def next_change(self) -> float | None:
        """When the wallpaper changes next (Unix time), or None if no slideshow is running."""
        if self._store.config.mode is not Mode.SLIDESHOW or not self._state.slideshow_current:
            return None
        return self._next_due

    def advance(self, step: int = 1) -> str | None:
        self._sync()
        current = self._playlist.next() if step >= 0 else self._playlist.previous()
        self._state.slideshow_current = current or ""
        self._state.slideshow_changed_at = time.time()
        self._store.save_later()
        return current

    def current(self) -> str | None:
        """The wallpaper to show now, moving on first if the interval has passed."""
        if not self.items():
            # Library not scanned yet (or empty): keep the saved position and timer untouched.
            return self._state.slideshow_current or None
        self._sync()
        current = self._playlist.current
        if current is None or time.time() >= self._next_due:
            current = self.advance()
        return current

    def _sync(self) -> None:
        self._playlist.configure(self.items(), self._cfg.shuffle, current=self._state.slideshow_current or None)
