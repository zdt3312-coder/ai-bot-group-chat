#!/usr/bin/env python3
"""Entry point: python3 main.py  (zero dependencies, Python 3.9+)

When packaged as a Windows .exe (PyInstaller), double-clicking starts the
server on 127.0.0.1 and opens the browser automatically.
"""
import os
import socket
import sys


def _free_port(start=8000):
    for port in range(start, start + 50):
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return start


if getattr(sys, "frozen", False):  # running as .exe
    os.environ.setdefault("HOST", "127.0.0.1")
    os.environ.setdefault("OPEN_BROWSER", "1")
    if "PORT" not in os.environ:
        os.environ["PORT"] = str(_free_port())

from app.main import main

if __name__ == "__main__":
    main()
