"""Сторінка дошки для власника. Слухає лише 127.0.0.1: назовні її дає `tailscale serve` (тільки своїм пристроям).

Відповідь зі сторінки це той самий рядок, що й у Telegram, тож місце правди одне: board.db.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import board

STYLE = """
:root{color-scheme:light dark}
body{font:16px/1.4 system-ui,sans-serif;max-width:640px;margin:0 auto;padding:12px}
h2{margin:24px 0 8px;font-size:15px;opacity:.6;text-transform:uppercase}
.card{border:1px solid #8884;border-radius:10px;padding:10px 12px;margin:8px 0}
.meta{opacity:.6;font-size:14px;margin:2px 0}
.dim{opacity:.55}
form{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
button,input{font:inherit;padding:8px 12px;border-radius:8px;border:1px solid #8886;background:transparent;color:inherit}
input{flex:1;min-width:120px}
.msg{white-space:pre-line;background:#8882;border-radius:8px;padding:8px 12px}
"""


def e(text) -> str:
    return html.escape(str(text))


def button(value: str, label: str) -> str:
    return f'<button name="a" value="{e(value)}">{e(label)}</button>'


def form(card, buttons: str, own: bool = False) -> str:
    field = '<input name="own" placeholder="своя відповідь" enterkeyhint="send">' if own else ""
    default = '<button name="a" value="свій" hidden></button>' if own else ""  # Enter у полі шле свою відповідь
    return f'<form method="post"><input type="hidden" name="id" value="{card["id"]}">{default}{buttons}{field}</form>'


def box(db, card, controls: str = "", dim: bool = False, note: str = "") -> str:
    meta = [f"№{card['id']}", card["kind"]]
    if card["time"]:
        meta.append(card["time"])
    if card["due"]:
        meta.append("до " + board.day(card["due"]))
    extra = "".join(f'<div class="meta">{e(x)}</div>' for x in (
        note, card["next"] and "Далі: " + card["next"], card["how"] and "Як: " + card["how"]) if x)
    return (f'<div class="card{" dim" if dim else ""}"><div class="meta">{e(" · ".join(meta))}</div>'
            f'<div>{e(card["text"])}</div>{extra}{controls}</div>')


def controls(card) -> str:
    options = json.loads(card["options"] or "[]")
    if options:
        buttons = "".join(button(str(i), f"{i}) {o}") for i, o in enumerate(options, 1))
    elif card["kind"] == "питання":
        buttons = button("так", "Так") + button("ні", "Ні")
    else:
        buttons = button("готово", "Готово")
    buttons += button("пізніше завтра", "Завтра") + button("відмова", "Не буду")
    return form(card, buttons, own=True)


def page(db, today: dt.date, message: str = "") -> str:
    ready, blocked = board.split_open(db, today)
    out = [f"<h1>Чекає на тебе: {len(ready)}</h1>"]
    if message:
        out.append(f'<p class="msg">{e(message)}</p>')
    last = None
    for card in ready:
        if card["project"] != last:
            last = card["project"]
            out.append(f"<h2>{e(last)}</h2>")
        out.append(box(db, card, controls(card)))
    if blocked:
        out.append("<h2>Спершу інше</h2>")
        out += [box(db, c, dim=True, note="Після №" + ", №".join(str(w["id"]) for w in waits)) for c, waits in blocked]
    dated = [c for c in db.execute("SELECT * FROM cards WHERE state='open' AND since > ? ORDER BY since, id",
                                   (today.isoformat(),)) if c["since"][:1].isdigit()]
    if dated:
        out.append("<h2>Згодом</h2>")
        out += [box(db, c, dim=True, note="Не раніше " + board.day(c["since"])) for c in dated]
    closed = db.execute("SELECT c.* FROM cards c JOIN (SELECT card, max(id) AS last FROM events WHERE undone=0"
                        " GROUP BY card) x ON x.card = c.id WHERE c.state NOT IN ('open', 'removed')"
                        " ORDER BY x.last DESC LIMIT 15").fetchall()
    if closed:
        out.append("<h2>Ти відповів</h2>")
        out += [box(db, c, form(c, button("назад", "Назад")), dim=True,
                    note=c["answer"] + (f" (до {board.day(c['until'])})" if c["until"] else "")) for c in closed]
    return ('<!doctype html><html lang="uk"><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><title>Дошка</title>'
            f"<style>{STYLE}</style><body>{''.join(out)}</body></html>")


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

        def do_GET(self):
            if not self.allowed():
                return
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            db = board.connect(home / "board.db")
            try:
                body = page(db, dt.date.today(), query.get("m", [""])[0][:500]).encode("utf-8")
            finally:
                db.close()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.allowed():
                return
            origin = self.headers.get("Origin")  # чужа сторінка не відповість замість власника
            if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send_error(403)
            size = min(int(self.headers.get("Content-Length") or 0), 10000)
            data = dict(urllib.parse.parse_qsl(self.rfile.read(size).decode("utf-8", "replace")))
            db = board.connect(home / "board.db")
            try:
                result = answer(db, data, dt.date.today())
            finally:
                db.close()
            self.send_response(303)
            self.send_header("Location", "./?" + urllib.parse.urlencode({"m": result}))
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    return Handler


def serve(home: Path, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), handler(home))
