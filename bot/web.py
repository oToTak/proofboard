"""Сторінка дошки для власника: карта з core/. Слухає лише 127.0.0.1: назовні її дає `tailscale serve` (тільки своїм пристроям).

Відповідь зі сторінки це той самий рядок, що й у Telegram, тож місце правди одне: board.db. Дані для карти: adapter.py.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import adapter
import board

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"
FILES = {"/": (HERE / "page.html", "text/html"), "/map.js": (CORE / "map.js", "text/javascript"),
         "/board.js": (CORE / "board.js", "text/javascript"), "/board.css": (CORE / "board.css", "text/css")}


def answer(db, data: dict, today: dt.date) -> str:
    n, action, own = data.get("id", ""), data.get("a", ""), " ".join(data.get("own", "").split())
    if action == "свій":
        action = f"свій: {own}"
    elif own and action != "назад":
        action = f"{action} {own}"  # примітка до кнопки
    return board.reply(db, f"{int(n)} {action}", today) if n.isdigit() else ""


def handler(home: Path):
    class Handler(BaseHTTPRequestHandler):
        def allowed(self) -> bool:
            # Заголовок ставить tailscale serve для своїх; через публічний Funnel його нема, тож сторінка зачинена.
            if self.headers.get("Tailscale-User-Login"):
                return True
            self.send_error(403)
            return False

        def give(self, body: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def give_json(self, value) -> None:
            self.give(json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json")

        def do_GET(self):
            if not self.allowed():
                return
            path = urllib.parse.urlsplit(self.path).path
            if path in FILES:
                file, kind = FILES[path]
                return self.give(file.read_bytes(), kind)
            if path != "/board.json":
                return self.send_error(404)
            db = board.connect(home / "board.db")
            try:
                shown = adapter.page(db, dt.date.today())
            finally:
                db.close()
            self.give_json(shown)

        def do_POST(self):
            # тіло читаємо навіть перед відмовою: з непрочитаним Windows рве з'єднання, і відповідь 403 губиться
            body = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10000))
            if not self.allowed():
                return
            origin = self.headers.get("Origin")  # чужа сторінка не відповість замість власника
            if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send_error(403)
            data = dict(urllib.parse.parse_qsl(body.decode("utf-8", "replace")))
            db = board.connect(home / "board.db")
            try:
                said = answer(db, data, dt.date.today())
                shown = adapter.page(db, dt.date.today())
            finally:
                db.close()
            self.give_json({"said": said, "ok": bool(said) and not said.startswith("❓"), "page": shown})

        def log_message(self, *args):
            pass

    return Handler


def serve(home: Path, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), handler(home))
