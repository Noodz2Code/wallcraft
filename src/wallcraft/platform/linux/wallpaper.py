"""Static wallpaper on the common Linux desktops.

Every desktop environment stores its wallpaper differently, so each gets a small function that
drives the desktop's own tool (gsettings, xfconf-query, Plasma's scripting interface, swaymsg…).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from ...config import FitMode
from .desktop import GNOME_LIKE, Runner

GNOME_OPTIONS = {FitMode.FILL: "zoom", FitMode.FIT: "scaled", FitMode.STRETCH: "stretched",
                 FitMode.CENTER: "centered", FitMode.TILE: "wallpaper", FitMode.SPAN: "spanned"}
XFCE_STYLES = {FitMode.CENTER: 1, FitMode.TILE: 2, FitMode.STRETCH: 3, FitMode.FIT: 4, FitMode.FILL: 5,
               FitMode.SPAN: 6}
KDE_FILL = {FitMode.STRETCH: 0, FitMode.FIT: 1, FitMode.FILL: 2, FitMode.TILE: 3, FitMode.CENTER: 6,
            FitMode.SPAN: 2}
LXQT_MODES = {FitMode.STRETCH: "stretch", FitMode.FIT: "fit", FitMode.FILL: "zoom", FitMode.CENTER: "center",
              FitMode.TILE: "tile", FitMode.SPAN: "zoom"}
SWAY_MODES = {FitMode.STRETCH: "stretch", FitMode.FIT: "fit", FitMode.FILL: "fill", FitMode.CENTER: "center",
              FitMode.TILE: "tile", FitMode.SPAN: "fill"}
FEH_MODES = {FitMode.STRETCH: "--bg-scale", FitMode.FIT: "--bg-max", FitMode.FILL: "--bg-fill",
             FitMode.CENTER: "--bg-center", FitMode.TILE: "--bg-tile", FitMode.SPAN: "--bg-fill"}


def set_wallpaper(runner: Runner, family: str, path: str, fit: FitMode, monitor: str | None,
                  all_monitors: Iterable[str] = (), plasma_script: Callable[[str], None] | None = None) -> None:
    """Set the static wallpaper. ``monitor`` is a connector name (eDP-1) or None for all."""
    if family in GNOME_LIKE:
        _set_gnome(runner, path, fit)
    elif family == "cinnamon":
        _set_gsettings(runner, "org.cinnamon.desktop.background", "picture-uri", _uri(path), fit)
    elif family == "mate":
        _set_gsettings(runner, "org.mate.background", "picture-filename", path, fit)
    elif family == "xfce":
        _set_xfce(runner, path, fit, monitor, all_monitors)
    elif family == "kde":
        (plasma_script or _plasma_script)(_kde_script(path, fit))
    elif family == "lxqt":
        exe = runner.require("pcmanfm-qt")
        runner.run([exe, f"--set-wallpaper={path}", f"--wallpaper-mode={LXQT_MODES[fit]}"])
    elif family == "sway":
        runner.run([runner.require("swaymsg"), "output", monitor or "*", "bg", path, SWAY_MODES[fit]])
    elif family == "hyprland":
        exe = runner.require("hyprctl")
        runner.run([exe, "hyprpaper", "preload", path])
        runner.run([exe, "hyprpaper", "wallpaper", f"{monitor or ''},{path}"])
    elif feh := runner.which("feh"):
        runner.run([feh, FEH_MODES[fit], path])
    else:
        raise OSError("Wallcraft doesn't know how to set the wallpaper on this desktop yet "
                      f"(XDG_CURRENT_DESKTOP={os.environ.get('XDG_CURRENT_DESKTOP', 'unset')}). "
                      "Installing 'feh' works on most X11 window managers.")


def _uri(path: str) -> str:
    return Path(path).resolve().as_uri()


def _set_gnome(runner: Runner, path: str, fit: FitMode) -> None:
    schema = "org.gnome.desktop.background"
    gs = runner.require("gsettings")
    runner.run([gs, "set", schema, "picture-uri", _uri(path)])
    runner.run([gs, "set", schema, "picture-uri-dark", _uri(path)], check=False)  # GNOME 42+
    runner.run([gs, "set", schema, "picture-options", GNOME_OPTIONS[fit]])


def _set_gsettings(runner: Runner, schema: str, key: str, value: str, fit: FitMode) -> None:
    gs = runner.require("gsettings")
    runner.run([gs, "set", schema, key, value])
    runner.run([gs, "set", schema, "picture-options", GNOME_OPTIONS[fit]])


def _set_xfce(runner: Runner, path: str, fit: FitMode, monitor: str | None, all_monitors: Iterable[str]) -> None:
    q = runner.require("xfconf-query")
    props = runner.run([q, "-c", "xfce4-desktop", "-l"], check=False).split()
    existing = sorted({m.group(1) for p in props if (m := re.match(r"/backdrop/screen0/(monitor[^/]+)/", p))})
    if monitor:
        monitors = [f"monitor{monitor}"]
    else:
        monitors = sorted(set(existing) | {f"monitor{m}" for m in all_monitors})
    try:
        count = int(runner.run([q, "-c", "xfwm4", "-p", "/general/workspace_count"], check=False).strip() or 4)
    except ValueError:
        count = 4
    for mon in monitors:
        workspaces = {f"workspace{i}" for i in range(max(1, count))}
        workspaces |= {m.group(1) for p in props if (m := re.match(rf"/backdrop/screen0/{re.escape(mon)}/(workspace\d+)/", p))}
        for ws in sorted(workspaces):
            base = f"/backdrop/screen0/{mon}/{ws}"
            runner.run([q, "-c", "xfce4-desktop", "-p", f"{base}/last-image", "-n", "-t", "string", "-s", path])
            runner.run([q, "-c", "xfce4-desktop", "-p", f"{base}/image-style", "-n", "-t", "int",
                        "-s", str(XFCE_STYLES[fit])])


def _kde_script(path: str, fit: FitMode) -> str:
    uri = json.dumps(_uri(path))
    return (
        "var all = desktops();\n"
        "for (var i = 0; i < all.length; i++) {\n"
        "  var d = all[i];\n"
        '  d.wallpaperPlugin = "org.kde.image";\n'
        '  d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];\n'
        f'  d.writeConfig("Image", {uri});\n'
        f'  d.writeConfig("FillMode", {KDE_FILL[fit]});\n'
        "}\n"
    )


def _plasma_script(script: str) -> None:
    from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

    iface = QDBusInterface("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell",
                           QDBusConnection.sessionBus())
    reply = iface.call("evaluateScript", script)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        raise OSError(f"Plasma refused the wallpaper change: {reply.errorMessage()}")
