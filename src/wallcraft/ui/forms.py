"""Helpers for pages that load settings into input widgets and save them back."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from enum import Enum
from typing import Generic, TypeVar

from PySide6.QtCore import QObject, QSignalBlocker
from PySide6.QtWidgets import QComboBox, QWidget

E = TypeVar("E", bound=Enum)


@contextmanager
def signals_blocked(*objects: QObject) -> Iterator[None]:
    """Change widgets from code without triggering the handlers meant for the user's edits."""
    blockers = [QSignalBlocker(o) for o in objects]
    try:
        yield
    finally:
        for blocker in blockers:
            blocker.unblock()


class EnumCombo(QComboBox, Generic[E]):
    """Drop-down with one entry per member of an enum that has a ``label``.

    The members are kept here rather than as item data: Qt stores a ``str``-based enum as a plain
    string, so ``currentData()`` would return "fill" instead of ``FitMode.FILL``, which breaks
    ``is`` checks and properties such as ``label``.
    """

    def __init__(self, enum: type[E], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._members: list[E] = list(enum)
        self.addItems([m.label for m in self._members])

    def member(self) -> E:
        return self._members[self.currentIndex()]

    def select(self, member: E) -> None:
        self.setCurrentIndex(self._members.index(member))
