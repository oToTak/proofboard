"""Дошки, на яких перевіряємо розкладку: проба з demo/ і похідні від неї, зроблені самими діями ядра.

    python -X utf8 -B -m core.tests.cases     # усі дошки одним JSON: їх читає look.mjs
"""

from __future__ import annotations

import json
from functools import cache, partial
from pathlib import Path

import core

DEMO = Path(__file__).resolve().parents[1] / "demo"


def demo() -> dict:
    return core.new(json.loads((DEMO / "content.json").read_text(encoding="utf-8")))


def grown() -> dict:
    """Дошка, що пожила: у кожен напрямок додали карток, одні ланцюжки закрили, картку перенесли, іншу вилучили."""
    state = demo()

    def do(name: str, **args):
        nonlocal state
        state, answer = core.perform(state, name, args)
        return answer

    for n, d in enumerate(state["content"]["dirs"]):
        stands = [c["id"] for c in state["content"]["cards"]
                  if c["dir"] == d["key"] and state["memory"]["cards"][c["id"]]["freed"] is None]
        first = do("add_card", dir=d["key"], title="Додана після першої", after=stands[:1])["id"]
        second = do("add_card", dir=d["key"], title="Іще одна", after=[first])["id"]
        do("add_card", dir=d["key"], title="Окрема")
        if n % 3 == 0:
            do("add_card", dir=d["key"], title="Гілка вбік", after=[first])
        if n % 2:
            do("link", a=second, b="c26", t="s")
        if n % 4 == 1:
            for i in stands[-2:]:
                do("add_report", card=i, text="Зроблено.")
    do("change_card", id="c30", dir="story")
    do("remove_card", id="c104")
    for i in ("c97", "c98", "c99"):
        do("change_card", id=i, status="done")
    for n in range(7):
        do("add_report", text=f"Нерозібране {n + 1}", who=1 + n % 6)
    return state


def few() -> dict:
    """По одній картці на напрямок, без людей, архіву й нерозібраних."""
    dirs = [{k: d[k] for k in ("key", "name", "mark")} for d in demo()["content"]["dirs"]]
    cards = [{"id": f"c{n}", "dir": d["key"], "title": "Єдина картка", "status": ("open", "now", "done")[n % 3]}
             for n, d in enumerate(dirs)]
    links = [{"a": "c0", "b": "c4", "t": "d"}, {"a": "c5", "b": "c4", "t": "d"}, {"a": "c8", "b": "c3", "t": "s"}]
    return core.new({"dirs": dirs, "people": [], "cards": cards, "links": links, "records": []})


def bare() -> dict:
    """Самі напрямки."""
    return core.new({"dirs": few()["content"]["dirs"], "people": [], "cards": [], "links": [], "records": []})


def branchy() -> dict:
    """Кільце, де ліворуч і праворуч ланцюжок із п'ятьох гілок: вищий за площу, яка росте лише вбік."""
    content = few()["content"]
    for key in (content["dirs"][3]["key"], content["dirs"][8]["key"]):
        content["cards"] += [{"id": f"{key}-{i}", "dir": key, "title": "Гілка", "status": "open"} for i in range(6)]
        content["links"] += [{"a": f"{key}-{i}", "b": f"{key}-0", "t": "d"} for i in range(1, 6)]
    return core.new(content)


def more() -> dict:
    """Чотирнадцять напрямків: зайві стають у нижній ряд, решта міста на місці."""
    state = demo()
    for key, name in (("extra", "Запрошення"), ("later", "На потім")):
        state, _ = core.perform(state, "add_dir", {"key": key, "name": name})
        state, card = core.perform(state, "add_card", {"dir": key, "title": "Нова картка", "after": ["c35"]})
        state, _ = core.perform(state, "add_card", {"dir": key, "title": "І наступна", "after": [card["id"]]})
    return state


NAMES = ("Сад", "Кухня", "Кав'ярня", "Бібліотека казок", "Горище", "Майстерня", "Пошта", "Нічний цирк", "Човни", "Маяк", "Обсерваторія",
         "Поїзди", "Ярмарок", "Музей", "Льодовий палац", "Телеграф", "Млин", "Пасіка", "Театр тіней", "Гончарня", "Порт", "Оранжерея",
         "Каруселі", "Друкарня", "Зоряний клуб", "Пекарня", "Водоспад", "Аптека", "Повітряні кулі", "Годинникар", "Стадіон", "Ліс",
         "Музична школа", "Кузня", "Акваріум", "Ферма", "Кіно просто неба", "Скарбниця", "Міст", "Вокзал")
CARDS = (1, 5, 1, 3, 0, 4, 1, 3, 2, 9, 0, 2, 5, 1, 4, 1)  # скільки карток у напрямках по черзі: є і порожні, і один великий


def grow(state: dict, lone: bool = False) -> dict:
    """Місто дістає наступний напрямок із NAMES: ланцюжки по три картки, стрілки й лінії до попередніх напрямків, інколи архів.

    lone: одна картка, і вона чекає на картку попереднього напрямку.
    """
    n = len(state["content"]["dirs"])
    before = [c["id"] for c in state["content"]["cards"]]

    def do(action: str, **args):
        nonlocal state
        state, answer = core.perform(state, action, args)
        return answer

    do("add_dir", key=f"d{n}", name=NAMES[n], ideas=["Пофарбувати паркан", "Спитати сусідів"] if n % 5 == 1 else [])
    own = []
    for i in range(1 if lone else CARDS[n % len(CARDS)]):
        own.append(do("add_card", dir=f"d{n}", title=f"Справа {i + 1}: перевірити й полагодити", status=("open", "now", "done")[(n + i) % 3],
                      after=own[-1:] if i % 3 else before[-1:] if lone else [])["id"])
        if before and i % 2 == 0 and not lone:
            do("link", a=own[-1], b=before[-1 - (7 * n + 5 * i) % min(9, len(before))], t="dsdw"[(n + i) % 4])
    for i in range(0 if lone else (0, 1, 0, 3, 0, 2)[n % 6]):
        do("put_record", id=f"d{n}-{i}", dir=f"d{n}", title=f"Як було {i + 1}", text="Давно й добре.")
    return state


@cache
def growth(lone: bool = False) -> list[dict]:
    """Те саме місто, поки в ньому 1, 2 … 40 напрямків: щоразу додали один."""
    state, out = core.new({"dirs": [], "people": [], "cards": [], "links": [], "records": [], "inbox": None if lone else []}), []
    for _ in NAMES:
        out.append(state := grow(state, lone))
    return out


def city(n: int, lone: bool = False) -> dict:
    """Місто з n напрямків, яке показали вперше вже таким."""
    return core.new(growth(lone)[n - 1]["content"])


CASES = {"demo": demo, "grown": grown, "few": few, "bare": bare, "more": more, "branchy": branchy,
         **{f"city{n}": partial(city, n) for n in (1, 2, 3, 5, 8, 10, 11, 13, 16, 20, 30, 40)},
         **{f"lonely{n}": partial(city, n, True) for n in (2, 6, 12, 30, 40)}}

if __name__ == "__main__":
    print(json.dumps({"boards": {name: core.view(make(), me=1) for name, make in CASES.items()}, 
                      "growth": {"місто": [core.view(s) for s in growth()], "по одній картці": [core.view(s) for s in growth(True)]},
                      "sizes": [core.view(city(n, lone)) for lone in (False, True) for n in range(1, len(NAMES) + 1)]}))
