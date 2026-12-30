import ctypes
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

IS_FROZEN = getattr(sys, "frozen", False)
BASE_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "KNIGHTDL"
    if IS_FROZEN
    else BASE_DIR
)
DATA_DIR.mkdir(parents=True, exist_ok=True)
os.chdir(BASE_DIR)
if not IS_FROZEN and str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Fix pythonw.exe / --windowed crash without creating a stray log file next to the .exe
LOG_FILE = DATA_DIR / "knightdl.log"
if sys.stdout is None or sys.stderr is None:
    _devnull = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = _devnull
    if sys.stderr is None:
        sys.stderr = _devnull

HOST = "127.0.0.1"
PORT = 8000
APP_URL = "http" + "://" + f"{HOST}:{PORT}"


def show_error_box(message: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(0, message, "KNIGHTDL Error", 0x10)
    except Exception:
        pass


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0


def open_desktop_window(url: str) -> None:
    """Open KNIGHTDL in a sleek standalone Brave/Edge/Chrome app window if available."""
    browser_paths = [
        os.path.expandvars(r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        os.path.expandvars(r"%LocalAppData%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        shutil.which("brave"),
        shutil.which("msedge"),
        shutil.which("chrome"),
    ]
    for exe in browser_paths:
        if exe and os.path.exists(exe):
            try:
                subprocess.Popen([exe, f"--app={url}"])
                return
            except Exception:
                pass
    webbrowser.open(url)


def wait_and_open() -> None:
    for _ in range(60):
        if is_port_open(HOST, PORT):
            open_desktop_window(APP_URL)
            return
        time.sleep(0.15)
    open_desktop_window(APP_URL)


def main() -> None:
    # Single-instance check: if already running, just open the window and exit
    if is_port_open(HOST, PORT):
        open_desktop_window(APP_URL)
        return

    import uvicorn
    from app import app as fastapi_app

    threading.Thread(target=wait_and_open, daemon=True).start()
    uvicorn.run(fastapi_app, host=HOST, port=PORT, log_config=None)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        err = traceback.format_exc()
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(err + "\n")
        except Exception:
            pass
        show_error_box(f"KNIGHTDL failed to start:\n\n{err[-600:]}")
        raise
