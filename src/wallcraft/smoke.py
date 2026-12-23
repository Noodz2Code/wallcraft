"""``--smoke-test``: start the packaged app briefly and verify its bundled parts load (used by CI)."""

from __future__ import annotations

import logging
import sys

log = logging.getLogger("wallcraft")

RUN_MS = 3000


def check_bundle() -> int:
    """Used by CI on the packaged exe: verify bundled Qt plugins load. 0 = OK."""
    from PySide6.QtGui import QImageReader
    from PySide6.QtMultimedia import QMediaFormat

    decoders = QMediaFormat().supportedFileFormats(QMediaFormat.ConversionMode.Decode)
    images = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
    log.info("Smoke test: %d video container formats, image formats: %s", len(decoders), sorted(images))
    if not decoders:
        log.error("Smoke test: no video decoders (multimedia plugin missing?)")
        return 3
    if not {"jpeg", "png", "gif", "webp"} <= images:
        log.error("Smoke test: image format plugins missing")
        return 4
    from .updates import tls_context

    try:
        tls_context()
    except (ImportError, OSError):
        log.exception("Smoke test: certificates for the update check are missing")
        return 7
    if getattr(sys, "frozen", False) and sys.platform == "win32":
        return _check_mpv()
    return 0


def _check_mpv() -> int:
    from .live.command import CORE_OPTIONS, EMBEDDED_OPTIONS, find_mpv, option_name, supported_options

    mpv = find_mpv()
    if not mpv:
        log.error("Smoke test: bundled mpv not found")
        return 5
    supported = supported_options(mpv)
    missing = [a for a in CORE_OPTIONS + EMBEDDED_OPTIONS if option_name(a) not in supported]
    if missing:
        log.error("Smoke test: mpv at %s doesn't accept %s", mpv, missing)
        return 6
    log.info("Smoke test: mpv OK (%s, %d options)", mpv, len(supported))
    return 0


def run(app) -> int:
    """Let the app run for a moment, check it, quit, and return the exit code."""
    from PySide6.QtCore import QTimer

    result = [0]

    def finish() -> None:
        result[0] = check_bundle()
        app.quit()

    QTimer.singleShot(RUN_MS, finish)
    app.exec()
    log.info("Smoke test finished with %s", result[0])
    return result[0]
