"""Дошки, на яких перевіряємо розкладку: проба з demo/ і похідні від неї, зроблені самими діями ядра.

    python -X utf8 -B -m core.tests.cases     # усі дошки одним JSON: їх читає look.mjs
"""

from __future__ import annotations

import json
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


def more() -> dict:
    """Чотирнадцять напрямків: зайві стають у нижній ряд, решта міста на місці."""
    state = demo()
    for key, name in (("extra", "Запрошення"), ("later", "На потім")):
        state, _ = core.perform(state, "add_dir", {"key": key, "name": name})
        state, card = core.perform(state, "add_card", {"dir": key, "title": "Нова картка", "after": ["c35"]})
        state, _ = core.perform(state, "add_card", {"dir": key, "title": "І наступна", "after": [card["id"]]})
    return state


CASES = {"demo": demo, "grown": grown, "few": few, "bare": bare, "more": more}

if __name__ == "__main__":
    print(json.dumps({name: core.view(make(), me=1) for name, make in CASES.items()}))
