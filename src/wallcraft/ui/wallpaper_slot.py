"""Thumbnail with buttons for picking a single wallpaper."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from .picker import pick_wallpaper
from .widgets import ElidedLabel, ThumbLabel, button, label

if TYPE_CHECKING:
    from .context import AppContext


class WallpaperSlot(QFrame):
    """Thumbnail + Choose/Clear buttons for picking a single wallpaper."""

    changed = Signal(str)

    def __init__(self, ctx: AppContext, title: str, thumb: QSize | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        thumb = thumb or QSize(240, 135)
        self._ctx = ctx
        self._path = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        head = QHBoxLayout()
        head.setSpacing(8)
        self._title = label(title, "h2")
        head.addWidget(self._title)
        self._in_use = label("In use", "tagInUse")
        self._in_use.setVisible(False)
        head.addWidget(self._in_use, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addStretch(1)
        lay.addLayout(head)
        self._thumb = ThumbLabel(ctx, thumb)
        lay.addWidget(self._thumb)
        self._name = ElidedLabel("", "small", Qt.TextElideMode.ElideMiddle)
        self._name.setFixedWidth(thumb.width())
        lay.addWidget(self._name)
        row = QHBoxLayout()
        row.setSpacing(6)
        choose = button("Choose…")
        choose.clicked.connect(self._choose)
        self._clear = button("Clear", flat=True)
        self._clear.clicked.connect(lambda: self._set("", emit=True))
        row.addWidget(choose)
        row.addWidget(self._clear)
        row.addStretch(1)
        lay.addLayout(row)
        self._set("", emit=False)

    @property
    def path(self) -> str:
        return self._path

    def set_in_use(self, in_use: bool) -> None:
        self._in_use.setVisible(in_use)

    def set_path(self, path: str) -> None:
        self._set(path, emit=False)

    def _set(self, path: str, emit: bool) -> None:
        self._path = path
        self._thumb.set_path(path)
        self._name.setText(os.path.basename(path) if path else "Nothing selected")
        self._name.setToolTip(path)
        self._clear.setVisible(bool(path))
        if emit:
            self.changed.emit(path)

    def _choose(self) -> None:
        path = pick_wallpaper(self._ctx, self, current=self._path)
        if path:
            self._set(path, emit=True)
