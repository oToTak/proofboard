"""Сторінка дошки для власника: карта з core/. Слухає лише 127.0.0.1: назовні її дає `tailscale serve` (тільки своїм пристроям).

Відповідь зі сторінки це той самий рядок, що й у Telegram, тож місце правди одне: board.db. Дані для карти: adapter.py.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import adapter
import board
import entry
import watch

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / "core"
FILES = {"/": (HERE / "page.html", "text/html"), "/map.js": (CORE / "map.js", "text/javascript"),
         "/board.js": (CORE / "board.js", "text/javascript"), "/board.css": (CORE / "board.css", "text/css")}


LIMIT = 200_000  # байтів у відповіді: українська літера в формі це 6


def answer(db, data: dict, today: dt.date) -> str:
    n, action = data.get("id", ""), data.get("a", "")
    own = "\n".join(line.rstrip() for line in data.get("own", "").splitlines()).strip("\n")
    if action == "свій":
        action = f"свій: {own}"
    elif own and action != "назад":
        action = f"{action} {own}"  # примітка до кнопки
    if not n.isdigit():
        return ""
    with db:  # не через reply: там рядок із числом на початку вже відповідь на іншу картку
        return board.answer_line(db, int(n), action, today)


def task(db, project: str, text: str, allow: str = "") -> str:
    """Задача з поля на сторінці в проєкт зі списку."""
    text = board.lines(text)[:4000]
    if project not in board.projects(db):
        return "❓ Нема такого проєкту: вибери зі списку."
    if not text:
        return "❓ Напиши саму задачу."
    n = board.add_task(db, project, text, "автор" if allow else "")
    entry.ask(db, board.TASK, project)  # збиралка чекає на запити, тож дізнається про задачу одразу
    return f"✅ Записав: №{n} у «{project}»."


def launch(db, project: str, text: str) -> str:
    """«Запустити» на площі проєкту: сесія, що веде його задачі, з корективами з поля (можна порожнім)."""
    if project not in board.projects(db):
        return "❓ Нема такого проєкту: вибери зі списку."
    return entry.launch(db, project, board.lines(text)[:4000])


def shown(db) -> dict:
    # "collector": збиралка хоч раз озивалась, тож є кому виконати «Оновити»
    return {**adapter.page(db, dt.date.today()), "projects": board.projects(db),
            "collector": bool(entry.hosts(db)), "refreshed": entry.last_refresh(db),
            "health": entry.last_health(db), "watch": watch.listing(db), "presence": entry.status(db), "missed": board.missed(db), "built": board.built(db),
            "light": entry.last_light(db)}


def label(home: Path) -> str:
    """Напис кнопки входу з config.json; нема файла чи ключа: кнопки нема."""
    try:
        return json.loads((home / "config.json").read_text(encoding="utf-8")).get("entry", "")
    except (OSError, ValueError):
        return ""


def version() -> str:
    """Відбиток коду сторінки: відкрита вкладка зі старим кодом по ньому перезавантажиться."""
    return hashlib.sha256(b"".join(file.read_bytes() for file, _ in FILES.values())).hexdigest()[:12]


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
                page = shown(db)
            finally:
                db.close()
            self.give_json({**page, "entry": label(home), "version": version()})

        def do_POST(self):
            # тіло читаємо навіть перед відмовою: з непрочитаним Windows рве з'єднання, і відповідь 403 губиться
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(length, LIMIT))
            if not self.allowed():
                return
            if length > LIMIT:  # обрізаної відповіді не зберігаємо
                return self.send_error(413)
            origin = self.headers.get("Origin")  # чужа сторінка не відповість замість власника
            if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send_error(403)
            data = dict(urllib.parse.parse_qsl(body.decode("utf-8", "replace")))
            db = board.connect(home / "board.db")
            more = {}
            try:
                name = label(home)
                if data.get("a") == "refresh":
                    more["ask"], said = entry.refresh(db)
                elif data.get("a") == "entry":  # та сама кнопка, що й у боті
                    said = entry.press(db, name, dt.datetime.now(dt.timezone.utc)) if name else ""
                elif data.get("a") == "watch":
                    said = watch.mark(db, data.get("id", ""), data.get("mark", ""), data.get("own", ""))
                elif data.get("a") == "task":
                    said = task(db, data.get("id", ""), data.get("own", ""), data.get("allow", ""))
                elif data.get("a") == "edit" and data.get("id", "").isdigit():
                    said = board.edit_task(db, int(data["id"]), data.get("own", ""))
                elif data.get("a") in ("allow", "disallow") and data.get("id", "").isdigit():
                    said = board.allow_task(db, int(data["id"]), "автор" if data["a"] == "allow" else "")
                elif data.get("a") == "launch":
                    said = launch(db, data.get("id", ""), data.get("own", ""))
                else:
                    said = answer(db, data, dt.date.today())
                page = shown(db)
            finally:
                db.close()
            self.give_json({"said": said, "ok": bool(said) and not said.startswith("❓"), "page": {**page, "entry": name, "version": version()}, **more})

        def log_message(self, *args):
            pass

    return Handler


def serve(home: Path, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), handler(home))
