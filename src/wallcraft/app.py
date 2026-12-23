"""Application bootstrap."""

from __future__ import annotations

import argparse
import logging
import sys
from typing import TYPE_CHECKING

from . import APP_ID, APP_NAME, APP_USER_MODEL_ID, __version__, logs, paths

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication

    from .ui.context import AppContext

log = logging.getLogger("wallcraft")


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog=APP_ID, description=f"{APP_NAME} wallpaper manager")
    p.add_argument("--minimized", action="store_true", help="start in the system tray")
    p.add_argument("--autostart", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--debug", action="store_true", help="verbose logging")
    p.add_argument("--smoke-test", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return p.parse_args(argv)


# Qt and everything built on it is imported inside these functions, after logging is set up, so
# --version and --help are instant and an import problem in a packaged build reaches the log file.

def _create_qt_app() -> QApplication:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    if sys.platform == "win32":
        # Own taskbar identity (icon/grouping) instead of python.exe's.
        from .platform.windows import win32

        win32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    logs.install_qt_message_handler()
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(paths.resource("icon.png"))))
    return app


def _create_context() -> AppContext:
    from .controller import Controller
    from .platform import create_backend
    from .services.config_store import ConfigStore
    from .services.library_service import LibraryService
    from .services.posters import PosterService
    from .services.thumbnails import ThumbnailCache
    from .services.updater import UpdateChecker
    from .ui.context import AppContext

    store = ConfigStore(paths.config_file())
    backend = create_backend()
    library = LibraryService(store)
    return AppContext(
        store=store,
        backend=backend,
        library=library,
        thumbs=ThumbnailCache(paths.thumbnail_dir(), PosterService(paths.poster_dir())),
        controller=Controller(store, backend, library),
        updates=UpdateChecker(store),
    )


def _follow_appearance(app: QApplication, ctx: AppContext) -> None:
    """Style the app light or dark now, and again whenever the setting or the system theme changes."""
    from .config import Appearance, Section
    from .ui import style

    applied: bool | None = None

    def restyle() -> None:
        nonlocal applied
        appearance = ctx.store.config.theme.appearance
        if appearance is Appearance.SYSTEM:
            dark = ctx.backend.os_theme() == "dark"
        else:
            dark = appearance is Appearance.DARK
        if dark != applied:
            applied = dark
            style.apply_theme(app, dark)

    restyle()
    ctx.store.changed.connect(lambda section: restyle() if section.startswith(Section.THEME) else None)
    ctx.controller.osThemeChanged.connect(lambda _t: restyle())


def main(argv: list[str] | None = None) -> int:
    logs.ensure_std_streams()
    args = parse_args(sys.argv[1:] if argv is None else argv)
    paths.ensure_dirs()
    logs.setup_logging(args.debug)
    log.info("%s %s starting (Python %s, %s)", APP_NAME, __version__, sys.version.split()[0], sys.platform)

    app = _create_qt_app()

    from PySide6.QtWidgets import QSystemTrayIcon

    from .single_instance import SingleInstance
    from .ui.main_window import MainWindow
    from .ui.tray import Tray

    instance = SingleInstance(APP_ID)
    if not instance.acquire():
        log.info("Another instance is running; asked it to show its window")
        return 0

    ctx = _create_context()
    _follow_appearance(app, ctx)

    def quit_app() -> None:
        log.info("Quitting")
        app.quit()

    window = MainWindow(ctx, quit_app)
    tray = Tray(ctx, window, app.windowIcon(), quit_app) if QSystemTrayIcon.isSystemTrayAvailable() else None
    if tray is not None:
        tray.show()
    instance.activated.connect(window.show_and_raise)
    app.aboutToQuit.connect(ctx.controller.shutdown)

    ctx.library.rescan()
    ctx.controller.start()

    if args.smoke_test:
        from . import smoke

        return smoke.run(app)

    ctx.updates.start()  # first automatic check ~20 s after startup, then at most once a day
    hidden = (args.minimized or args.autostart or ctx.store.config.general.start_minimized) and tray is not None
    if not hidden:
        window.show()
    code = app.exec()
    log.info("Exited with code %s", code)
    return code
