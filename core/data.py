"""Формат дошки: схема кожної речі, перевірка змісту й збирання даних для Board.start (README.md, «Формат»).

Стан дошки це {"content": зміст, "memory": сталі місця}: звичайний словник, який база зберігає як JSON.
"""

from __future__ import annotations

import re

from . import places

KEY = {"type": "string", "pattern": r"[a-z][a-z0-9_-]{0,39}"}
ID = {"type": "string", "pattern": r"[A-Za-z0-9_.-]{1,40}"}
WHO = {"type": ["integer", "string", "null"], "description": "id людини або null"}
NAME = {"type": "string", "minLength": 1}
TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
WHEN = {"type": "string", "description": "час ISO 8601"}
MARKDOWN = {"type": "string", "description": "Markdown: ## заголовок, списки, > вірш, | таблиця |, **жирне**, ``` код з кнопкою копіювання; своє: "
            "[[id запису]] речення (прив'язка), ! фраза, ![підпис](фото), [назва](https…) де лежить"}


def shape(required: str, **fields) -> dict:
    return {"type": "object", "properties": fields, "required": required.split(), "additionalProperties": False}


REPORT = shape("id", id=ID, who=WHO, when=WHEN, text=TEXT, link={"type": "string", "description": "https-посилання, звідки звіт"},
               photos={"type": "array", "items": {"type": ["string", "integer"]}}, kinds=TEXT, unclear={"type": "boolean"},
               was={"type": "string", "enum": ["open", "now", "done"]})  # was: стан картки до звіту, щоб його скасувати
DIR = shape("key name", key=KEY, name=NAME, color={"type": "string", "pattern": "#[0-9a-fA-F]{6}", "description": "#rrggbb"},
            mark={"type": "string", "pattern": r"\S{1,3}", "description": "дві букви для коду карток"},
            ideas={**TEXTS, "description": "пункти, ще не задачі"},
            # власне місце в кільці (side разом із place), тоді вся дошка кільцем; зазвичай не давати: місце вибирає й пам'ятає ядро
            side={"type": "string", "enum": ["top", "bottom", "left", "right", "centre"]}, place={"type": "integer", "minimum": 0},
            cols={"type": "integer", "minimum": 1}, spine={"type": "string", "enum": ["east", "west"]},
            apart={"type": "boolean", "description": "не частина міста: стоїть окремим блоком праворуч, без ліній і місця в SEATS"},
            block={**KEY, "description": "для apart: у якій рамці стоїть; назву рамці дає сторінка (options.zones)"},
    twin={"type": "boolean", "description": "друга площа вже наявного напрямку: своєї кнопки-фільтра не має"},
            course={"type": "object", "description": "для apart: картки стоять не сіткою, а лінією курсу (README.md, «Лінія курсу»)",
                    "additionalProperties": False, "required": ["groups"], "properties": {
                        "groups": TEXTS, "warn": TEXTS, "here": {"type": ["string", "null"]},
                        "dates": {"type": "array", "items": {
                            "type": "object", "additionalProperties": False, "required": ["date", "title"],
                            "properties": {"date": TEXT, "title": NAME, "after": {"type": ["string", "null"]}}}}}})
PERSON = shape("id name", id={"type": ["integer", "string"]}, name=NAME, photo={"type": "string", "description": "адреса фото"})
CARD = shape("id dir title status", id=ID, dir=KEY, title=NAME,
             status={"type": "string", "enum": ["open", "now", "done"], "description": "біла, жовта, зелена"}, who=WHO,
             text=MARKDOWN, place={"type": "string", "description": "де це фізично"},
             words={"type": "string", "description": "ключові слова: за ними шукають картку до звіту"},
             look={"type": "array", "items": ID, "description": "id записів «глянь в архіві», до трьох"},
             record={"type": ["string", "null"], "description": "id запису, яким картка стане в архіві"},
             part={"type": "string", "description": "дрібний підпис біля напрямку"},
             code={"type": "string", "description": "свій код замість «Сю 2.1»"}, when=WHEN,
             says={"type": "string", "description": "свої слова про стан цієї картки замість texts.states"},
             tone={"type": "string", "enum": ["", "bad", "no"],
                   "description": "bad: картка червона, щось не гаразд; no: закрита відмовою, в архіві днями станція перекреслена"},
             form={"type": "string", "enum": ["", "task"],
                   "description": "task: задача, а не питання чи дія: картка вужча, вища й фіолетова (закрита зелена)"},
             said={"type": "string", "description": "чим закрито, коротко: жирний підпис станції в архіві днями"},
             by={"type": "string", "enum": ["", "ses"], "description": "ses: закрите записала сесія, в архіві днями мала станція"},
             stop={"type": "integer", "minimum": 0, "description": "станція курсу: номер розділу в course.groups"},
             sub={"type": "string", "description": "рядок під назвою станції"},
             at={"type": "array", "items": ID, "description": "дія курсу: станції, від яких вона відходить (може жодної)"},
             reports={"type": "array", "items": REPORT})
LINK = shape("a b t", a=ID, b=ID, t={"type": "string", "enum": ["d", "s", "w"],
             "description": "d: a чекає на b; s: сильний зв'язок без порядку; w: слабкий"})
RECORD = shape("id dir title", id=ID, dir=KEY, title=NAME, lead={"type": "string", "description": "одне-два речення"},
               part={"type": "string", "description": "розділ"}, who={"type": "array", "items": PERSON["properties"]["id"]},
               facts={"type": "array", "items": TEXTS, "description": 'пари ["Тривалість", "25 хв"]'}, text=MARKDOWN)
CONTENT = shape("dirs people cards links records", dirs={"type": "array", "items": DIR}, people={"type": "array", "items": PERSON},
                cards={"type": "array", "items": CARD}, links={"type": "array", "items": LINK},
                records={"type": "array", "items": RECORD},
                inbox={"type": ["array", "null"], "items": REPORT, "description": "нерозібрані звіти; нема чи null: рамки на дошці нема"})

TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}


class Refused(ValueError):
    """Дію не виконано; текст пояснює людині чи LLM, що не так."""


def misfit(value, schema: dict, where: str = "") -> str:
    """Перша невідповідність схемі або ''. Уміє рівно те з JSON Schema, що вжито вище."""
    kinds = schema.get("type", [])
    kinds = [kinds] if isinstance(kinds, str) else kinds
    if not any(isinstance(value, TYPES[k]) and (k != "integer" or not isinstance(value, bool)) for k in kinds):
        return f"{where or 'дані'}: треба {' чи '.join(kinds)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{where}: буває {', '.join(map(str, schema['enum']))}"
    if isinstance(value, str):
        if len(value.strip()) < schema.get("minLength", 0):
            return f"{where}: не може бути порожнім"
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            return f"{where}: «{value}» не підходить під {schema['pattern']}"
    if "minimum" in schema and value < schema["minimum"]:
        return f"{where}: не менше ніж {schema['minimum']}"
    if isinstance(value, list) and "items" in schema:
        return next(filter(None, (misfit(v, schema["items"], f"{where}[{i}]") for i, v in enumerate(value))), "")
    if isinstance(value, dict) and "properties" in schema:
        dot = where + "." if where else ""
        for name in schema.get("required", ()):
            if name not in value:
                return f"{dot}{name}: бракує"
        for name, v in value.items():
            if name not in schema["properties"]:
                return f"{dot}{name}: такого поля нема"
            if found := misfit(v, schema["properties"][name], dot + name):
                return found
    return ""


def check(content: dict) -> list[str]:
    """Що не так зі змістом; порожньо, коли його можна показувати."""
    if found := misfit(content, CONTENT):
        return [found]
    out = []
    ids = {kind: [x["key" if kind == "dirs" else "id"] for x in content[kind]] for kind in ("dirs", "people", "cards", "records")}
    for kind, list_ in ids.items():
        out += [f"{kind}: «{i}» двічі" for i in dict.fromkeys(list_) if list_.count(i) > 1]
    if "ring" in ids["dirs"]:
        out.append("dirs: ключ «ring» зайнятий розкладкою")
    names = [" ".join(d["name"].split()).casefold() for d in content["dirs"]]
    out += [f"dirs: назва «{n}» двічі" for n in dict.fromkeys(names) if names.count(n) > 1]
    seats = [(d.get("side"), d.get("place")) for d in content["dirs"] if "side" in d or "place" in d]
    for side, place in dict.fromkeys(seats):
        if side is None or place is None:
            out.append("dirs: side і place даються лише разом")
        elif seats.count((side, place)) > 1:
            out.append(f"dirs: місце {side} {place} двічі")
        elif place >= {"left": 1, "right": 1, "centre": 2}.get(side, 1000):
            out.append(f"dirs: місця {side} {place} нема")
    known = {kind: set(list_) for kind, list_ in ids.items()}

    def lost(where: str, kind: str, *wanted) -> None:
        out.extend(f"{where}: «{i}» нема серед {kind}" for i in wanted if i is not None and i not in known[kind])

    courses = {d["key"]: d for d in content["dirs"] if "course" in d}
    stops = {(c["dir"], c["id"]) for c in content["cards"] if "stop" in c}
    for key, d in courses.items():
        if not d.get("apart"):
            out.append(f"напрямок {key}: course буває лише в apart")
        marked = [d["course"].get("here"), *(q.get("after") for q in d["course"].get("dates", ()))]
        out += [f"напрямок {key}: «{i}» нема серед станцій" for i in marked if i is not None and (key, i) not in stops]
    for c in content["cards"]:
        where = f"картка {c['id']}"
        if ("stop" in c or "at" in c) != (c["dir"] in courses) or "stop" in c and "at" in c:
            out.append(f"{where}: у курсі картка це або станція (stop), або дія (at), поза курсом жодна")
        elif "stop" in c and c["stop"] >= len(courses[c["dir"]]["course"]["groups"]):
            out.append(f"{where}: розділу {c['stop']} нема")
        out += [f"{where}: «{i}» нема серед станцій" for i in c.get("at", ()) if (c["dir"], i) not in stops]
        lost(where, "dirs", c["dir"])
        lost(where, "people", c.get("who"), *(r.get("who") for r in c.get("reports", ())))
        lost(where, "records", c.get("record"), *c.get("look", ()))
    for r in content["records"]:
        lost(f"запис {r['id']}", "dirs", r["dir"])
        lost(f"запис {r['id']}", "people", *r.get("who", ()))
        out += [f"запис {r['id']}: факт це пара [назва, значення]" for f in r.get("facts", ()) if len(f) != 2]
    for r in content.get("inbox") or ():
        lost(f"звіт {r['id']}", "people", r.get("who"))
    pairs = set()
    for q in content["links"]:
        lost("зв'язок", "cards", q["a"], q["b"])
        pair = frozenset((q["a"], q["b"]))
        if len(pair) == 1:
            out.append(f"зв'язок: картка {q['a']} сама з собою")
        elif pair in pairs:
            out.append(f"зв'язок: між {q['a']} і {q['b']} їх два")
        pairs.add(pair)
    if circle := _circle(content["links"]):
        out.append("картки чекають одна на одну по колу: " + ", ".join(circle))
    return out


def _circle(links: list[dict]) -> list[str]:
    """Картки, які ніколи не дочекаються: лишились після зняття всіх, хто ні на кого не чекає."""
    waits: dict[str, set[str]] = {}
    for q in links:
        if q["t"] == "d":
            waits.setdefault(q["a"], set()).add(q["b"])
            waits.setdefault(q["b"], set())
    while free := {i for i, on in waits.items() if not on}:
        waits = {i: on - free for i, on in waits.items() if i not in free}
    return sorted(waits)


def new(content: dict | None = None) -> dict:
    """Новий стан дошки зі змісту (без нього порожній)."""
    content = content or {"dirs": [], "people": [], "cards": [], "links": [], "records": [], "inbox": None}
    if found := check(content):
        raise Refused("; ".join(found))
    return {"content": content, "memory": places.sync(content, None)}


def view(state: dict, me=None) -> dict:
    """Дані для Board.start і Board.update: зміст плюс місця, коди й журнал. me: id того, хто дивиться."""
    content, memory = state["content"], state["memory"]
    cards = []
    for c in content["cards"]:
        kept = memory["cards"][c["id"]]
        cards.append({"code": {k: kept[k] for k in ("n", "step", "run")}, **c, "record": c.get("record") or kept["record"]})
        if c["status"] == "done" and "when" not in c and c.get("reports"):
            cards[-1]["when"] = c["reports"][0].get("when", "")
    return {"me": me, "dirs": [{**memory["seats"][d["key"]], "ideas": [], **d} for d in content["dirs"]],
            "people": content["people"], "cards": cards, "links": content["links"], "records": content["records"],
            "inbox": content.get("inbox"), "start": memory["start"] or {"cards": [], "links": []}, "log": memory["log"]}
