"""Light/dark theme on the common Linux desktops, read and changed with the desktop's own tools."""

from __future__ import annotations

import re
from pathlib import Path

from .desktop import GNOME_LIKE, Runner

GNOME_INTERFACE = "org.gnome.desktop.interface"
# Where each desktop based on gsettings keeps its GTK theme name.
GTK_THEME_SCHEMAS = {
    **{family: GNOME_INTERFACE for family in GNOME_LIKE},
    "cinnamon": "org.cinnamon.desktop.interface",
    "mate": "org.mate.interface",
}
XFCE_THEME = ["-c", "xsettings", "-p", "/Net/ThemeName"]
XFCE_WM_THEME = ["-c", "xfwm4", "-p", "/general/theme"]


def theme_dirs() -> list[Path]:
    home = Path.home()
    return [Path("/usr/share/themes"), home / ".themes", home / ".local/share/themes"]


def installed_themes() -> set[str]:
    names: set[str] = set()
    for d in theme_dirs():
        try:
            names |= {p.name for p in d.iterdir() if p.is_dir()}
        except OSError:
            continue
    return names


def is_dark_name(name: str) -> bool:
    return "dark" in name.lower()


def theme_variant(name: str, dark: bool, available: set[str]) -> str | None:
    """The light or dark sibling of a GTK theme, e.g. Mint-Y-Aqua <-> Mint-Y-Dark-Aqua."""
    if not name:
        return None
    if dark:
        if is_dark_name(name):
            return name
        parts = name.split("-")
        candidates = [f"{name}-dark", f"{name}-Dark"]
        candidates += ["-".join(parts[:i] + ["Dark"] + parts[i:]) for i in range(len(parts) - 1, 0, -1)]
        return next((c for c in candidates if c in available), None)
    if not is_dark_name(name):
        return name
    light = re.sub(r"-(dark|darker)(?=-|$)", "", name, flags=re.IGNORECASE)
    return light if light in available and light != name else None


def _gsettings_get(runner: Runner, schema: str, key: str) -> str:
    gs = runner.which("gsettings")
    if not gs:
        return ""
    return runner.run([gs, "get", schema, key], check=False).strip().strip("'")


def read_theme(runner: Runner, family: str) -> str | None:
    """"light"/"dark" from the desktop's own settings, or None if unknown."""
    try:
        if family in GNOME_LIKE and _gsettings_get(runner, GNOME_INTERFACE, "color-scheme") == "prefer-dark":
            return "dark"
        name = _theme_name(runner, family)
    except OSError:
        return None
    if name is None:
        return None
    return "dark" if is_dark_name(name) else "light"


def _theme_name(runner: Runner, family: str) -> str | None:
    """Name of the current theme (or colour scheme), None if this desktop can't tell."""
    if family in GTK_THEME_SCHEMAS:
        return _gsettings_get(runner, GTK_THEME_SCHEMAS[family], "gtk-theme")
    if family == "xfce" and (exe := runner.which("xfconf-query")):
        return runner.run([exe, *XFCE_THEME], check=False)
    if family == "kde":
        for tool in ("kreadconfig6", "kreadconfig5"):
            if exe := runner.which(tool):
                return runner.run([exe, "--group", "General", "--key", "ColorScheme"], check=False)
    return None


def write_theme(runner: Runner, family: str, dark: bool, available: set[str] | None = None) -> None:
    available = installed_themes() if available is None else available
    scheme = "prefer-dark" if dark else "default"
    gs = runner.which("gsettings")
    # libadwaita/GTK4 apps everywhere follow this key, so set it whenever gsettings exists.
    if gs:
        runner.run([gs, "set", GNOME_INTERFACE, "color-scheme", scheme], check=False)
    if family in GTK_THEME_SCHEMAS:
        _swap_gsettings_theme(runner, GTK_THEME_SCHEMAS[family], dark, available)
        if family == "cinnamon" and gs:
            runner.run([gs, "set", "org.x.apps.portal", "color-scheme", scheme], check=False)
    elif family == "xfce":
        _swap_xfce_theme(runner, XFCE_THEME, dark, available)
        _swap_xfce_theme(runner, XFCE_WM_THEME, dark, available, check=False)
    elif family == "kde":
        runner.run([runner.require("plasma-apply-colorscheme"), "BreezeDark" if dark else "BreezeLight"])
    elif not gs:
        raise OSError("Switching the theme isn't supported on this desktop.")


def _swap_xfce_theme(runner: Runner, prop: list[str], dark: bool, available: set[str], check: bool = True) -> None:
    q = runner.require("xfconf-query")
    current = runner.run([q, *prop], check=False).strip()
    target = theme_variant(current, dark, available)
    if target and target != current:
        runner.run([q, *prop, "-s", target], check=check)


def _swap_gsettings_theme(runner: Runner, schema: str, dark: bool, available: set[str]) -> None:
    current = _gsettings_get(runner, schema, "gtk-theme")
    target = theme_variant(current, dark, available)
    if target and target != current:
        runner.run([runner.which("gsettings"), "set", schema, "gtk-theme", target], check=False)
