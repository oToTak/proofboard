"""Картки дій і відповіді на них через Telegram. Лише стандартна бібліотека.

    python3 board.py run               # бот (long polling)
    python3 board.py add < cards.jsonl # додати чи оновити картки (по JSON на рядок)
    python3 board.py answers --after N # події відповідей після номера N, по JSON на рядок
    python3 board.py list [проєкт]
    python3 board.py open [проєкт]    # незакриті картки з ключами, по JSON на рядок
    python3 board.py uni < uni.json    # замінити знімок навчання на карті (робить uni.py)
    python3 board.py projects < names.json  # JSON-масив назв проєктів: куди ще можна кинути задачу зі сторінки

    python3 board.py tasks < tasks.json     # JSON-масив файлів задач, замінює: [{"project","key","title","state","done",
                                            # "big","how","path"}]. Під картку з тим самим ключем лягає «Як» і шлях; "big"
                                            # без своєї картки стоїть одним записом, поки не "done". Решти не видно

Вхід із телефона (entry.py), лише коли в config.json є "entry":
    python3 board.py asks --after N [--wait S]          # запити після номера N; з --wait чекає на перший
    python3 board.py alive --host pc|london --presence yes|no   # мітка «живий»; друкує мітки всіх
    python3 board.py take --id K --host pc|london       # забрати запит; уже взятий: код 1
    python3 board.py said --id K < текст                # написати власнику в чат
    python3 board.py refreshed --id K < текст           # звіт на кнопку «Оновити»: видно на сторінці, не в чаті
    python3 board.py light < json                      # графік відключень світла (формат: entry.light)
    python3 board.py health --host pc|london < json    # стан служб і задач машини: [{"name","state","project","note","last"}]
    python3 board.py watch < json                      # список «Дивитись»: [{"title","note","date"}], замінює
    python3 board.py watch-marks                       # відгуки власника на нього (JSON)

Тека даних: BOARD_HOME (типово ~/.board): board.db і config.json {"token": "...", "owner": <id чату власника>},
за бажанням "port" (увімкнути сторінку web.py), "url" (її адреса https: кнопка «Дошка» в чаті) і "entry" (напис кнопки
входу).

Сам бот не пише першим: відповідає власнику та передає те, що прийшло командою said.

Картка: {"project", "key", "kind": "дія"|"питання", "text", "at": ISO-час, і за потреби "time", "after": [ключі],
"next", "how" (може в кілька рядків), "where" (посилання, шлях чи програма), "options": [...], "from": "04.01" (не раніше), "due": "31.01" (строк), "done": "примітка",
"removed": true, "about": "про що мова" (кілька рядків, показується під текстом картки)}. Пара (project, key) одна: новіша картка оновлює стару; "done" закриває її з боку сесії.
Закриту (зроблену чи відмовлену) картку новий текст не відкриває й не міняє: лише text "знову · …" або «N назад».
Картка виду "задача" (ключ «задача-N») навпаки: її пише власник зі сторінки, а робить сесія проєкту. Сесія лише
закриває її ("done") чи знімає ("removed"); текст лишається власника, і в «чекає на тебе» її нема.

"after": на кого картка чекає: "ключ" картки свого проєкту або "проєкт/ключ" іншого. Спершу шукається точний ключ у своєму
проєкті, інакше рядок ділиться по першій «/»; регістр назви проєкту не важить. Картки ще нема: зв'язок пропускається і
запрацює, коли вона з'явиться.
База тут єдине місце правди: стан картки міняють лише власник у Telegram і події "done"/"removed".
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import entry
import watch

HINT = "Усе на дошці: кнопка «Дошка» внизу."
CONTENT = ("kind", "text", "time", "after", "next", "how", "place", "options", "since", "due", "about")  # place: поле "where" картки
NUMBERS = {"один": 1, "перший": 1, "два": 2, "другий": 2, "три": 3, "третій": 3, "чотири": 4, "четвертий": 4,
           "пʼять": 5, "пятий": 5}
TASK = "задача"
ANSWERED = "відповідь"  # запит компу: на дошці щойно відповіли, забери
LINE = re.compile(r"^\s*(?:№\s*)?(\d+)\s*(?:[.:)—-]\s*)?(.*)$", re.S)
LIMIT = 4000


def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS cards(
            id INTEGER PRIMARY KEY, project TEXT NOT NULL, key TEXT NOT NULL, kind TEXT, text TEXT, time TEXT,
            after TEXT, next TEXT, how TEXT, options TEXT, since TEXT, due TEXT, at TEXT,
            state TEXT NOT NULL DEFAULT 'open', answer TEXT NOT NULL DEFAULT '', until TEXT NOT NULL DEFAULT '',
            UNIQUE(project, key));
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY AUTOINCREMENT, card INTEGER, at TEXT, state TEXT, answer TEXT, until TEXT,
            prev_state TEXT, prev_answer TEXT, prev_until TEXT, undone INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS asks(
            id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, kind TEXT, text TEXT, taken TEXT);
    """)
    have = {c["name"] for c in db.execute("PRAGMA table_info(cards)")}
    for column in ("place", "about", "allow", "edited", "was"):
        if column not in have:  # база, заведена раніше
            db.execute(f"ALTER TABLE cards ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            if column == "allow":  # задачі, видані до появи дозволу, сесії вже беруть: не відбираємо
                with db:
                    db.execute("UPDATE cards SET allow='раніше' WHERE kind=?", (TASK,))
    return db


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


# ---------- картки ----------

def clean(value) -> str:
    return " ".join(str(value or "").split())


def lines(value) -> str:
    """Як clean, але рядки лишаються: у них буває команда, яку копіюють дослівно."""
    return "\n".join(x.rstrip() for x in str(value or "").splitlines() if x.strip()).strip()


def answered_at(db: sqlite3.Connection, card: int) -> str:
    return db.execute("SELECT max(at) FROM events WHERE card=?", (card,)).fetchone()[0] or ""


def card_date(value, at: str) -> str:
    """Дата з картки відносно дня, коли її написано; незрозуміле лишається як є."""
    value = clean(value)
    if not value:
        return ""
    try:
        written = dt.date.fromisoformat(at[:10])
        return parse_date(value, written - dt.timedelta(days=1))
    except (Unclear, ValueError):
        return value


def upsert(db: sqlite3.Connection, card: dict) -> str:
    """'нова', 'оновлена', 'закрита', 'знята' або '' (нічого не змінилось)."""
    project, key, at = clean(card.get("project")), clean(card.get("key")).casefold(), clean(card.get("at")) or now()
    if not project or not key:
        return ""
    old = db.execute("SELECT * FROM cards WHERE project=? AND key=?", (project, key)).fetchone()
    about = lines(card.get("about"))[:1500]
    if old and at <= old["at"]:
        # повтор давнішого рядка нічого не міняє, лише дописує пояснення, якого в картки ще нема
        if about and not old["about"] and clean(card.get("text"))[:600] == old["text"]:
            db.execute("UPDATE cards SET about=? WHERE id=?", (about, old["id"]))
            return "оновлена"
        return ""
    if card.get("removed"):
        if not old or old["state"] == "removed":
            return ""
        db.execute("UPDATE cards SET state='removed', at=? WHERE id=?", (at, old["id"]))
        return "знята"
    if "done" in card:
        if not old or old["state"] in ("done", "refused", "removed") or at <= answered_at(db, old["id"]):
            return ""
        note = clean(card["done"])
        change(db, old, "done", "готово (сесія)" + (f": {note}" if note else ""), "")
        db.execute("UPDATE cards SET at=? WHERE id=?", (at, old["id"]))
        return "закрита"
    if old and old["kind"] == TASK:
        return ""  # задачу написав власник: той самий ключ із іншим текстом її не переписує
    text = clean(card.get("text"))
    again = re.match(r"знову\s*·\s*", text, re.I)
    if again:
        text = text[again.end():]
    closed = bool(old) and old["state"] in ("done", "refused")
    if closed and (not again or at <= answered_at(db, old["id"])):
        return ""  # інакше та сама дія іншими словами стирала б відповідь власника
    new = {"kind": clean(card.get("kind")) or "дія", "text": text[:600],
           "time": clean(card.get("time")), "next": clean(card.get("next"))[:200], "how": lines(card.get("how"))[:1000],
           "place": clean(card.get("where"))[:500],
           "after": json.dumps([clean(x).casefold() for x in card.get("after") or []], ensure_ascii=False),
           "options": json.dumps([clean(x) for x in card.get("options") or []], ensure_ascii=False),
           "since": card_date(card.get("from"), at), "due": card_date(card.get("due"), at), "about": about}
    if not new["text"]:
        return ""
    if not old:
        db.execute(f"INSERT INTO cards(project, key, at, {', '.join(CONTENT)}) VALUES({','.join('?' * (len(CONTENT) + 3))})",
                   (project, key, at, *(new[c] for c in CONTENT)))
        return "нова"
    # інше пояснення того самого не відкриває відкладену картку знову
    changed = closed or any(new[c] != old[c] for c in CONTENT if c != "about") or old["state"] == "removed"
    db.execute(f"UPDATE cards SET at=?, {', '.join(c + '=?' for c in CONTENT)} WHERE id=?",
               (at, *(new[c] for c in CONTENT), old["id"]))
    if not changed:
        return "оновлена" if new["about"] != old["about"] else ""
    # по-новому поставлене чекає знову; але не тоді, коли власник відповів уже після цього рядка
    if old["state"] != "open" and at > answered_at(db, old["id"]):
        db.execute("UPDATE cards SET state='open', answer='', until='' WHERE id=?", (old["id"],))
    return "оновлена"


def add_task(db: sqlite3.Connection, project: str, text: str, allow: str = "") -> int:
    """Задача власника для сесії проєкту. Повертає номер картки."""
    with db:
        n = db.execute("INSERT INTO cards(project, key, at, kind, text, time, after, next, how, options, since, due)"
                       " VALUES(?,'',?,?,?,'','[]','','','[]','','')", (project, now(), TASK, text)).lastrowid
        db.execute("UPDATE cards SET key=?, allow=? WHERE id=?", (f"{TASK}-{n}", allow, n))
    return n


def _own_task(db: sqlite3.Connection, n: int) -> sqlite3.Row | None:
    card = db.execute("SELECT * FROM cards WHERE id=?", (n,)).fetchone()
    return card if card and card["kind"] == TASK and card["state"] not in ("done", "refused", "removed") else None


def edit_task(db: sqlite3.Connection, n: int, text: str) -> str:
    """Новий текст уже виданої задачі. Попередній лишається в "was": сесія, що вже робить, бачить, що змінилось."""
    text = lines(text)[:4000]
    with db:
        card = _own_task(db, n)
        if not card:
            return "❓ Редагувати можна лише відкриту задачу."
        if not text:
            return "❓ Порожню задачу не записую: щоб прибрати, натисни «Не треба»."
        if text == card["text"]:
            return "Текст той самий."
        db.execute("UPDATE cards SET text=?, was=?, edited=? WHERE id=?", (text, card["text"], now(), n))
    return f"✅ Задачу №{n} змінено."


def allow_task(db: sqlite3.Connection, n: int, who: str) -> str:
    """Дозвіл на старт виконання: who це "автор" чи "presence", порожнє забирає дозвіл."""
    with db:
        if not _own_task(db, n):
            return "❓ Дозвіл буває лише у відкритої задачі."
        db.execute("UPDATE cards SET allow=? WHERE id=?", (who, n))
    return f"✅ №{n}: " + ("можна виконувати." if who else "дозвіл забрано.")


def projects(db: sqlite3.Connection) -> list[str]:
    """Куди можна кинути задачу: проєкти з карток і ті, що прислала команда projects."""
    row = db.execute("SELECT v FROM kv WHERE k='projects'").fetchone()
    cards = db.execute("SELECT project FROM cards WHERE state != 'removed' ORDER BY id")
    names: dict[str, str] = {}
    for name in [r["project"] for r in cards] + (json.loads(row["v"]) if row else []):
        names.setdefault(name.casefold(), name)  # пишеться так, як у картках: інакше сесія не впізнає свою
    return sorted(names.values(), key=str.casefold)


def put_projects(db: sqlite3.Connection, names) -> str:
    """Замінити список проєктів. Повертає, що не так (тоді старий лишається), або ''."""
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        return "чекаю JSON-масив рядків"
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('projects', ?)",
                   (json.dumps([n for n in map(clean, names) if n], ensure_ascii=False),))
    return ""


def unclosed(db: sqlite3.Connection, project: str = "") -> list[dict]:
    """Щоб сесія знала свої ключі й не заводила ту саму дію вдруге."""
    rows = db.execute("SELECT id, project, key, kind, text, state, allow, edited, was FROM cards"
                      " WHERE state NOT IN ('done', 'refused', 'removed') ORDER BY id")
    # дозвіл і правка бувають лише в задачі: іншим карткам ці поля не потрібні
    return [{**{k: v for k, v in dict(r).items() if k not in ("allow", "edited", "was") or r["kind"] == TASK},
             "text": clean(r["text"])} for r in rows
            if not project or r["project"].casefold() == project.casefold()]


def day(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}" if re.fullmatch(r"\d{4}-\d\d-\d\d", iso) else iso


def is_open(card: sqlite3.Row, today: dt.date) -> bool:
    if card["since"] and card["since"][:1].isdigit() and card["since"] > today.isoformat():
        return False
    return card["state"] == "open" or (card["state"] == "later" and card["until"] <= today.isoformat())


def referred(db: sqlite3.Connection, project: str, ref: str) -> sqlite3.Row | None:
    """Картка за рядком з "after" картки проєкту project; None, якщо такої (ще) нема."""
    own = db.execute("SELECT * FROM cards WHERE project=? AND key=?", (project, ref)).fetchone()
    if own or "/" not in ref:
        return own
    name, key = ref.split("/", 1)  # ref уже в нижньому регістрі (upsert); кирилицю SQLite сам не зрівняє
    rows = db.execute("SELECT * FROM cards WHERE key=? ORDER BY state='removed', id", (key,))
    return next((r for r in rows if r["project"].casefold() == name), None)


def previous(db: sqlite3.Connection, card: sqlite3.Row) -> list[sqlite3.Row]:
    rows = (referred(db, card["project"], ref) for ref in json.loads(card["after"] or "[]"))
    return list({r["id"]: r for r in rows if r and r["id"] != card["id"]}.values())


def blockers(db: sqlite3.Connection, card: sqlite3.Row) -> list[sqlite3.Row]:
    """Попередні картки (свого чи іншого проєкту), на які ще нема відповіді. Відмова не тримає наступну."""
    return [r for r in previous(db, card) if r["state"] not in ("done", "refused", "removed")]


def line(db: sqlite3.Connection, card: sqlite3.Row) -> str:
    refused = [str(r["id"]) for r in previous(db, card) if r["state"] == "refused"]
    return short(card) + (f"  (№{', '.join(refused)} відмова: чи ще треба?)" if refused else "")


def split_open(db: sqlite3.Connection, today: dt.date, project: str = "") -> tuple[list, list]:
    ready, blocked = [], []
    for card in db.execute("SELECT * FROM cards ORDER BY project, id"):
        if card["kind"] != TASK and is_open(card, today) and (not project or project.casefold() in card["project"].casefold()):
            waits = blockers(db, card)
            (blocked if waits else ready).append((card, waits) if waits else card)
    return ready, blocked


def short(card: sqlite3.Row) -> str:
    mark = {"питання": "❓", TASK: "▸"}.get(card["kind"], "▫️")
    text = card["text"]
    options = json.loads(card["options"] or "[]")
    if options:
        text += "  " + "  ".join(f"{i}) {o}" for i, o in enumerate(options, 1))
    text += f" · {card['time']}" if card["time"] else ""
    return f"{card['id']} {mark} {text}" + (f" · до {day(card['due'])}" if card["due"] else "")


def listing(db: sqlite3.Connection, today: dt.date, project: str = "") -> str:
    ready, blocked = split_open(db, today, project)
    dated = [c for c in db.execute("SELECT * FROM cards WHERE state='open' AND since > ? ORDER BY since, id",
                                   (today.isoformat(),))
             if c["since"][:1].isdigit() and project.casefold() in c["project"].casefold()]
    tasks = [c for c in db.execute("SELECT * FROM cards WHERE state='open' AND kind=? ORDER BY id", (TASK,))
             if project.casefold() in c["project"].casefold()]
    if not ready and not blocked and not dated and not tasks:
        return "Нічого не чекає." if not project else f"По «{project}» нічого не чекає."
    out, last = [f"Чекає на тебе: {len(ready)}"], None
    for card in ready:
        if card["project"] != last:
            last = card["project"]
            out.append(f"\n{last}")
        out.append(line(db, card))
    if blocked:
        out.append(f"\nСпершу інше ({len(blocked)}):")
        out += [f"{c['id']} ⛔ після {', '.join(str(w['id']) for w in waits)}: {c['text']}" for c, waits in blocked]
    if dated:
        out.append("\nЗгодом:")
        out += [f"з {day(c['since'])}: {short(c)}" for c in dated]
    if tasks:
        out.append(f"\nТвої задачі сесіям ({len(tasks)}):")
        out += [f"{c['id']} ▸ {c['project']}: {clean(c['text'])}" for c in tasks]
    return "\n".join(out)


def details(db: sqlite3.Connection, n: int) -> str:
    card = db.execute("SELECT * FROM cards WHERE id=?", (n,)).fetchone()
    if not card:
        return f"№{n} нема."
    out = [f"{card['project']} · {card['kind']}", line(db, card)]
    if card["about"]:
        out.append(card["about"].replace("**", ""))
    if card["since"]:
        out.append("Не раніше: " + day(card["since"]))
    if waits := blockers(db, card):
        out.append("Спершу: " + "; ".join(f"{w['id']} {w['text']}" for w in waits))
    if card["next"]:
        out.append("Далі: " + card["next"])
    if card["place"]:
        out.append("Де: " + card["place"])
    if card["how"]:
        out.append("Як: " + card["how"])
    if card["state"] != "open":
        out.append(f"Стан: {card['answer'] or card['state']}" + (f" (до {card['until']})" if card["until"] else ""))
    return "\n".join(out)


# ---------- відповіді ----------

DOC = 20_000  # знаків на один опис: промпт чи налаштування
DOCS = 300_000  # на всі разом: сторінка тягне їх щохвилини


def put_built(db: sqlite3.Connection, rows) -> str:
    """Замінити описи «як це побудовано»: [{"project","name","text"}]. Повертає, що не так, або ''."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("project") and r.get("name") for r in rows):
        return "чекаю JSON-масив об'єктів із project, name і text"
    kept = [{"project": clean(r["project"])[:80], "name": clean(r["name"])[:120], "text": str(r.get("text") or "")[:DOC]}
            for r in rows]
    if sum(len(r["text"]) for r in kept) > DOCS:
        return f"разом понад {DOCS} знаків"
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('built', ?)", (json.dumps(kept, ensure_ascii=False),))
    return ""


def built(db: sqlite3.Connection) -> list[dict]:
    row = db.execute("SELECT v FROM kv WHERE k='built'").fetchone()
    return json.loads(row["v"]) if row else []


WORK_DAYS = 45


def put_work(db: sqlite3.Connection, rows) -> str:
    """Дописати зроблене: [{"day": "РРРР-ММ-ДД", "project", "lines": [...]}]. Той самий день і проєкт заміняється."""
    try:
        new = {(dt.date.fromisoformat(r["day"]).isoformat(), clean(r["project"])[:80]):
               [clean(x)[:300] for x in r["lines"] if clean(x)][:60] for r in rows}
    except (KeyError, TypeError, ValueError) as e:
        return f"чекаю JSON-масив із day, project і lines ({type(e).__name__})"
    with db:
        row = db.execute("SELECT v FROM kv WHERE k='work'").fetchone()
        kept = {(d, p): done for d, p, done in (json.loads(row["v"]) if row else [])} | new
        days = sorted({d for d, _ in kept})[-WORK_DAYS:]
        out = [[d, p, done] for (d, p), done in sorted(kept.items()) if d in days and done]
        db.execute("INSERT OR REPLACE INTO kv VALUES('work', ?)", (json.dumps(out, ensure_ascii=False),))
    return ""


class Unclear(ValueError):
    pass


MISSED = "вже було зроблено (не записалось)"  # власник закриває сам те, що мала закрити сесія


def missed(db: sqlite3.Connection, days: int = 7) -> list[dict]:
    """Картки, закриті кнопкою «Вже виконано» за останні дні (скасовані не рахуються), новіші перші."""
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")
    rows = db.execute("SELECT c.id AS card, c.project, c.text, e.at FROM events e JOIN cards c ON c.id = e.card"
                      " WHERE e.answer = ? AND c.answer = e.answer AND c.state = 'done' AND e.undone = 0 AND e.at >= ?"
                      " ORDER BY e.id DESC", (MISSED, since))
    return [dict(r) for r in rows]


def parse_date(text: str, today: dt.date) -> str:
    word = text.casefold().strip(" .")
    if word == "завтра":
        return (today + dt.timedelta(days=1)).isoformat()
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", word):
            day = dt.date.fromisoformat(word)
        else:
            m = re.fullmatch(r"(\d{1,2})[./](\d{1,2})", word)
            if not m:
                raise ValueError
            day = dt.date(today.year, int(m[2]), int(m[1]))
            if day <= today:
                day = day.replace(year=today.year + 1)
    except ValueError:
        raise Unclear("напиши дату: «пізніше 05.01» або «пізніше завтра»") from None
    return day.isoformat()


def parse_answer(card: sqlite3.Row, rest: str, today: dt.date) -> tuple[str, str, str]:
    """(стан, відповідь, дата). Unclear, коли рядок не за форматом."""
    words = rest.strip().split(maxsplit=1)
    if not words:
        raise Unclear("після номера напиши відповідь")
    head = words[0].casefold().strip(".,:;!?").replace("'", "ʼ").replace("’", "ʼ")
    tail = words[1] if len(words) > 1 else ""
    tail = tail.strip() if words[0].endswith(":") else tail.lstrip(" :—-").strip()  # після «свій:» текст дослівно: «- » це пункт списку
    options = json.loads(card["options"] or "[]")
    note = f": {tail}" if tail else ""
    if head == "готово":
        return "done", "готово" + note, ""
    if head == "вже":
        return "done", MISSED, ""
    if head == "свій":
        if not tail:
            raise Unclear("після «свій:» напиши відповідь")
        return "done", "свій: " + tail, ""
    if head == "відмова":
        return "refused", "відмова" + note, ""
    if head == "незрозуміло":
        return "unclear", "незрозуміло" + note, ""
    if head == "пізніше":
        until = parse_date(tail, today)
        return "later", "пізніше", until
    number = int(head) if head.isdigit() else NUMBERS.get(head)
    if head in ("так", "ні") and options:
        number = next((i for i, o in enumerate(options, 1) if o.casefold().split()[:1] == [head]), None)
        if number is None:
            raise Unclear(f"вибери номер варіанта, 1–{len(options)}, або «свій: …»")
    if number is not None:
        if not 1 <= number <= len(options):
            raise Unclear(f"варіанти: 1–{len(options)}" if options else "тут нема варіантів")
        return "done", f"{number}: {options[number - 1]}" + note, ""
    if head in ("так", "ні"):
        if card["kind"] != "питання":
            raise Unclear(f"це дія: пиши «{card['id']} готово» або «{card['id']} відмова: …»")
        return "done", head + note, ""
    raise Unclear(f"не розумію «{words[0]}»: готово, відмова, пізніше, незрозуміло, свій або номер варіанта")


def change(db: sqlite3.Connection, card: sqlite3.Row, state: str, answer: str, until: str, undone: int = 0) -> None:
    db.execute("INSERT INTO events(card, at, state, answer, until, prev_state, prev_answer, prev_until, undone)"
               " VALUES(?,?,?,?,?,?,?,?,?)",
               (card["id"], now(), state, answer, until, card["state"], card["answer"], card["until"], undone))
    db.execute("UPDATE cards SET state=?, answer=?, until=? WHERE id=?", (state, answer, until, card["id"]))


def answer_line(db: sqlite3.Connection, n: int, rest: str, today: dt.date) -> str:
    card = db.execute("SELECT * FROM cards WHERE id=?", (n,)).fetchone()
    if not card:
        return f"❓ №{n} нема."
    if rest.strip().casefold().strip(".!") == "назад":
        last = db.execute("SELECT * FROM events WHERE card=? AND undone=0 ORDER BY id DESC LIMIT 1", (n,)).fetchone()
        if not last:
            return f"❓ №{n}: нема що скасовувати."
        db.execute("UPDATE events SET undone=1 WHERE id=?", (last["id"],))
        change(db, card, last["prev_state"], last["prev_answer"], last["prev_until"], undone=1)
        entry.queue(db, ANSWERED, card["project"])
        return f"↩️ №{n}: скасовано."
    try:
        state, answer, until = parse_answer(card, rest, today)
    except Unclear as e:
        return f"❓ №{n}: {e}"
    before = {c["id"] for c, _ in split_open(db, today)[1]}
    change(db, card, state, answer, until)
    entry.queue(db, ANSWERED, card["project"])  # комп чекає на запити й забирає відповідь одразу, не чекаючи збору
    opened = [c for c in split_open(db, today)[0] if c["id"] in before]
    out = f"✅ №{n}: {answer}" + (f" (до {until})" if until else "")
    return out + "".join(f"\n   відкрилась {line(db, c)}" for c in opened)


def reply(db: sqlite3.Connection, text: str, today: dt.date | None = None) -> str:
    """Відповідь бота на одне повідомлення власника."""
    today = today or dt.date.today()
    text = text.strip()
    command = text.casefold().strip(" .!?")
    if command.split(" ")[0] in ("/start", "/help", "/board", "дошка", "допомога"):
        return HINT
    if m := re.fullmatch(r"(?:картка\s+)?(?:№\s*)?(\d+)", command):
        return details(db, int(m[1]))
    lines: list[list] = []
    for line in filter(str.strip, text.splitlines()):
        if m := LINE.match(line):
            lines.append([int(m[1]), m[2]])
        elif lines:
            lines[-1][1] += " " + line.strip()  # продовження попередньої відповіді
        else:
            return HINT
    with db:
        return "\n".join(answer_line(db, n, rest, today) for n, rest in lines) or HINT


def answers(db: sqlite3.Connection, after: int) -> list[dict]:
    rows = db.execute("SELECT e.id AS event, e.at, e.state, e.answer, e.until, c.id AS card, c.project, c.key, c.text"
                      " FROM events e JOIN cards c ON c.id = e.card WHERE e.id > ? ORDER BY e.id", (after,))
    return [dict(r) for r in rows]


# ---------- Telegram ----------

def pieces(text: str) -> list[str]:
    """Ділить по рядках під межу повідомлення Telegram."""
    out, part = [], ""
    for line in text.split("\n"):
        line = line[:LIMIT]
        if part and len(part) + len(line) + 1 > LIMIT:
            out.append(part)
            part = line
        else:
            part = f"{part}\n{line}" if part else line
    return out + [part]


def keyboard(url: str = "", label: str = "") -> str:
    """Кнопки під полем вводу: «Дошка» відкриває сторінку одним натиском (Telegram вимагає https) і вхід."""
    row = [{"text": "Дошка", "web_app": {"url": url}}] if url.startswith("https://") else []
    row += [{"text": label}] if label else []
    markup = {"keyboard": [row], "resize_keyboard": True, "is_persistent": True} if row else {"remove_keyboard": True}
    return json.dumps(markup, ensure_ascii=False)


def say(token: str, chat: int, text: str, url: str = "", label: str = "") -> list:
    """Повідомлення власнику з кнопками внизу."""
    return [api(token, "sendMessage", chat_id=chat, text=part, reply_markup=keyboard(url, label))
            for part in pieces(text)]


def api(token: str, method: str, **params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", data, timeout=70) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:  # у тексті помилки не має бути адреси з токеном
        raise OSError(f"{method}: HTTP {e.code}") from None


def handle(db: sqlite3.Connection, token: str, owner: int, update: dict, url: str = "", label: str = "") -> None:
    message = update.get("message") or {}
    if message.get("chat", {}).get("id") != owner or message.get("from", {}).get("id") != owner:
        if message:
            print("повідомлення не від власника, пропущено", file=sys.stderr, flush=True)
        return  # чужим бот не відповідає
    text = message.get("text")
    if label and text and (said := entry.message(db, label, text)):
        say(token, owner, said, url, label)
        return
    out = reply(db, text) if text else "Читаю лише текст."
    say(token, owner, out, url, label)


def run(db: sqlite3.Connection, config: dict) -> None:
    token, owner = config["token"], int(config["owner"])
    try:
        api(token, "deleteMyCommands")  # меню команд не потрібне: є кнопка «Дошка»
    except OSError as e:
        print(e, file=sys.stderr, flush=True)
    while True:
        row = db.execute("SELECT v FROM kv WHERE k='offset'").fetchone()
        try:
            updates = api(token, "getUpdates", offset=row["v"] if row else 0, timeout=50)
        except (OSError, ValueError) as e:
            print(f"getUpdates: {type(e).__name__}", file=sys.stderr, flush=True)
            time.sleep(10)
            continue
        for update in updates:
            try:
                handle(db, token, owner, update, config.get("url", ""), config.get("entry", ""))
            except Exception as e:  # одне зле повідомлення не спиняє бота
                print(f"повідомлення: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            with db:
                db.execute("INSERT OR REPLACE INTO kv VALUES('offset', ?)", (str(update["update_id"] + 1),))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("run", "add", "answers", "list", "open", "projects", "tasks", "uni", "uni-show", "asks", "alive", "take", "said", "refreshed", "health", "watch", "watch-marks", "light", "built", "work", "allow", "disallow"))
    ap.add_argument("project", nargs="?", default="")
    ap.add_argument("--after", type=int, default=0)
    ap.add_argument("--wait", type=float, default=0)
    ap.add_argument("--id", type=int)
    ap.add_argument("--host", choices=tuple(entry.HOSTS))
    ap.add_argument("--presence", choices=("yes", "no"))
    a = ap.parse_args(argv)
    need = {"alive": ("host", "presence"), "take": ("id", "host"), "said": ("id",), "refreshed": ("id",), "health": ("host",), "allow": ("id",), "disallow": ("id",)}.get(a.command, ())
    if missing := [f"--{name}" for name in need if getattr(a, name) is None]:
        ap.error(f"{a.command}: бракує {', '.join(missing)}")
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    home = Path(os.environ.get("BOARD_HOME") or Path.home() / ".board")
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = connect(home / "board.db")
    if a.command == "run":
        config = json.loads((home / "config.json").read_text(encoding="utf-8"))
        if config.get("port"):
            try:
                import web  # тут, бо він сам бере board

                threading.Thread(target=web.serve(home, int(config["port"])).serve_forever, daemon=True).start()
            except Exception as e:  # зламана сторінка не спиняє бота
                print(f"сторінка: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        run(db, config)
    elif a.command == "add":
        done: dict[str, int] = {}
        with db:
            for row in filter(str.strip, sys.stdin):
                card = json.loads(row)
                if what := upsert(db, card):
                    done[what] = done.get(what, 0) + 1
        print(json.dumps(done, ensure_ascii=False))
    elif a.command == "answers":
        for row in answers(db, a.after):
            print(json.dumps(row, ensure_ascii=False))
    elif a.command == "open":
        for row in unclosed(db, a.project):
            print(json.dumps(row, ensure_ascii=False))
    elif a.command == "projects":
        if problem := put_projects(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command == "tasks":
        import adapter  # тут, бо він сам бере board

        if problem := adapter.put_tasks(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command in ("built", "work"):
        if problem := (put_built if a.command == "built" else put_work)(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command in ("allow", "disallow"):  # presence дозволяє старт задачі
        said = allow_task(db, a.id, "presence" if a.command == "allow" else "")
        print(said)
        return int(said.startswith("❓"))
    elif a.command == "uni":
        import adapter  # тут, бо він сам бере board

        if problem := adapter.put_uni(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command == "uni-show":  # які науки зі знімка на дошці: теки через кому, порожньо: усі
        with db:
            db.execute("INSERT OR REPLACE INTO kv VALUES('uni_show', ?)", (json.dumps([x for x in a.project.split(",") if x]),))
    elif a.command == "asks":
        for row in entry.asks(db, a.after, a.wait):
            print(json.dumps(row, ensure_ascii=False))
    elif a.command == "alive":
        print(json.dumps(entry.alive(db, a.host, a.presence == "yes")))
    elif a.command == "take":
        return 0 if entry.take(db, a.id, a.host) else 1
    elif a.command == "refreshed":
        entry.refreshed(db, a.id, sys.stdin.read().strip()[:500])
    elif a.command == "health":
        if problem := entry.health(db, a.host, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command == "light":
        if problem := entry.light(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command == "watch":
        if problem := watch.put(db, json.load(sys.stdin)):
            print(problem, file=sys.stderr)
            return 1
    elif a.command == "watch-marks":
        print(json.dumps(watch.marks(db), ensure_ascii=False))
    elif a.command == "said":
        text = sys.stdin.read().strip()
        if not text or not db.execute("SELECT 1 FROM asks WHERE id=?", (a.id,)).fetchone():
            print("нема тексту або такого запиту", file=sys.stderr)
            return 1
        config = json.loads((home / "config.json").read_text(encoding="utf-8"))
        say(config["token"], int(config["owner"]), text, config.get("url", ""), config.get("entry", ""))
    else:
        print(listing(db, dt.date.today(), a.project))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
