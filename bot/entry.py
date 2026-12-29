"""Вхід із телефона: кнопка в чаті й «+ текст».

Бот лише зберігає запити й показує, хто живий. Забирає їх і щось запускає інша програма командами board.py:
asks, alive, take, said, refreshed. Кнопка входу вмикається ключем "entry" (напис на ній) в config.json.
Запити зі сторінки: "задача" (текст: проєкт, щоб збиралка одразу віддала її сесіям) і "оновити" (зібрати все зараз;
виконує збиралка на ПК, а коли ПК мовчить, на сервері, і звітує командою refreshed). "оркестратор" (текст: JSON
{"project", "text"}): відкрити сесію, що веде задачі проєкту, з корективами власника; звіт іде командою said.
Команда health приймає від тієї ж збиралки стан служб і задач машини для кнопки «Стан».
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time

FRESH = 90  # с: стільки віримо останній мітці
AGAIN = 300  # с: стільки незабраний запит на запуск не дублюється
HOSTS = {"pc": "комп", "london": "Лондон"}
REFRESH = "оновити"
LAUNCH = "оркестратор"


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


def queue(db: sqlite3.Connection, kind: str, text: str, now: dt.datetime | None = None) -> int:
    """Запит без коміту: для тих, хто вже всередині своєї транзакції."""
    return db.execute("INSERT INTO asks(at, kind, text) VALUES(?,?,?)",
                      ((now or _now()).isoformat(timespec="seconds"), kind, text)).lastrowid


def ask(db: sqlite3.Connection, kind: str, text: str, now: dt.datetime | None = None) -> int:
    with db:
        return queue(db, kind, text, now)


def status(db: sqlite3.Connection, now: dt.datetime | None = None) -> dict:
    """Для картки входу на дошці: де він є зараз, коли його бачили й чи вже просили запустити."""
    now = now or _now()
    seen = hosts(db)
    here = next((name for host, name in HOSTS.items()
                 if (mark := seen.get(host)) and mark["presence"] and _age(mark["at"], now) <= FRESH), "")
    pending = db.execute("SELECT at FROM asks WHERE kind='start' AND taken IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    return {"host": here, "seen": max((m["seen"] for m in seen.values() if m.get("seen")), default=""),
            "asked": bool(pending and _age(pending["at"], now) < AGAIN)}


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


def refresh(db: sqlite3.Connection, now: dt.datetime | None = None) -> tuple[int, str]:
    """Кнопка «Оновити» на сторінці: номер запиту (незабраний свіжий не дублюється) і що сказати."""
    now = now or _now()
    row = db.execute("SELECT id, at FROM asks WHERE kind=? AND taken IS NULL ORDER BY id DESC LIMIT 1", (REFRESH,)).fetchone()
    n = row["id"] if row and _age(row["at"], now) < AGAIN else ask(db, REFRESH, "", now)
    pc = hosts(db).get("pc")
    on = pc and _age(pc["at"], now) <= FRESH
    return n, "Оновлюю з компа й Лондона…" if on else "Комп мовчить: беру лише з Лондона, до хвилини…"


def launch(db: sqlite3.Connection, project: str, text: str, now: dt.datetime | None = None) -> str:
    """Кнопка «Запустити» на площі проєкту. Незабраний свіжий запит без нових слів не дублюється."""
    now = now or _now()
    for row in db.execute("SELECT at, text FROM asks WHERE kind=? AND taken IS NULL ORDER BY id DESC", (LAUNCH,)).fetchall():
        old = json.loads(row["text"])
        if _age(row["at"], now) < AGAIN and old["project"] == project and text in ("", old["text"]):
            return f"Уже попросив запустити «{project}» ({ago(row['at'], now)}), ще не забрали."
    ask(db, LAUNCH, json.dumps({"project": project, "text": text}, ensure_ascii=False), now)
    pc = hosts(db).get("pc")
    if pc and _age(pc["at"], now) <= FRESH:
        return f"✅ Попросив запустити «{project}». Що вийшло, бот напише в чат."
    return f"Комп мовчить. Запит на «{project}» записав, але за 10 хвилин він застаріє: тоді натисни ще раз."


def refreshed(db: sqlite3.Connection, n: int, text: str, now: dt.datetime | None = None) -> None:
    """Збиралка відзвітувала про запит n."""
    report = {"id": n, "at": (now or _now()).isoformat(timespec="seconds"), "text": text}
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('refreshed', ?)", (json.dumps(report, ensure_ascii=False),))


def last_refresh(db: sqlite3.Connection) -> dict | None:
    row = db.execute("SELECT v FROM kv WHERE k='refreshed'").fetchone()
    return json.loads(row["v"]) if row else None


def health(db: sqlite3.Connection, host: str, items, now: dt.datetime | None = None) -> str:
    """Стан служб і задач однієї машини (замінює попередній). Повертає, що не так із даними, або ''."""
    if not isinstance(items, list) or not all(isinstance(i, dict) and i.get("name") for i in items):
        return "чекаю JSON-масив об'єктів із name"
    clean = [{"name": str(i["name"])[:80], "state": i["state"] if i.get("state") in ("ok", "bad", "off") else "bad",
              "note": str(i.get("note") or "")[:120], "last": str(i.get("last") or "")[:40],
              "project": str(i.get("project") or "")[:40]} for i in items[:60]]
    with db:
        db.execute("BEGIN IMMEDIATE")  # комп і сервер пишуть незалежно
        seen = last_health(db)
        seen[host] = {"at": (now or _now()).isoformat(timespec="seconds"), "items": clean}
        db.execute("INSERT OR REPLACE INTO kv VALUES('health', ?)", (json.dumps(seen, ensure_ascii=False),))
    return ""


def last_health(db: sqlite3.Connection) -> dict:
    row = db.execute("SELECT v FROM kv WHERE k='health'").fetchone()
    return json.loads(row["v"]) if row else {}


def light(db: sqlite3.Connection, data, now: dt.datetime | None = None) -> str:
    """Графік відключень світла (замінює попередній): {"group": "1.1", "days": {"РРРР-ММ-ДД": [["ГГ:ХХ", "ГГ:ХХ"]]}}.

    День без запису: графіка на нього не оголошено. Повертає, що не так із даними, або ''."""
    try:
        group = str(data["group"])[:12]
        days = {dt.date.fromisoformat(day).isoformat(): [[_clock(a), _clock(b)] for a, b in spans[:24]]
                for day, spans in sorted(data["days"].items())[:7]}
    except (KeyError, TypeError, ValueError, AttributeError):
        return 'чекаю {"group": назва, "days": {дата: [[від, до]]}}'
    value = {"at": (now or _now()).isoformat(timespec="seconds"), "group": group, "days": days}
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('light', ?)", (json.dumps(value, ensure_ascii=False),))
    return ""


def _clock(text) -> str:
    """'ГГ:ХХ' від 00:00 до 24:00, інакше ValueError."""
    hour, minute = (int(x) for x in str(text).split(":"))
    if not (0 <= hour < 24 and 0 <= minute < 60 or hour == 24 and minute == 0):
        raise ValueError(text)
    return f"{hour:02}:{minute:02}"


def last_light(db: sqlite3.Connection) -> dict | None:
    row = db.execute("SELECT v FROM kv WHERE k='light'").fetchone()
    return json.loads(row["v"]) if row else None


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
