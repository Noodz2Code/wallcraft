"""Start-with-Windows via the per-user Run registry key (no admin rights needed)."""

from __future__ import annotations

import os
import sys
import winreg

from ... import APP_NAME
from ..launch import launch_args

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def launch_command() -> str:
    exe = sys.executable
    # Running from source: prefer pythonw.exe so no console window appears.
    pythonw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if not getattr(sys, "frozen", False) and os.path.exists(pythonw):
        exe = pythonw
    program, *args = launch_args(exe)
    return " ".join([f'"{program}"', *args])


def is_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(value)
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, launch_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
