"""Locate an installed draw.io desktop executable without changing PATH."""
import os
import sys
from pathlib import Path
from shutil import which


def _windows_candidates():
    import winreg

    # The desktop installer registers its icon even for custom installation drives.
    # Read only draw.io's entry. Never execute a registry command or an uninstaller.
    key = (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
           r"\27a75bf3-be48-5c35-934f-8491cf108abe")
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as entry:
                    if winreg.QueryValueEx(entry, "Publisher")[0] != "JGraph":
                        continue
                    raw = winreg.QueryValueEx(entry, "DisplayIcon")[0]
                icon = Path(os.path.expandvars(str(raw).removesuffix(",0").strip('"')))
                if icon.is_absolute() and icon.drive.endswith(":") and icon.name.lower() == "draw.io.exe":
                    yield icon
            except OSError:
                continue

    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            directory = Path(base) / "Programs" if var == "LOCALAPPDATA" else Path(base)
            yield directory / "draw.io" / "draw.io.exe"


def find_desktop():
    """Return the resolved executable, or None for the offline fallback."""
    names = ("draw.io.exe", "drawio.exe") if os.name == "nt" else ("drawio", "draw.io")
    for name in names:
        path = which(name)
        if path:
            return path
    if os.name == "nt":
        for path in _windows_candidates():
            try:
                is_file = path.is_file()
            except OSError:
                # The installer may point to a location this process cannot inspect.
                continue
            if is_file:
                return str(path)
    elif sys.platform == "darwin":
        for name in names:
            path = Path("/Applications/draw.io.app/Contents/MacOS") / name
            if path.is_file():
                return str(path)
    return None
