"""Dialog for adding and removing library folders."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QListWidget, QVBoxLayout, QWidget

from .widgets import button, label

if TYPE_CHECKING:
    from .context import AppContext


def ask_and_add_folder(ctx: AppContext, parent: QWidget) -> bool:
    """Let the user pick a folder and add it to the library. False if they cancelled."""
    folder = QFileDialog.getExistingDirectory(parent, "Add a folder to your library")
    if folder:
        ctx.library.add_paths([folder])
    return bool(folder)


class FoldersDialog(QDialog):
    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self.setWindowTitle("Library folders")
        self.resize(560, 380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)
        lay.addWidget(label("Library folders", "h2"))
        lay.addWidget(label("Wallcraft scans these folders (including subfolders) and picks up new files "
                            "automatically.", "muted", wrap=True))
        self._list = QListWidget()
        self._list.setObjectName("list")
        lay.addWidget(self._list, 1)
        row = QHBoxLayout()
        add = button("Add folder…")
        add.clicked.connect(self._add)
        self._remove = button("Remove", danger=True)
        self._remove.clicked.connect(self._remove_selected)
        close = button("Done", primary=True)
        close.clicked.connect(self.accept)
        row.addWidget(add)
        row.addWidget(self._remove)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self._list.currentRowChanged.connect(lambda r: self._remove.setEnabled(r >= 0))
        self._reload()

    def _reload(self) -> None:
        self._list.clear()
        self._list.addItems(self._ctx.store.config.library_folders)
        self._remove.setEnabled(False)

    def _add(self) -> None:
        if ask_and_add_folder(self._ctx, self):
            self._reload()

    def _remove_selected(self) -> None:
        item = self._list.currentItem()
        if item:
            self._ctx.library.remove_folder(item.text())
            self._reload()
