"""Library page: browse, search, preview and apply wallpapers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...config import Section
from ...library import MediaItem, norm
from .. import icons
from ..details_panel import DetailsPanel
from ..folders_dialog import FoldersDialog, ask_and_add_folder
from ..library_model import GridView, ItemRole, LibraryFilter, LibraryModel, ThumbDelegate
from ..picker import media_file_filter
from ..widgets import button, label

if TYPE_CHECKING:
    from ..context import AppContext


class LibraryPage(QWidget):
    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self.setObjectName("page")
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(14)

        root.addLayout(self._build_header())
        root.addLayout(self._build_filter_bar())
        root.addLayout(self._build_body(), 1)

        self._search.textChanged.connect(self._proxy.set_text)
        self._tabs.buttonClicked.connect(lambda _b: self._tab_changed())
        self._favorites.toggled.connect(self._proxy.set_favorites_only)
        ctx.library.changed.connect(self._update_counts)
        self._proxy.modelReset.connect(self._update_counts)
        self._proxy.rowsInserted.connect(self._update_counts)
        self._proxy.rowsRemoved.connect(self._update_counts)
        self._proxy.layoutChanged.connect(self._update_counts)
        ctx.library.scanningChanged.connect(lambda _s: self._update_counts())
        self._update_counts()

    def _build_header(self) -> QHBoxLayout:
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Library", "h1"))
        titles.addWidget(label("Static wallpapers are your regular desktop wallpaper. Animated ones play on top "
                               "of it. Double-click to apply.", "muted", wrap=True))
        head.addLayout(titles, 1)
        head.addSpacing(16)
        add_folder = button("Add folder…", primary=True)
        add_folder.clicked.connect(self._add_folder)
        add_files = button("Add files…")
        add_files.clicked.connect(self._add_files)
        refresh = button("Refresh", icon=icons.icon("refresh"),
                         tooltip="Rescan your folders and re-apply every wallpaper (F5)")
        refresh.clicked.connect(self._ctx.refresh_all)
        folders = button("Folders…")
        folders.clicked.connect(lambda: FoldersDialog(self._ctx, self).exec())
        for b in (refresh, folders, add_files, add_folder):
            head.addWidget(b, 0, Qt.AlignmentFlag.AlignBottom)
        return head

    def _build_filter_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(10)
        bar.addWidget(self._build_tabs())
        self._favorites = button("Favorites", icon=icons.icon("star", "text", on_fill="star"))
        self._favorites.setCheckable(True)
        bar.addWidget(self._favorites)
        bar.addSpacing(6)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search by name or folder")
        self._search.setAccessibleName("Search wallpapers")
        self._search.setClearButtonEnabled(True)
        self._search.setMinimumWidth(200)
        self._search.setMaximumWidth(320)
        bar.addWidget(self._search)
        bar.addStretch(1)
        self._count = label("", "muted")
        bar.addWidget(self._count)
        return bar

    def _build_tabs(self) -> QFrame:
        segmented = QFrame()
        segmented.setObjectName("segmented")
        seg = QHBoxLayout(segmented)
        seg.setContentsMargins(3, 3, 3, 3)
        seg.setSpacing(2)
        self._tabs = QButtonGroup(self)
        self._tab_buttons: dict[str, QPushButton] = {}
        for key in ("static", "animated"):
            b = QPushButton()
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self._tabs.addButton(b)
            self._tab_buttons[key] = b
            seg.addWidget(b)
        self._tab_buttons["static"].setChecked(True)
        self._shown_tab = "static"
        return segmented

    def _build_body(self) -> QHBoxLayout:
        body = QHBoxLayout()
        body.setSpacing(16)
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_grid())
        self._placeholder = self._empty_state()
        self._stack.addWidget(self._placeholder)
        body.addWidget(self._stack, 1)
        self._details = DetailsPanel(self._ctx, self)
        body.addWidget(self._details)
        return body

    def _build_grid(self) -> GridView:
        self._model = LibraryModel(self._ctx, self)
        self._proxy = LibraryFilter(self._ctx, self, kind="static")
        self._proxy.setSourceModel(self._model)
        self._grid = GridView(ThumbDelegate(self._ctx, self))
        self._grid.setModel(self._proxy)
        self._grid.setSelectionMode(GridView.SelectionMode.ExtendedSelection)
        self._grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._grid.customContextMenuRequested.connect(self._context_menu)
        self._grid.doubleClicked.connect(self._apply_index)
        self._grid.selectionModel().currentChanged.connect(lambda cur, _prev: self._details.set_item(
            cur.data(ItemRole) if cur.isValid() else None))
        return self._grid

    @property
    def tab(self) -> str:
        return "animated" if self._tab_buttons["animated"].isChecked() else "static"

    def show_tab(self, key: str) -> None:
        self._tab_buttons[key].setChecked(True)
        self._tab_changed()

    def _tab_changed(self) -> None:
        if self.tab == self._shown_tab:
            return
        self._shown_tab = self.tab
        self._proxy.set_kind(self.tab)
        # clear() also drops the current index; clearSelection() alone would leave it set, and
        # clicking that same tile again wouldn't emit currentChanged or fill the details panel.
        self._grid.selectionModel().clear()
        self._details.set_item(None)
        self._update_counts()

    def _empty_state(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch(1)
        self._empty_title = label("", "h2")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._empty_title)
        self._empty_text = label("", "muted", wrap=True)
        self._empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_text.setMaximumWidth(440)
        # Centre with stretches: an alignment flag would size the wrapped label to its minimum width.
        text_row = QHBoxLayout()
        text_row.addStretch(1)
        text_row.addWidget(self._empty_text, 100)
        text_row.addStretch(1)
        lay.addLayout(text_row)
        self._empty_button = button("", primary=True)
        self._empty_button.clicked.connect(lambda: self._empty_action())
        self._empty_action = self._add_folder
        lay.addSpacing(8)
        lay.addWidget(self._empty_button, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(2)
        return w

    def _set_empty(self, title: str, text: str, action_text: str, action) -> None:
        self._empty_title.setText(title)
        self._empty_text.setText(text)
        self._empty_button.setText(action_text)
        self._empty_action = action

    def _show_all(self) -> None:
        self._search.clear()
        self._favorites.setChecked(False)

    def _update_counts(self) -> None:
        items = self._ctx.library.items
        n_animated = sum(1 for i in items if i.is_live)
        counts = {"static": len(items) - n_animated, "animated": n_animated}
        self._tab_buttons["static"].setText(f"Static  {counts['static']}")
        self._tab_buttons["animated"].setText(f"Animated  {counts['animated']}")
        total = counts[self.tab]
        shown = self._proxy.rowCount()
        noun = "static wallpapers" if self.tab == "static" else "animated wallpapers"
        if self._ctx.library.scanning:
            text = "Scanning…"
        elif shown == total:
            text = f"{total} {noun}"
        else:
            text = f"{shown} of {total} {noun}"
        self._count.setText(text)
        nothing_here = total == 0 and not self._ctx.library.scanning
        filtered_out = total > 0 and shown == 0
        if nothing_here:
            self._explain_nothing_here(library_empty=not items)
        elif filtered_out:
            self._explain_filtered_out(noun)
        self._stack.setCurrentWidget(self._placeholder if nothing_here or filtered_out else self._grid)

    def _explain_nothing_here(self, library_empty: bool) -> None:
        if library_empty:
            title, text = "Start your collection", (
                "Add a folder of images or videos. You can also drag and drop files and "
                "folders anywhere in this window.")
        elif self.tab == "animated":
            title, text = "No animated wallpapers yet", (
                "Add videos (MP4, WebM, MKV, MOV…) or animated images (GIF, animated "
                "WebP). They play on top of your static wallpaper.")
        else:
            title, text = "No static wallpapers yet", (
                "Add images (JPG, PNG, WebP, BMP…). The static wallpaper stays "
                "underneath any animated one.")
        self._set_empty(title, text, "Add a folder…", self._add_folder)

    def _explain_filtered_out(self, noun: str) -> None:
        query = self._search.text().strip()
        if query:
            among = " among your favorites." if self._favorites.isChecked() else "."
            self._set_empty("No matches", f"No {noun} match “{query}”{among}", "Clear search", self._show_all)
        else:
            self._set_empty("No favorites here yet",
                            f"Select one of your {noun} and choose Favorite to keep it close at hand.",
                            "Show all", self._show_all)

    # Actions ------------------------------------------------------------------ #
    def _add_folder(self) -> None:
        ask_and_add_folder(self._ctx, self)

    def _add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Add wallpapers", "", media_file_filter())
        if files:
            self._ctx.library.add_paths(files)

    def _apply_index(self, index) -> None:
        item = index.data(ItemRole)
        if item:
            self._ctx.controller.set_wallpaper(item.path)

    def _selected_items(self) -> list[MediaItem]:
        return [i.data(ItemRole) for i in self._grid.selectionModel().selectedIndexes() if i.data(ItemRole)]

    def add_to_slideshow(self, items: list[MediaItem | None]) -> None:
        cfg = self._ctx.store.config
        existing = {norm(p) for p in cfg.slideshow.items}
        added = 0
        for item in items:
            if item and norm(item.path) not in existing:
                cfg.slideshow.items.append(item.path)
                existing.add(norm(item.path))
                added += 1
        if added:
            cfg.slideshow.use_library = False
            self._ctx.store.mark_dirty(Section.SLIDESHOW)
        self._ctx.controller.message.emit(f"Added {added} to the slideshow playlist.")

    def use_for_theme(self, item: MediaItem | None, theme: str) -> None:
        if not item:
            return
        th = self._ctx.store.config.theme
        if theme == "light":
            th.light_wallpaper = item.path
        else:
            th.dark_wallpaper = item.path
        self._ctx.store.mark_dirty(Section.THEME)
        self._ctx.controller.message.emit(f"“{item.name}” will be used with the {theme} theme.")

    def remove_items(self, items: list[MediaItem]) -> None:
        self._ctx.library.remove_items([i.path for i in items if i])
        self._details.set_item(None)

    def _context_menu(self, pos: QPoint) -> None:
        index = self._grid.indexAt(pos)
        if not index.isValid():
            return
        item: MediaItem = index.data(ItemRole)
        selected = self._selected_items() or [item]
        menu = QMenu(self)
        noun = "animated" if item.is_live else "static"
        menu.addAction(f"Set as {noun} wallpaper", lambda: self._ctx.controller.set_wallpaper(item.path))
        monitors = self._ctx.controller.monitors
        if len(monitors) > 1:
            sub = menu.addMenu("Set on display")
            for mon in monitors:
                sub.addAction(mon.name, lambda m=mon.id: self._ctx.controller.set_wallpaper(item.path, m))
        if item.is_live and any(self._ctx.controller.current_live.values()):
            menu.addAction("Remove animated wallpaper", self._ctx.controller.clear_animated)
        menu.addSeparator()
        fav = self._ctx.library.is_favorite(item.path)
        act = QAction("Remove from favorites" if fav else "Add to favorites", menu)
        act.triggered.connect(lambda: self._ctx.library.set_favorite(item.path, not fav))
        menu.addAction(act)
        menu.addAction(f"Add to slideshow playlist ({len(selected)})" if len(selected) > 1
                       else "Add to slideshow playlist", lambda: self.add_to_slideshow(selected))
        menu.addAction("Use for light theme", lambda: self.use_for_theme(item, "light"))
        menu.addAction("Use for dark theme", lambda: self.use_for_theme(item, "dark"))
        menu.addSeparator()
        menu.addAction("Show in folder", lambda: self._ctx.backend.reveal_in_file_manager(item.path))
        menu.addAction("Remove from library", lambda: self.remove_items(selected))
        menu.exec(self._grid.viewport().mapToGlobal(pos))
