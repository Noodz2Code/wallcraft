"""The library's right-hand panel: preview of the selected wallpaper and everything you can do with it."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ..config import FitMode, Section
from ..library import Kind, MediaItem, norm
from . import icons, style
from .forms import EnumCombo, signals_blocked
from .widgets import ElidedLabel, ThumbLabel, button, label, separator

if TYPE_CHECKING:
    from .context import AppContext
    from .pages.library import LibraryPage


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"


class DetailsPanel(QFrame):
    def __init__(self, ctx: AppContext, page: LibraryPage) -> None:
        super().__init__()
        self._ctx = ctx
        self._page = page
        self._item: MediaItem | None = None
        self.setObjectName("card")
        self.setFixedWidth(320)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)

        self._empty = self._build_empty()
        outer.addWidget(self._empty)
        self._scroll = self._build_content()
        outer.addWidget(self._scroll)

        ctx.store.changed.connect(self._on_config)
        ctx.controller.wallpaperChanged.connect(self._refresh_monitors)
        ctx.controller.wallpaperChanged.connect(self._sync_state)
        self._refresh_monitors()
        self._on_config(Section.GENERAL)
        self.set_item(None)

    def _build_empty(self) -> QWidget:
        """Shown while nothing is selected: a quiet prompt instead of a column of disabled controls."""
        prompt = QWidget()
        prompt.setObjectName("detailsContent")
        empty = QVBoxLayout(prompt)
        empty.setContentsMargins(24, 24, 24, 24)
        empty.setSpacing(6)
        empty.addStretch(1)
        for text, kind in (("No wallpaper selected", "emptyTitle"),
                           ("Select a wallpaper to preview it. Double-click one to apply it right away.", "muted")):
            lbl = label(text, kind, wrap=True)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.addWidget(lbl)
        empty.addStretch(1)
        return prompt

    def _build_content(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("detailsContent")
        scroll.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(15, 15, 15, 15)
        lay.setSpacing(10)
        self._add_header(lay)
        self._add_apply_controls(lay)
        self._add_actions(lay)
        self._add_links(lay)
        return scroll

    def _add_header(self, lay: QVBoxLayout) -> None:
        self._preview = ThumbLabel(self._ctx, QSize(280, 158))
        lay.addWidget(self._preview)
        self._name = ElidedLabel("", "h2")
        lay.addWidget(self._name)
        tags = QHBoxLayout()
        tags.setSpacing(6)
        self._type_tag = label("", "tag")
        self._layer_tag = label("", "tag")
        self._in_use_tag = label("In use", "tagInUse")
        tags.addWidget(self._type_tag)
        tags.addWidget(self._layer_tag)
        tags.addWidget(self._in_use_tag)
        tags.addStretch(1)
        lay.addLayout(tags)
        meta = QVBoxLayout()
        meta.setSpacing(2)
        self._info = label("", "muted")
        meta.addWidget(self._info)
        self._folder = ElidedLabel("", "small", Qt.TextElideMode.ElideMiddle)
        meta.addWidget(self._folder)
        lay.addLayout(meta)

    def _add_apply_controls(self, lay: QVBoxLayout) -> None:
        lay.addSpacing(4)
        self._display_label = label("Display", "small")
        self._display = QComboBox()
        self._display.setAccessibleName("Display")
        lay.addWidget(self._display_label)
        lay.addWidget(self._display)
        lay.addWidget(label("Fit", "small"))
        self._fit = EnumCombo(FitMode)
        self._fit.setAccessibleName("Fit")
        self._fit.currentIndexChanged.connect(self._fit_changed)
        lay.addWidget(self._fit)

        self._apply = button("Set as wallpaper", primary=True)
        self._apply.clicked.connect(self._apply_clicked)
        lay.addWidget(self._apply)
        self._layer_hint = label("", "small", wrap=True)
        lay.addWidget(self._layer_hint)
        self._remove_live = button("Remove animated wallpaper")
        self._remove_live.clicked.connect(lambda: self._ctx.controller.clear_animated(self._display.currentData()))
        lay.addWidget(self._remove_live)

    def _add_actions(self, lay: QVBoxLayout) -> None:
        row = QHBoxLayout()
        self._fav = button("Favorite", icon=icons.icon("star", "text", on_fill="star"))
        self._fav.setCheckable(True)
        self._fav.toggled.connect(self._fav_toggled)
        reveal = button("Show in folder")
        reveal.clicked.connect(lambda: self._item and self._ctx.backend.reveal_in_file_manager(self._item.path))
        row.addWidget(self._fav)
        row.addWidget(reveal)
        lay.addLayout(row)

    def _add_links(self, lay: QVBoxLayout) -> None:
        lay.addSpacing(2)
        lay.addWidget(separator())
        lay.addWidget(label("Use in", "small"))
        links = QVBoxLayout()
        links.setSpacing(0)
        for text, fn in (
            ("Add to slideshow playlist", lambda: self._page.add_to_slideshow([self._item])),
            ("Use for light theme", lambda: self._page.use_for_theme(self._item, "light")),
            ("Use for dark theme", lambda: self._page.use_for_theme(self._item, "dark")),
        ):
            b = button(text, flat=True)
            b.setProperty("link", True)
            b.clicked.connect(fn)
            links.addWidget(b)
        lay.addLayout(links)
        lay.addStretch(1)
        remove = button("Remove from library", flat=True, danger=True)
        remove.clicked.connect(lambda: self._item and self._page.remove_items([self._item]))
        lay.addWidget(remove)

    def _refresh_monitors(self) -> None:
        monitors = self._ctx.controller.monitors
        current = self._display.currentData()
        with signals_blocked(self._display):
            self._display.clear()
            self._display.addItem("All displays", None)
            for mon in monitors:
                self._display.addItem(f"{mon.name} · {mon.width}×{mon.height}", mon.id)
            self._display.setCurrentIndex(max(0, self._display.findData(current)))
        multi = len(monitors) > 1
        self._display.setVisible(multi)
        self._display_label.setVisible(multi)

    def _on_config(self, section: str) -> None:
        if section in (Section.GENERAL, Section.ALL):
            with signals_blocked(self._fit):
                self._fit.select(self._ctx.store.config.general.fit)
        if section == Section.FAVORITES and self._item:
            self._sync_fav()

    def _fit_changed(self) -> None:
        self._ctx.store.config.general.fit = self._fit.member()
        self._ctx.store.mark_dirty(Section.GENERAL)

    def _sync_fav(self) -> None:
        fav = bool(self._item) and self._ctx.library.is_favorite(self._item.path)
        with signals_blocked(self._fav):
            self._fav.setChecked(fav)

    def _fav_toggled(self, checked: bool) -> None:
        if self._item:
            self._ctx.library.set_favorite(self._item.path, checked)
            self._sync_fav()

    def _apply_clicked(self) -> None:
        if self._item:
            self._ctx.controller.set_wallpaper(self._item.path, self._display.currentData())

    def _sync_state(self) -> None:
        item = self._item
        animated_active = any(self._ctx.controller.current_live.values())
        self._remove_live.setVisible(bool(item) and item.is_live and animated_active)
        self._in_use_tag.setVisible(bool(item) and norm(item.path) in self._ctx.controller.in_use)

    def set_item(self, item: MediaItem | None) -> None:
        self._item = item
        self._empty.setVisible(item is None)
        self._scroll.setVisible(item is not None)
        self._sync_state()
        if item is None:
            self._preview.set_path("")
            return
        self._scroll.verticalScrollBar().setValue(0)
        self._preview.set_path(item.path)
        self._type_tag.setText(item.tag)
        self._type_tag.setObjectName("tagAnimated" if item.is_live else "tag")
        style.repolish(self._type_tag)
        self._layer_tag.setText("Animated layer" if item.is_live else "Static layer")
        if item.is_live:
            self._apply.setText("Set as animated wallpaper")
            self._layer_hint.setText("Plays on top of your static wallpaper, which stays in place underneath.")
        else:
            self._apply.setText("Set as static wallpaper")
            self._layer_hint.setText("Your regular desktop wallpaper. Animated wallpapers play on top of it.")
        self._name.setText(item.name)
        self._name.setToolTip(item.name)
        parts = []
        if item.kind is not Kind.VIDEO:
            size = QImageReader(item.path).size()
            if size.isValid():
                parts.append(f"{size.width()}×{size.height()}")
        parts.append(human_size(item.size))
        self._info.setText(" · ".join(parts))
        self._folder.setText(os.path.dirname(item.path))
        self._folder.setToolTip(item.path)
        self._sync_fav()
