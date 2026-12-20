import os
import subprocess
import sys
import threading
import time
import pystray
import webview
from PIL import Image, ImageDraw

SERVER_PROC = None


def _create_icon():
    img = Image.new("RGB", (64, 64), color="#f95700")
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, 48, 48], fill="#0f0f0f")
    d.rectangle([24, 24, 40, 40], fill="#ffffff")
    return img


def _start_server():
    global SERVER_PROC
    if SERVER_PROC is None or SERVER_PROC.poll() is not None:
        SERVER_PROC = subprocess.Popen(
            [sys.executable, "server.py"],
            cwd=os.path.dirname(os.path.abspath(__file__)),
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )


def _open_window():
    webview.create_window(
        "Kraft. — Gmail Agent",
        "http://127.0.0.1:5000",
        width=1280,
        height=820,
        min_size=(960, 640),
    )
    webview.start()


def _quit(icon, item):
    global SERVER_PROC
    if SERVER_PROC and SERVER_PROC.poll() is None:
        SERVER_PROC.terminate()
    icon.stop()
    os._exit(0)


if __name__ == "__main__":
    _start_server()
    time.sleep(2)
    menu = pystray.Menu(
        pystray.MenuItem("Open Kraft Dashboard", lambda icon, item: _open_window(), default=True),
        pystray.MenuItem("Quit", _quit),
    )
    tray = pystray.Icon("KraftGmailAgent", _create_icon(), "Kraft. Gmail Agent", menu)
    threading.Thread(target=tray.run, daemon=True).start()
    _open_window()