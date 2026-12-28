"""Список «що подивитись». Його приносить збиралка поза цим репо (board.py watch), відгуки власника лишаються в базі.

Відгуки віддає board.py watch-marks: щоб той, хто радить, не радив відхиленого й знав, що зайшло.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3

MARKS = ("", "no", "liked", "disliked")


def key(title: str) -> str:
    return "".join(c for c in title.casefold() if c.isalnum())


def _get(db: sqlite3.Connection, name: str, empty):
    row = db.execute("SELECT v FROM kv WHERE k=?", (name,)).fetchone()
    return json.loads(row["v"]) if row else empty


def _set(db: sqlite3.Connection, name: str, value) -> None:
    db.execute("INSERT OR REPLACE INTO kv VALUES(?, ?)", (name, json.dumps(value, ensure_ascii=False)))


def put(db: sqlite3.Connection, items) -> str:
    """Замінює список цілим. Повертає, що не так із даними, або ''."""
    if not isinstance(items, list) or not all(isinstance(i, dict) and i.get("title") for i in items):
        return "чекаю JSON-масив об'єктів із title"
    clean = [{"title": str(i["title"])[:160], "note": str(i.get("note") or "")[:200], "date": str(i.get("date") or "")[:10]}
             for i in items[:300]]
    with db:
        _set(db, "watch", clean)
    return ""


def marks(db: sqlite3.Connection) -> dict:
    return _get(db, "watch_marks", {})


def listing(db: sqlite3.Connection) -> list[dict]:
    """Список для сторінки: кожен рядок зі своїм відгуком; оцінені лишаються, навіть коли зі списку вже випали."""
    said = marks(db)
    out = []
    for item in _get(db, "watch", []):
        k = key(item["title"])
        mine = said.pop(k, {})
        out.append({**item, "key": k, "mark": mine.get("mark", ""), "text": mine.get("text", "")})
    out += [{"title": m["title"], "note": "", "date": "", "key": k, "mark": m["mark"], "text": m["text"]} for k, m in said.items()]
    return out


def mark(db: sqlite3.Connection, k: str, verdict: str, text: str, now: dt.datetime | None = None) -> str:
    """Відгук зі сторінки; повертає рядок для людини."""
    if verdict not in MARKS:
        return "❓ Нема такої кнопки."
    with db:
        db.execute("BEGIN IMMEDIATE")
        said = marks(db)
        title = next((i["title"] for i in _get(db, "watch", []) if key(i["title"]) == k), None) or said.get(k, {}).get("title")
        if not title:
            return "❓ Цього вже нема в списку."
        text = text.strip()[:2000]
        if verdict or text:
            said[k] = {"title": title, "mark": verdict, "text": text,
                       "at": (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")}
        else:
            said.pop(k, None)
        _set(db, "watch_marks", said)
    return f"✅ {title}: записав."
