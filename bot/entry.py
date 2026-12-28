"""Вхід із телефона: кнопка в чаті й «+ текст».

Бот лише зберігає запити й показує, хто живий. Забирає їх і щось запускає інша програма командами board.py:
asks, alive, take, said. Вмикається ключем "entry" (напис на кнопці) в config.json; без нього нічого з цього нема.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time

FRESH = 90  # с: стільки віримо останній мітці
AGAIN = 300  # с: стільки незабраний запит на запуск не дублюється
HOSTS = {"pc": "комп", "london": "Лондон"}


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _age(at: str, now: dt.datetime) -> float:
    return (now - dt.datetime.fromisoformat(at)).total_seconds()


def ago(at: str, now: dt.datetime) -> str:
    s = max(int(_age(at, now)), 0)
    if s < 120:
        return f"{s} с тому"
    if s < 7200:
        return f"{s // 60} хв тому"
    return f"{s // 3600} год тому" if s < 172800 else f"{s // 86400} дн. тому"


def hosts(db: sqlite3.Connection) -> dict:
    row = db.execute("SELECT v FROM kv WHERE k='alive'").fetchone()
    return json.loads(row["v"]) if row else {}


def alive(db: sqlite3.Connection, host: str, presence: bool, now: dt.datetime | None = None) -> dict:
    """Мітка «скрипт на host живий» і чи є там зараз той, кого кличе кнопка. Повертає мітки всіх."""
    at = (now or _now()).isoformat(timespec="seconds")
    with db:
        db.execute("BEGIN IMMEDIATE")  # комп і сервер пишуть незалежно
        seen = hosts(db)
        mark = {"at": at, "presence": presence}
        if last := (at if presence else seen.get(host, {}).get("seen")):
            mark["seen"] = last
        seen[host] = mark
        db.execute("INSERT OR REPLACE INTO kv VALUES('alive', ?)", (json.dumps(seen),))
    return seen


def ask(db: sqlite3.Connection, kind: str, text: str, now: dt.datetime | None = None) -> int:
    with db:
        return db.execute("INSERT INTO asks(at, kind, text) VALUES(?,?,?)",
                          ((now or _now()).isoformat(timespec="seconds"), kind, text)).lastrowid


def press(db: sqlite3.Connection, label: str, now: dt.datetime) -> str:
    seen = hosts(db)
    for host, name in HOSTS.items():
        mark = seen.get(host)
        if mark and mark["presence"] and _age(mark["at"], now) <= FRESH:
            return f"{label} є: {name}, бачив {ago(mark['at'], now)}."
    pending = db.execute("SELECT at FROM asks WHERE kind='start' AND taken IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    if pending and _age(pending["at"], now) < AGAIN:
        out = [f"Уже попросив запустити ({ago(pending['at'], now)}), ще не забрали."]
    else:
        ask(db, "start", "", now)
        out = ["Попросив запустити."]
    for host, name in HOSTS.items():
        if mark := seen.get(host):
            was = f"{label} бачили {ago(mark['seen'], now)}" if mark.get("seen") else f"{label} не бачили"
            out.append(f"{name}: на звʼязку {ago(mark['at'], now)}, {was}")
        else:
            out.append(f"{name}: ще не озивався")
    return "\n".join(out)


def help_text(label: str) -> str:
    return f"\n\n{label}  — чи є, а нема, то запустити\n+ текст  — нова задача своїми словами"


def message(db: sqlite3.Connection, label: str, text: str, now: dt.datetime | None = None) -> str:
    """Відповідь на кнопку чи «+ текст»; '' коли повідомлення не про це."""
    now, text = now or _now(), text.strip()
    if text.casefold() == label.casefold():
        return press(db, label, now)
    if not text.startswith("+"):
        return ""
    task = text[1:].strip()
    if not task:
        return "Напиши саму задачу після «+»."
    return f"Записав (запит {ask(db, 'text', task, now)})."


def asks(db: sqlite3.Connection, after: int, wait: float = 0, sleep=time.sleep) -> list[dict]:
    """Запити після номера after; з wait чекає на перший стільки секунд."""
    end = time.monotonic() + wait
    while True:
        rows = [dict(r) for r in db.execute("SELECT id, at, kind, text, taken FROM asks WHERE id > ? ORDER BY id", (after,))]
        if rows or time.monotonic() >= end:
            return rows
        sleep(1)


def take(db: sqlite3.Connection, n: int, host: str) -> bool:
    """Забрати запит; False, якщо його нема чи вже взяли: двоє не мають запускати те саме."""
    with db:
        return db.execute("UPDATE asks SET taken=? WHERE id=? AND taken IS NULL", (host, n)).rowcount == 1
