"""Punto de entrada: servidor HTTP único para frontend y API."""
import os
import sys
import threading
import time
import webbrowser
from http.server import ThreadingHTTPServer

from . import config, state
from .api.routes import Handler


def idle_watchdog():
    while True:
        time.sleep(15)
        if state.IDLE:
            continue
        if time.time() - state.LAST_ACTIVITY > state.IDLE_MINUTES * 60:
            state.IDLE = True
            print(f"[inactividad] Sin uso por {state.IDLE_MINUTES} min. Servicio detenido; "
                  "reactívalo desde la página o ejecuta iniciar.bat.", flush=True)


def open_browser(port):
    time.sleep(0.4)
    webbrowser.open(f"http://127.0.0.1:{port}")


def main():
    config.apply_dirs(config.load_cfg())
    threading.Thread(target=idle_watchdog, daemon=True).start()
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8502
    host = os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()
    if sys.stdout:
        print(f"Frontend en http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
