"""Сталі місця: де на дошці напрямок, який у картки код («Сю 2.1»), що стоїть на дошці, а що вже в архіві.

Самі координати рахує map.js зі стартової укладки й журналу: ті самі дані дають ті самі місця, а нова картка чи новий
зв'язок старих карток не рухають. Усе це лежить у «пам'яті», звичайному словнику для JSON; база зберігає його цілим і не
розбирає. Правила кодів, журналу й архіву: README.md, «Сталі місця».
"""

from __future__ import annotations

import copy

# Місця напрямків у місті: бік, місце в ряду, колонок, з якого краю вулиця, колір, якщо свого не дали.
# Роздаємо по черзі; кому не вистачило, стає в кінець нижнього ряду, і решта міста не рухається.
SEATS = (
    ("top", 1, 3, "east", "#2f6fdb"),
    ("top", 2, 4, "east", "#8443cf"),
    ("top", 3, 3, "west", "#e0489f"),
    ("right", 0, 4, "west", "#ea7a0c"),
    ("bottom", 3, 3, "west", "#a08c00"),
    ("bottom", 2, 3, "west", "#3a9a3a"),
    ("bottom", 1, 4, "west", "#8b5a2b"),
    ("bottom", 0, 3, "east", "#0a9a97"),
    ("left", 0, 4, "east", "#cf2f2f"),
    ("top", 0, 3, "east", "#28408f"),
    ("centre", 0, 2, "west", "#6f7781"),
    ("centre", 1, 2, "east", "#7a1045"),
)
SPARE_COLORS = ("#4b6a88", "#7d5a9b", "#5f7a2e", "#a2522f", "#2f7f6b", "#94476b")
SEAT = ("side", "place", "cols", "spine", "color")


def empty() -> dict:
    """Пам'ять нової дошки."""
    return {"seats": {}, "cards": {}, "start": None, "log": []}


def sync(content: dict, memory: dict | None) -> dict:
    """Нова пам'ять, що наздогнала зміст. Кликати перед кожним показом і зберігати, якщо змінилась.

    Нові картки дістають код і місце, перенесені переходять у свій напрямок, закінчені ланцюжки, що стали записом, ідуть
    в архів, повернуті в роботу стають назад, вилучені сходять з дошки (і вертаються з тим самим кодом, якщо їх повернуть).
    """
    memory = copy.deepcopy(memory or empty())
    _seats(content["dirs"], memory["seats"])
    _cards(content, memory)
    return memory


# ---------------- напрямки

def _seats(dirs: list[dict], seats: dict[str, dict]) -> None:
    for key in seats.keys() - {d["key"] for d in dirs}:
        del seats[key]
    taken = {(s["side"], s["place"]) for s in seats.values()}
    taken |= {(d["side"], d["place"]) for d in dirs if "side" in d}  # своє місце названо в самих даних
    marks = {d.get("mark") or seats.get(d["key"], {}).get("mark") for d in dirs}
    for d in dirs:
        if d["key"] in seats:
            continue
        seat = next((s for s in SEATS if s[:2] not in taken), None)
        if seat is None:
            row = 1 + max((place for side, place in taken if side == "bottom"), default=-1)
            seat = ("bottom", row, 3, "west", SPARE_COLORS[row % len(SPARE_COLORS)])
        if "side" not in d:
            taken.add(seat[:2])
        letters = [c for c in d["name"] if c.isalnum()] or ["?"]
        pairs = [letters[0].upper() + c.lower() for c in letters[1:]] + [f"{letters[0].upper()}{n}" for n in range(1, 99)]
        mark = d.get("mark") or next(pair for pair in pairs if pair not in marks)
        marks.add(mark)
        seats[d["key"]] = {**dict(zip(SEAT, seat)), "mark": mark}


# ---------------- коди

def free_no(first: int, taken: list[tuple[int, int | None]]) -> int:
    """Наступний номер: ще не вживаний до 9, далі найдавніше звільнений, далі 10, 11, …; taken: [(номер, звільнено)]."""
    busy = {no for no, freed in taken if freed is None}
    freed: dict[int, int] = {}
    for no, when in taken:
        if when is not None:
            freed[no] = max(freed.get(no, 0), when)
    for no in range(first, 10):
        if no not in busy and no not in freed:
            return no
    if old := sorted((when, no) for no, when in freed.items() if no not in busy):
        return old[0][1]
    no = 10
    while no in busy:
        no += 1
    return no


def _coded(own: list[dict]) -> list[dict]:
    return [c for c in own if c["n"] is not None]


def _alone(own: list[dict]) -> tuple[int, int, int]:
    return 0, free_no(1, [(c["step"], c["freed"]) for c in _coded(own) if c["n"] == 0]), 0


def _new_chain(own: list[dict]) -> tuple[int, int, int]:
    coded = _coded(own)
    return (free_no(1, [(c["n"], c["freed"]) for c in coded if c["n"]]), 0,
            1 + max((c["run"] for c in coded), default=0))


def _next_step(own: list[dict], like: dict) -> tuple[int, int, int]:
    return like["n"], free_no(0, [(c["step"], c["freed"]) for c in _coded(own) if c["run"] == like["run"]]), like["run"]


def _chains(own: list[dict], waits: dict[str, list[str]]) -> list[list[dict]]:
    """Групи карток одного напрямку, пов'язані залежностями; порядок карток збережено."""
    inside = {c["id"]: c for c in own}
    near: dict[str, set[str]] = {i: set() for i in inside}
    for i in inside:
        for before in waits.get(i, ()):
            if before in inside:
                near[i].add(before)
                near[before].add(i)
    seen, found = set(), []
    for c in own:
        if c["id"] in seen:
            continue
        group, queue = {c["id"]}, [c["id"]]
        while queue:
            for other in near[queue.pop()] - group:
                group.add(other)
                queue.append(other)
        seen |= group
        found.append([q for q in own if q["id"] in group])
    return found


def _first_codes(own: list[dict], waits: dict[str, list[str]]) -> None:
    """Коди карток, які вже є: у ланцюжку крок за кроком від початку, гілки поспіль."""
    for chain in _chains(own, waits):
        if len(chain) == 1:
            chain[0]["n"], chain[0]["step"], chain[0]["run"] = _alone(own)
            continue
        ids, ready, last = {c["id"] for c in chain}, set(), None
        while len(ready) < len(chain):
            wave = [c for c in chain if c["id"] not in ready
                    and all(b in ready for b in waits.get(c["id"], ()) if b in ids)]
            for c in wave:
                c["n"], c["step"], c["run"] = _next_step(own, last) if last else _new_chain(own)
                last = c
                ready.add(c["id"])


# ---------------- картки

def _cards(content: dict, memory: dict) -> None:
    # про картку пам'ятаємо напрямок, код (n.step і котрий це ланцюжок run), freed (котра за чергою пішла з дошки) і record:
    # запис, який їй дістався від ланцюжка, коли свого вона не має
    told = {r["id"] for r in content["records"] if (r.get("text") or "").strip()}
    exists = {r["id"] for r in content["records"]}
    known = memory["cards"]
    cards: dict[str, dict] = {}
    for c in content["cards"]:
        was = known.get(c["id"], {})
        record = next((r for r in (c.get("record"), was.get("record")) if r in exists), None)
        cards[c["id"]] = {"id": c["id"], "area": c["dir"], "done": c["status"] == "done", "here": True, "placed": was.get("dir"),
                          **{k: was.get(k) for k in ("n", "step", "run", "freed")}, "record": record, "own": c.get("record"), "told": record in told}
    for i, was in known.items():  # вилучені: самої картки нема, але код іще її
        if i not in cards:
            cards[i] = {"id": i, "area": was["dir"], "done": False, "here": False, "placed": was["dir"],
                        **{k: was[k] for k in ("n", "step", "run", "freed")}, "record": None, "own": None, "told": False}
    if not any(c["here"] for c in cards.values()) and memory["start"] is None:
        return
    waits: dict[str, list[str]] = {}
    for q in content["links"]:
        if q["t"] == "d":
            waits.setdefault(q["a"], []).append(q["b"])
    steps: list[dict] = []
    began = memory["start"] is not None

    def home(area: str) -> list[dict]:
        return [c for c in cards.values() if c["placed"] == area]

    def before(card: dict) -> dict | None:
        """Картка того самого напрямку, на яку ця чекає і яка зараз на дошці."""
        return next((cards[i] for i in waits.get(card["id"], ()) if cards[i]["placed"] == card["area"]
                     and cards[i]["freed"] is None), None)

    def stand(card: dict) -> None:
        near = before(card)
        steps.append({"dir": card["area"], "add": card["id"], **({"near": near["id"]} if near else {})})

    def after_last() -> int:
        return 1 + max((c["freed"] for c in cards.values() if c["freed"] is not None), default=0)

    if not began:  # перша звірка: усе, що є, стає стартовою укладкою
        for card in cards.values():
            card["placed"] = card["area"]
        for area in dict.fromkeys(c["area"] for c in cards.values()):
            _first_codes(home(area), waits)

    for card in cards.values():
        if not card["here"] and card["freed"] is None:  # вилучили
            card["freed"] = after_last()
            steps.append({"dir": card["placed"], "finish": [card["id"]]})
        elif card["placed"] is not None and card["placed"] != card["area"]:  # перенесли в інший напрямок
            if card["freed"] is None:
                steps.append({"dir": card["placed"], "finish": [card["id"]]})
            card.update(placed=None, n=None, step=None, run=None, freed=None)

    batches: dict[int, list[dict]] = {}
    for card in cards.values():
        if card["freed"] is not None and card["here"]:
            batches.setdefault(card["freed"], []).append(card)
    for batch in batches.values():  # картку повернули в роботу чи запис прибрали: увесь ланцюжок знову на дошці
        if all(c["done"] and c["told"] for c in batch):
            continue
        for card in batch:
            own = home(card["area"])
            taken = any(c["freed"] is None and (c["n"], c["step"]) == (card["n"], card["step"]) for c in own)
            chain_taken = card["n"] and any(c["freed"] is None and c["n"] == card["n"] and c["run"] != card["run"]
                                            for c in own)
            card["freed"] = None
            if taken or chain_taken:
                card.update(placed=None, n=None, step=None, run=None)
            else:
                stand(card)

    for card in cards.values():  # нові (і ті, що втратили код вище)
        if card["n"] is None:
            own, near = home(card["area"]), before(card)
            if near is None:
                code = _alone(own)
            else:
                chain = next(g for g in _chains([c for c in own if c["freed"] is None], waits) if near in g)
                root = next((c for c in [near, *chain] if c["n"]), None)
                code = _next_step(own, root) if root else _new_chain(own)
            stand(card)
            card["placed"] = card["area"]
            card["n"], card["step"], card["run"] = code

    for area in dict.fromkeys(c["placed"] for c in cards.values()):
        for chain in _chains([c for c in home(area) if c["freed"] is None], waits):
            mate = next((c for c in chain if c["told"]), None)
            # картка йде в архів з усім ланцюжком і лише тоді, коли там уже є що прочитати
            if not mate or any(not c["done"] or c["record"] and not c["told"] for c in chain):
                continue
            last = after_last()
            for card in chain:
                card["freed"] = last
                card["record"] = card["record"] or mate["record"]
            steps.append({"dir": area, "finish": [c["id"] for c in chain]})

    memory["cards"] = {i: {"dir": c["placed"], **{k: c[k] for k in ("n", "step", "run", "freed")},
                           "record": None if c["own"] else c["record"]} for i, c in cards.items()}
    if began:
        memory["log"] += steps
    else:  # стартова укладка вже враховує все, що сталося до неї
        _begin(content, memory)


def _begin(content: dict, memory: dict) -> None:
    """Записати все, що стоїть на дошці, як стартову укладку: журнал починається спочатку."""
    stands = [c["id"] for c in content["cards"] if memory["cards"][c["id"]]["freed"] is None]
    ids = set(stands)
    memory["start"] = {"cards": [{"id": i, "dir": memory["cards"][i]["dir"]} for i in stands],
                       "links": [{k: q[k] for k in "abt"} for q in content["links"] if q["a"] in ids and q["b"] in ids]}
    memory["log"] = []


def rearrange(content: dict, memory: dict | None) -> dict:
    """Розкласти дошку заново, щоб зв'язані стояли ближче. Місця міняються, коди ні."""
    memory = sync(content, memory)
    _begin(content, memory)
    return memory
