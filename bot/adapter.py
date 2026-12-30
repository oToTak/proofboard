"""board.db → формат ядра (core/README.md): проєкт це напрямок, «після» це стрілка (між проєктами лінія метро), закритий
ланцюжок одного проєкту це запис архіву.

Зміст щоразу складається з таблиць наново, зберігаються лише сталі місця: kv, ключ places. Старий код його не помічає.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

import board
import uni

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # board.py запускають файлом, тож кореня репо в шляхах нема
import core  # noqa: E402
from core import places  # noqa: E402

CLOSED = ("done", "refused")


def content(db: sqlite3.Connection, today: dt.date) -> dict:
    """Зміст дошки для ядра. Порядок за номером картки, тож сталий."""
    rows = db.execute("SELECT * FROM cards ORDER BY id").fetchall()
    bare = _bare(db)
    keys: dict[str, str] = {}  # проєкт → ключ напрямку; за номером його першої картки, тож не міняється
    for c in rows:
        name = c["project"].casefold()
        keys.setdefault(name, _bare_key(name) if name in bare else f"p{c['id']}")
    live = [c for c in rows if c["state"] != "removed"]
    dirs = {keys[c["project"].casefold()]: c["project"] for c in reversed(live)}
    dirs = [{"key": k, "name": dirs[k]} for k in keys.values() if k in dirs]
    taken = {d["name"].casefold() for d in dirs}  # на дошці кожен проєкт, і без карток: на його «+» кидають задачу
    dirs += [{"key": keys.get(n.casefold()) or _bare_key(n), "name": n} for n in board.projects(db) if n.casefold() not in taken]

    said: dict[int, list[dict]] = {}  # відповіді на картку, найновіша перша
    for e in db.execute("SELECT * FROM events WHERE undone=0 ORDER BY id DESC"):
        said.setdefault(e["card"], []).append(
            {"id": f"e{e['id']}", "when": e["at"], "text": e["answer"] + (f" (до {board.day(e['until'])})" if e["until"] else "")})
    waits = _waits(db, live)
    chains = {c["id"]: {c["id"]} for c in live}
    by_id = {c["id"]: c for c in live}
    area = {c["id"]: keys[c["project"].casefold()] for c in live}
    for a, before in waits.items():
        for b in before:
            if area[a] == area[b]:  # в архів ланцюжок іде в межах напрямку (так і в ядрі); лінія між напрямками їх не зшиває
                joined = chains[a] | chains[b]
                chains.update(dict.fromkeys(joined, joined))
    records = {}  # перша картка ланцюжка → запис
    for n, chain in chains.items():
        if n == min(chain) and all(by_id[i]["state"] in CLOSED for i in chain):
            records[n] = _record([by_id[i] for i in sorted(chain)], waits, said, keys)

    ready = {c["id"] for c in board.split_open(db, today)[0]}
    cards, files = [], _tasks(db)
    for c in live:
        n = c["id"]
        file = files.get((c["project"].casefold(), c["key"]))
        card = {"id": str(n), "code": f"№{n}", "dir": keys[c["project"].casefold()], "title": _title(c),  # код той самий, що в боті
                "status": "now" if n in ready else "done" if c["state"] in CLOSED else "open",
                "part": " · ".join(filter(None, (c["kind"], c["time"]))), "text": "\n\n".join(_about(c) + _file(file)), "reports": said.get(n, [])}
        card.update(_closed(c))
        if c["kind"] == board.TASK:
            card["form"] = "task"
            if c["state"] not in CLOSED:
                card["says"] = "" if c["allow"] else "без дозволу на старт"
                if c["edited"]:
                    card["part"] += " · змінено " + board.day(c["edited"][:10])
        if (first := min(chains[n])) in records:
            card["record"] = records[first]["id"]
        cards.append(card)
    done_cards, done_records = _work(db, {d["name"].casefold(): d["key"] for d in dirs})
    kept = dict(db.execute("SELECT k, v FROM kv WHERE k IN ('uni', 'uni_show')").fetchall())
    areas, topics = uni.shown(json.loads(kept["uni"]), json.loads(kept.get("uni_show", "[]"))) if "uni" in kept else ([], [])
    return {"dirs": dirs + areas, "people": [], "cards": cards + topics + _big(files, live, dirs) + done_cards, "records": list(records.values()) + done_records, "inbox": None,
            "links": [{"a": str(a), "b": str(b), "t": "d"} for a, before in (waits | _decor(db, live, waits)).items()
                      for b in before]}


def _work(db: sqlite3.Connection, area: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """Зроблене за день по проєкту: одна станція в архіві (board.py work). Кліки власника тут ні до чого."""
    row = db.execute("SELECT v FROM kv WHERE k='work'").fetchone()
    cards, records = [], []
    for day, project, done in json.loads(row["v"]) if row else []:
        if project.casefold() not in area:
            continue
        n = hashlib.sha1(f"{day}/{project.casefold()}".encode("utf-8")).hexdigest()[:10]
        title = f"Зроблено: {len(done)}"
        text = "\n".join(f"- {x}" for x in done)
        cards.append({"id": "d" + n, "code": "✓", "dir": area[project.casefold()], "title": title, "status": "done",
                      "part": "зроблене за день", "text": text, "reports": [], "record": "w" + n,
                      "when": f"{day}T12:00:00+00:00", "by": "ses", "said": _line(done[0])})
        records.append({"id": "w" + n, "dir": area[project.casefold()], "title": f"{title} · {board.day(day)}", "text": text})
    return cards, records


TASK_FIELDS = {"project": 80, "key": 40, "title": 200, "state": 300, "how": 1500, "path": 500}


def put_tasks(db: sqlite3.Connection, rows) -> str:
    """Замінити список файлів задач. Повертає, що не так (тоді старий лишається), або ''."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("project") and r.get("key") for r in rows):
        return "чекаю JSON-масив об'єктів із project і key"
    kept = [{**{k: str(r.get(k) or "")[:size] for k, size in TASK_FIELDS.items()},
             "big": bool(r.get("big")), "done": bool(r.get("done"))} for r in rows[:500]]
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('tasks', ?)", (json.dumps(kept, ensure_ascii=False),))
    return ""


def _tasks(db: sqlite3.Connection) -> dict[tuple[str, str], dict]:
    row = db.execute("SELECT v FROM kv WHERE k='tasks'").fetchone()
    return {(t["project"].casefold(), board.clean(t["key"]).casefold()): t for t in (json.loads(row["v"]) if row else [])}


def _file(task: dict | None) -> list[str]:
    """Що дописати під карткою з файла задачі: як її робимо і де він лежить."""
    if not task:
        return []
    return ([f"**Як робимо:**\n{task['how']}"] if task["how"] else []) + ([_copied("Файл задачі", task["path"])] if task["path"] else [])


def _big(files: dict[tuple[str, str], dict], live: list[sqlite3.Row], dirs: list[dict]) -> list[dict]:
    """Великі задачі, які ведуть сесії: по одному запису, без кнопок і не жовті (від власника нічого не чекають).

    Коли на той самий ключ уже є відкрита картка, другого запису нема."""
    area = {d["name"].casefold(): d["key"] for d in dirs}
    shown = {(c["project"].casefold(), c["key"]) for c in live if c["state"] not in CLOSED}
    return [{"id": "t" + hashlib.sha1("/".join(k).encode("utf-8")).hexdigest()[:10], "code": "◆", "dir": area[k[0]],
             "title": _line(t["title"] or t["key"]), "status": "open", "says": "ведуть сесії", "part": "велика задача", "form": "task",
             "text": "\n\n".join(([f"Зараз: {t['state']}"] if t["state"] else []) + _file(t)), "reports": []}
            for k, t in sorted(files.items()) if t["big"] and not t["done"] and k[0] in area and k not in shown]


def _bare_key(name: str) -> str:
    return "j" + hashlib.sha1(name.casefold().encode("utf-8")).hexdigest()[:10]


def _bare(db: sqlite3.Connection) -> set[str]:
    """Проєкти, що вже стояли на дошці без карток: ключ у них від назви, тож перша картка площу не зсуне."""
    row = db.execute("SELECT v FROM kv WHERE k='bare'").fetchone()
    return set(json.loads(row["v"])) if row else set()


def put_uni(db: sqlite3.Connection, data: dict) -> str:
    """Замінити знімок навчання. Повертає, що не так (тоді старий лишається), або ''."""
    try:
        dirs, cards = uni.shown(data)
    except (KeyError, TypeError) as e:
        return f"знімок не того вигляду: {type(e).__name__} {e}"
    if not dirs:
        return "знімок порожній"
    if found := core.check({"dirs": dirs, "people": [], "cards": cards, "links": [], "records": []}):
        return "; ".join(found[:5])
    with db:
        db.execute("INSERT OR REPLACE INTO kv VALUES('uni', ?)", (json.dumps(data, ensure_ascii=False),))
    return ""


def _decor(db: sqlite3.Connection, live: list[sqlite3.Row], waits: dict[int, list[int]]) -> dict[int, list[int]]:
    """Лінії лише для ока: kv "decor" це [[раніша, пізніша], …]. Нічого не блокують і не йдуть в архів.

    Тільки між відкритими картками різних напрямків; пару, що замкнула б коло, пропускаємо."""
    row = db.execute("SELECT v FROM kv WHERE k='decor'").fetchone()
    open_ = {c["id"]: c["project"].casefold() for c in live if c["state"] not in CLOSED}
    drawn = {n: list(before) for n, before in waits.items()}
    for a, b in json.loads(row["v"]) if row else []:
        if a not in open_ or b not in open_ or open_[a] == open_[b] or a in drawn[b]:
            continue
        ahead, queue = {a}, [a]
        while queue:
            more = set(drawn.get(queue.pop(), ())) - ahead
            ahead |= more
            queue += more
        if b not in ahead:
            drawn[b].append(a)
    return drawn


def _waits(db: sqlite3.Connection, live: list[sqlite3.Row]) -> dict[int, list[int]]:
    """Картка → на кого чекає. Рядки пишуть сесії, тож зв'язок, що замикає коло, пропускаємо: ядро кола не приймає."""
    waits: dict[int, list[int]] = {c["id"]: [] for c in live}
    for c in live:
        for b in board.previous(db, c):
            ahead, queue = {b["id"]}, [b["id"]]
            while queue:
                more = set(waits.get(queue.pop(), ())) - ahead
                ahead |= more
                queue += more
            if b["id"] in waits and b["id"] not in waits[c["id"]] and c["id"] not in ahead:
                waits[c["id"]].append(b["id"])
    return waits


def _closed(c: sqlite3.Row) -> dict:
    """Чим станція в архіві днями: відмова, запис сесії чи своя відповідь (said). Просте «готово» без полів."""
    if c["state"] not in CLOSED:
        return {}
    if c["state"] == "refused":
        return {"tone": "no"}
    answer = c["answer"].strip()
    session = re.match(r"готово \(сесія\)(?::\s*(.*))?$", answer, re.S)
    if session or answer == board.MISSED:
        note = session[1] if session else "було зроблено раніше"
        return {"by": "ses", "said": _line(note or "готово")}
    if answer in ("", "готово"):
        return {}
    return {"said": _line(re.sub(r"^(свій:|\d+:)\s*", "", answer).replace(" (раджу)", ""))}


def _line(text: str) -> str:
    """Підпис в один рядок: повна відповідь і так є на картці."""
    text = " ".join(text.split())
    return text if len(text) <= 120 else text[:119].rstrip() + "…"


def _title(c: sqlite3.Row) -> str:
    """Задача своїми словами буває довга й у кілька рядків: на картці початок, цілком у подробицях."""
    if c["kind"] != board.TASK:
        return c["text"]
    first = c["text"].split("\n", 1)[0]
    return first if len(first) <= 140 else first[:139].rstrip() + "…"


def _copied(name: str, value: str) -> str:
    """Підпис і блок, який можна скопіювати (команда, шлях)."""
    body = "\n".join(x for x in value.splitlines() if not x.lstrip().startswith("```"))
    return f"{name}:\n```\n{body}\n```"


def _about(c: sqlite3.Row) -> list[str]:
    """Подробиці картки, абзац на кожну."""
    place, how = c["place"] or "", c["how"] or ""
    pairs = (("Не раніше", board.day(c["since"] or "")), ("Строк", board.day(c["due"] or "")))
    out = [c["text"]] if _title(c) != c["text"] else []
    if c["about"]:  # про що питання: одразу під ним
        out.append(c["about"])
    out += [f"{name}: {value}" for name, value in pairs if value]
    if place:  # адреса стає посиланням; шлях чи назву програми браузер не відкриє, тож їх копіюють
        out.append(f"Де: {place}" if place.startswith(("http://", "https://")) else _copied("Де", place))
    if how:
        out.append(_copied("Як", how))
    return out + [f"{name}: {value}" for name, value in (
        ("Далі", c["next"]), ("Відкладено до", c["state"] == "later" and board.day(c["until"])),
        ("Повернуто сесії", c["state"] == "unclear" and c["answer"])) if value]


def _record(chain: list[sqlite3.Row], waits: dict[int, list[int]], said: dict[int, list[dict]], keys: dict[str, str]) -> dict:
    """Закритий ланцюжок як запис архіву: що було й що відповіли. Назва від картки, на яку вже ніхто не чекає."""
    order: list[sqlite3.Row] = []  # спершу ті, що йшли першими
    while rest := [c for c in chain if c not in order]:
        order.append(next(c for c in rest if not {r["id"] for r in rest} & set(waits[c["id"]])))
    text = []
    for c in order:
        text += [f"## №{c['id']} {_title(c)}"] if len(order) > 1 else []
        text += [f"Відповідь: {board.clean(c['answer']) or 'готово'}", *_about(c)]
    closed = max((said[c["id"]][0]["when"] for c in order if c["id"] in said), default="")
    return {"id": f"r{chain[0]['id']}", "dir": keys[chain[0]["project"].casefold()], "title": _title(order[-1]),
            "facts": [["Картка" if len(order) == 1 else "Картки", ", ".join(f"№{c['id']}" for c in order)],
                      ["Відповідь", board.clean(order[-1]["answer"]) or "готово"], *([["Закрито", board.day(closed[:10])]] if closed else [])],
            "text": "\n\n".join(text)}


def buttons(card: sqlite3.Row) -> list[dict]:
    """Що можна відповісти з картки: напис і той самий рядок, що й у боті; ask: з полем для своїх слів."""
    back = [{"text": "Назад", "say": "назад"}] if card["state"] != "open" else []
    if card["state"] in CLOSED:
        return back
    back = [{"text": "Вже виконано", "say": "вже"}, *back]  # зроблено, а картка висить: сесія не записала
    if card["kind"] == board.TASK:  # власна задача: її роблять сесії; тут дозвіл, правка тексту, прибрати чи закрити
        allow = {"text": "Забрати дозвіл", "act": "disallow"} if card["allow"] else {"text": "Дозволити старт", "act": "allow"}
        return [allow, {"text": "Зберегти текст", "act": "edit", "ask": "текст задачі", "value": card["text"]},
                {"text": "Зроблено", "say": "готово"}, {"text": "Не треба", "say": "відмова"}, *back]
    if options := json.loads(card["options"] or "[]"):
        out = [{"text": f"{i}) {o}", "say": str(i)} for i, o in enumerate(options, 1)]
    elif card["kind"] == "питання":
        out = [{"text": "Так", "say": "так"}, {"text": "Ні", "say": "ні"}]
    else:
        out = [{"text": "Готово", "say": "готово"}]
    return [*out, {"text": "Завтра", "say": "пізніше завтра"}, {"text": "Не буду", "say": "відмова"}, *back,
            {"text": "Відповісти", "say": "свій", "ask": "своя відповідь"}]


def page(db: sqlite3.Connection, today: dt.date) -> dict:
    """Усе для сторінки: дані ядра й кнопки карток. Нові місця карток одразу зберігаються."""
    with db:
        db.execute("BEGIN IMMEDIATE")  # два запити водночас не мають роздати різні місця
        shown = content(db, today)
        row = db.execute("SELECT v FROM kv WHERE k='places'").fetchone()
        memory = places.sync(shown, json.loads(row["v"]) if row else None)
        kept = json.dumps(memory, ensure_ascii=False)
        if not row or row["v"] != kept:
            db.execute("INSERT OR REPLACE INTO kv VALUES('places', ?)", (kept,))
        bare = _bare(db)
        if more := {d["name"].casefold() for d in shown["dirs"] if d["key"] == _bare_key(d["name"])} - bare:
            db.execute("INSERT OR REPLACE INTO kv VALUES('bare', ?)", (json.dumps(sorted(bare | more), ensure_ascii=False),))
        rows = db.execute("SELECT * FROM cards WHERE state != 'removed'").fetchall()
    return {"board": core.view({"content": shown, "memory": memory}), "buttons": {str(c["id"]): buttons(c) for c in rows}}
