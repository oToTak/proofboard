"""Відкрити шлях із дошки одним кліком на цьому комп'ютері (Windows).

    python pc/open.py --install      # навчити Windows і браузер посиланням boardopen:
    python pc/open.py --uninstall
    pythonw pc/open.py boardopen:C%3A%5Cтека    # так його кличе браузер

Посилання може підсунути будь-який сайт, тож нічого не запускається: тека відкривається, документ (TEXT, PDF, картинка)
відкривається, решта лише показується виділеною в Провіднику. Мережеві шляхи (\\\\сервер\\…) не чіпаємо.
"""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

SCHEME = "boardopen"
# лише те, що читають, а не виконують
DOCUMENTS = {".md", ".txt", ".log", ".csv", ".json", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp"}
LOCAL = re.compile(r"[A-Za-z]:\\[^\"*?<>|\x00-\x1f]*")


def plan(url: str) -> tuple[str, str]:
    """("folder" | "file" | "show", шлях) або ("", чому ні)."""
    scheme, _, rest = url.partition(":")
    if scheme.casefold() != SCHEME:
        return "", "не те посилання"
    path = urllib.parse.unquote(rest).replace("/", "\\").strip()
    if not LOCAL.fullmatch(path) or ":" in path[2:]:  # друга двокрапка це потік файла
        return "", "не шлях на цьому комп'ютері:\n" + path
    path = os.path.normpath(path)
    if os.path.isdir(path):
        return "folder", path.rstrip("\\") + "\\"  # без риски ShellExecute міг би запустити «тека.bat» поруч
    if not os.path.isfile(path):
        return "", "такого тут нема:\n" + path
    return ("file" if Path(path).suffix.casefold() in DOCUMENTS else "show"), path


def act(url: str) -> None:
    what, path = plan(url)
    if not what:
        ctypes.windll.user32.MessageBoxW(None, path, "Дошка", 0x40)
    elif what == "show":
        subprocess.Popen(f'explorer /select,"{path}"')  # лапок у шляху Windows не буває
    else:
        os.startfile(path)


def command() -> str:
    python = Path(sys.executable).with_name("pythonw.exe")  # без чорного вікна
    return f'"{python}" -I "{Path(__file__).resolve()}" "%1"'


def install() -> None:
    import winreg

    root = rf"Software\Classes\{SCHEME}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, root) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:шлях із дошки")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, root + r"\shell\open\command") as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command())
    print("Готово:", command())


def uninstall() -> None:
    import winreg

    root = rf"Software\Classes\{SCHEME}"
    for key in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, root + key)
        except FileNotFoundError:
            pass
    print("Прибрано.")


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    {"--install": install, "--uninstall": uninstall}.get(arg, lambda: act(arg))()
