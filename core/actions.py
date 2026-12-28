"""Дії над дошкою: усе, що може зробити з нею людина, програма чи LLM.

Дія це назва, пояснення, JSON Schema аргументів і функція. Каталог лягає на MCP без перекладу: tools() дає список
інструментів, perform() виконує названий. База може віддати всі ACTIONS, частину їх або свої в тому самому вигляді.
"""

from __future__ import annotations

import copy
import datetime as dt
import re
from typing import Any, Callable, NamedTuple

from . import data, places
from .data import CARD, DIR, ID, KEY, LINK, NAME, PERSON, RECORD, REPORT, Refused, shape


class Action(NamedTuple):
    about: str                                  # для людини й LLM: що станеться
    args: dict                                  # JSON Schema об'єкта аргументів
    run: Callable[..., Any]                     # (стан, **аргументи) → відповідь для JSON
    changes: bool = True                        # чи міняє дошку


ACTIONS: dict[str, Action] = {}


def perform(state: dict, name: str, args: dict | None = None, actions: dict[str, Action] = ACTIONS) -> tuple[dict, Any]:
    """(новий стан, відповідь). Старий стан цілий, тож скасувати дію це повернути його. Не можна: Refused, і нічого не змінилось."""
    if name not in actions:
        raise Refused(f"дії «{name}» нема; є: {', '.join(actions)}")
    action, args = actions[name], args or {}
    if found := data.misfit(args, action.args):
        raise Refused(found)
    if not action.changes:
        return state, action.run(state, **copy.deepcopy(args))
    state = copy.deepcopy(state)
    answer = action.run(state, **copy.deepcopy(args))
    if found := data.check(state["content"]):
        raise Refused("; ".join(found))
    state["memory"] = places.sync(state["content"], state["memory"])
    return state, answer


def tools(actions: dict[str, Action] = ACTIONS) -> list[dict]:
    """Той самий каталог словами MCP."""
    return [{"name": name, "description": a.about, "inputSchema": a.args, "annotations": {"readOnlyHint": not a.changes}}
            for name, a in actions.items()]


def action(about: str, required: str = "", changes: bool = True, **fields):
    def keep(run):
        ACTIONS[run.__name__] = Action(about, shape(required, **fields), run, changes)
        return run
    return keep


def some(schema: dict, *names: str) -> dict:
    return {n: schema["properties"][n] for n in names}


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def find(state: dict, kind: str, i) -> dict:
    found = next((x for x in state["content"][kind] if x["key" if kind == "dirs" else "id"] == i), None)
    if found is None:
        raise Refused(f"«{i}» нема серед {kind}")
    return found


def fresh(state: dict, letter: str) -> str:
    """Новий id: числа не повторюються, поки дошка пам'ятає вилучену картку."""
    content = state["content"]
    reports = [r for c in content["cards"] for r in c.get("reports", ())] + (content.get("inbox") or [])
    used = [str(x["id"]) for x in content["cards"] + content["records"] + content["people"] + reports] + list(state["memory"]["cards"])
    return letter + str(1 + max((int(m[1]) for i in used if (m := re.fullmatch(r"[a-z]?(\d{1,9})", i))), default=0))


# ---------------- читання

@action("Уся дошка коротко: напрямки, люди, картки (код, назва, стан, чи в архіві), зв'язки, записи, нерозібрані звіти.", changes=False)
def read_board(state):
    content, kept = state["content"], state["memory"]["cards"]
    shown = data.view(state)
    marks = {d["key"]: d["mark"] for d in shown["dirs"]}
    code = lambda c: c["code"] if isinstance(c["code"], str) else f"{marks[c['dir']]} {c['code']['n']}.{c['code']['step']}"
    return {"dirs": content["dirs"], "people": content["people"],
            "cards": [{"id": c["id"], "code": code(c), "dir": c["dir"], "title": c["title"], "status": c["status"],
                       "who": c.get("who"), "archived": kept[c["id"]]["freed"] is not None} for c in shown["cards"]],
            "links": content["links"], "inbox": content.get("inbox"),
            "records": [{k: r.get(k, "") for k in ("id", "dir", "title", "lead")} for r in content["records"]]}


@action("Картка повністю: текст, звіти, зв'язки.", "id", changes=False, id=ID)
def read_card(state, id):
    return {**find(state, "cards", id), "links": [q for q in state["content"]["links"] if id in (q["a"], q["b"])]}


@action("Запис архіву повністю.", "id", changes=False, id=ID)
def read_record(state, id):
    return find(state, "records", id)


# ---------------- напрямки й люди

@action("Новий напрямок: своя площа на карті. Місце, колір і дві букви дошка вибере сама, якщо їх не дати.", "key name",
        **some(DIR, "key", "name", "color", "mark", "ideas"))
def add_dir(state, **fields):
    state["content"]["dirs"].append(fields)
    return {"key": fields["key"]}


@action("Змінити напрямок: лише названі поля. ideas замінює весь список пунктів.", "key", **some(DIR, "key", "name", "color", "mark", "ideas"))
def change_dir(state, key, **fields):
    find(state, "dirs", key).update(fields)


@action("Прибрати порожній напрямок. Картки й записи з нього спершу перенести чи вилучити.", "key", key=KEY)
def remove_dir(state, key):
    content, gone = state["content"], find(state, "dirs", key)
    if inside := [x["id"] for x in content["cards"] + content["records"] if x["dir"] == key]:
        raise Refused(f"у напрямку ще є: {', '.join(inside)}")
    content["dirs"].remove(gone)


@action("Додати людину.", "name", name=NAME)
def add_person(state, name):
    state["content"]["people"].append({"id": fresh(state, "p"), "name": name})
    return {"id": state["content"]["people"][-1]["id"]}


@action("Перейменувати людину.", "id name", **some(PERSON, "id", "name"))
def change_person(state, id, name):
    find(state, "people", id)["name"] = name


@action("Вилучити людину. Її картки й звіти лишаються, але вже нічиї.", "id", **some(PERSON, "id"))
def remove_person(state, id):
    content = state["content"]
    content["people"].remove(find(state, "people", id))
    for thing in content["cards"] + (content.get("inbox") or []) + [r for c in content["cards"] for r in c.get("reports", ())]:
        if thing.get("who") == id:
            thing["who"] = None
    for r in content["records"]:
        r["who"] = [w for w in r.get("who", ()) if w != id]


# ---------------- картки й зв'язки

CARD_FIELDS = some(CARD, "title", "dir", "status", "who", "text", "place", "words", "look", "record", "part")


@action("Нова картка. after: id карток, на які вона чекає.", "dir title", **CARD_FIELDS,
        after={"type": "array", "items": ID, "description": "на кого чекає"})
def add_card(state, after=(), **fields):
    content, i = state["content"], fresh(state, "c")
    content["cards"].append({"id": i, "status": "open", **fields})
    content["links"] += [{"a": i, "b": b, "t": "d"} for b in after]
    if fields.get("status") == "done":
        content["cards"][-1]["when"] = now()
    return {"id": i}


@action("Змінити картку: лише названі поля. dir переносить в інший напрямок, status міняє колір: open біла, now жовта, done зелена.",
        "id", id=ID, **CARD_FIELDS)
def change_card(state, id, **fields):
    card = find(state, "cards", id)
    if fields.get("status", card["status"]) != card["status"]:
        card.pop("when", None)
        if fields["status"] == "done":
            card["when"] = now()
    card.update(fields)


@action("Вилучити картку разом із її зв'язками й звітами.", "id", id=ID)
def remove_card(state, id):
    content = state["content"]
    content["cards"].remove(find(state, "cards", id))
    content["links"] = [q for q in content["links"] if id not in (q["a"], q["b"])]


@action("Зв'язати дві картки (зв'язок між ними один, новий замінює старий). Без t: розв'язати.", "a b", a=ID, b=ID, t=LINK["properties"]["t"])
def link(state, a, b, t=None):
    content = state["content"]
    find(state, "cards", a), find(state, "cards", b)
    content["links"] = [q for q in content["links"] if {q["a"], q["b"]} != {a, b}] + ([{"a": a, "b": b, "t": t}] if t else [])


# ---------------- архів

@action("Записати річ в архів: новий id створює запис, наявний міняє лише названі поля. Запис без text дошка не показує.",
        "id", **RECORD["properties"])
def put_record(state, id, **fields):
    old = next((r for r in state["content"]["records"] if r["id"] == id), None)
    if old:
        old.update(fields)
    else:
        state["content"]["records"].append({"id": id, **fields})


@action("Вилучити запис. Картки, що ним стали, вертаються на дошку.", "id", id=ID)
def remove_record(state, id):
    content = state["content"]
    content["records"].remove(find(state, "records", id))
    for c in content["cards"]:
        if c.get("record") == id:
            c["record"] = None
        if id in c.get("look", ()):
            c["look"].remove(id)


# ---------------- звіти

def _close(card: dict, report: dict) -> None:
    card.setdefault("reports", []).insert(0, {**report, "was": card["status"]})
    if card["status"] != "done":
        card.update(status="done", when=report["when"])


@action("Звіт про зроблене. З card одразу робить картку виконаною (назад: undo_report), без card лягає в нерозібрані.", "text",
        card=ID, **some(REPORT, "text", "who", "link", "photos", "kinds"))
def add_report(state, card=None, **fields):
    report = {"id": fresh(state, "r"), "when": now(), **fields}
    if card is not None:
        _close(find(state, "cards", card), report)
    else:
        state["content"]["inbox"] = [report] + (state["content"].get("inbox") or [])
    return {"id": report["id"]}


@action("Прив'язати нерозібраний звіт до картки: вона стає виконаною.", "report card", report=ID, card=ID)
def attach_report(state, report, card):
    content = state["content"]
    found = next((r for r in content.get("inbox") or () if r["id"] == report), None)
    if not found:
        raise Refused(f"звіту «{report}» нема серед нерозібраних")
    _close(find(state, "cards", card), found)
    content["inbox"].remove(found)


@action("Скасувати звіт картки: він іде в нерозібрані, картка вертається в попередній стан.", "report", report=ID)
def undo_report(state, report):
    content = state["content"]
    for card in content["cards"]:
        for i, r in enumerate(card.get("reports", ())):
            if r["id"] == report:
                del card["reports"][i]
                was = r.pop("was", "open")
                if i:  # пізніший звіт лишився, тож картка й далі виконана
                    card["reports"][i - 1]["was"] = was
                else:
                    card["status"] = was
                    if was != "done":
                        card.pop("when", None)
                content["inbox"] = [r] + (content.get("inbox") or [])
                return
    raise Refused(f"звіту «{report}» нема в жодної картки")


# ---------------- місця

@action("Розкласти дошку заново, щоб зв'язані картки стояли ближче. Місця карток зміняться, коди ні.")
def rearrange(state):
    state["memory"] = places.rearrange(state["content"], state["memory"])
