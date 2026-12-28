"""Сталі місця: де на дошці напрямок, який у картки код («Сю 2.1»), що стоїть на дошці, а що вже в архіві.

Самі координати рахує map.js зі стартової укладки й журналу: ті самі дані дають ті самі місця, а нова картка чи новий
зв'язок старих карток не рухають. Усе це лежить у «пам'яті», звичайному словнику для JSON; база зберігає його цілим і не
розбирає. Правила кодів, журналу й архіву: README.md, «Сталі місця».
"""

from __future__ import annotations

import copy
from colorsys import hls_to_rgb
from itertools import chain, count

# Міст два (map.js, «МІСТО»). Кільце: дошка, яку вперше показали з 12–14 напрямками; місця роздаємо за списком SEATS: бік, місце
# в ряду, колонок, з якого краю вулиця, колір, якщо свого не дали; кому не вистачило, стає праворуч у нижньому ряду.
# Квартали: решта, будь-скільки напрямків. Колонки порожніх місць кільця знає і map.js (CITY).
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
RING = range(12, 15)
SPARE_COLORS = ("#2f7f6b", "#94476b", "#4b6a88", "#7d5a9b", "#5f7a2e", "#a2522f")  # від тринадцятого; далі _color
SEAT = ("side", "place", "cols", "spine")


def empty() -> dict:
    """Пам'ять нової дошки."""
    return {"seats": {}, "cards": {}, "start": None, "log": []}


def sync(content: dict, memory: dict | None) -> dict:
    """Нова пам'ять, що наздогнала зміст. Кликати перед кожним показом і зберігати, якщо змінилась.

    Нові картки дістають код і місце, перенесені переходять у свій напрямок, закінчені ланцюжки, що стали записом, ідуть
    в архів, повернуті в роботу стають назад, вилучені сходять з дошки (і вертаються з тим самим кодом, якщо їх повернуть).
    """
    memory = copy.deepcopy(memory or empty())
    _cards(content, memory)
    _seats(content, memory)
    return memory


# ---------------- напрямки

def _seats(content: dict, memory: dict, anew: bool = False) -> None:
    """Кожному напрямку без місця дати місце, дві букви й колір. Хто місце має, лишається на ньому. anew: усіх заново в квартали."""
    dirs, seats = content["dirs"], memory["seats"]
    for key in seats.keys() - {d["key"] for d in dirs}:
        del seats[key]
    for d in dirs:  # окремі (apart) місця в місті не мають: лише букви й колір
        if d.get("apart"):
            was = seats.get(d["key"], {})
            seats[d["key"]] = {k: was[k] for k in ("color", "mark") if k in was}
    apart = [d["key"] for d in dirs if d.get("apart")]
    town = [d for d in dirs if not d.get("apart")]
    own = {(d["side"], d["place"]) for d in town if "side" in d}  # своє місце названо в самих даних: воно головніше і буває лише в кільці
    seated = {k: s for k, s in seats.items() if "side" in s and k not in apart}
    ring = bool(own) or not anew and (any("street" not in s for s in seated.values()) if seated else len(town) in RING)
    stay = {} if anew else {d["key"]: _at(seated[d["key"]]) for d in town if d["key"] in seated and ("street" not in seated[d["key"]]) == ring
            and ("side" in d or _at(seated[d["key"]]) not in own)}
    taken = own | {at for d in town if "side" not in d and (at := stay.get(d["key"]))}
    if not ring:  # широка площа займає два місця поспіль
        taken |= {(at[0], at[1] + 1, at[2]) for key, at in stay.items() if seats[key]["cols"] > 2}
    marks = {d.get("mark") or seats.get(d["key"], {}).get("mark") for d in dirs}
    colors = {d.get("color") or seats.get(d["key"], {}).get("color") for d in dirs}
    for d in dirs:
        if d["key"] in stay:
            continue
        was = seats.get(d["key"], {})  # місце міняється, а букви й колір лишаються
        if d["key"] in apart:
            seat = {}
        else:
            seat = dict(zip(SEAT, _ring_seat(taken))) if ring else _street_seat(taken, _wide(d["key"], content, memory))
            if "side" not in d:
                taken.add(_at(seat))
        letters = [c for c in d["name"] if c.isalnum()] or ["?"]
        pairs = chain((letters[0].upper() + c.lower() for c in letters[1:]), (f"{letters[0].upper()}{n}" for n in count(1)))
        mark = d.get("mark") or was.get("mark") or next(pair for pair in pairs if pair not in marks)
        usual = next((s[4] for s in SEATS if ring and seat and s[:2] == _at(seat)), None)
        color = was.get("color") or usual or _color(colors)
        marks.add(mark)
        colors.add(color)
        seats[d["key"]] = {**seat, "color": color, "mark": mark}


def _at(seat: dict) -> tuple:
    return (seat["side"], seat["place"], *([seat["street"]] if "street" in seat else []))


def _ring_seat(taken: set[tuple]) -> tuple:
    """Перше вільне в кільці; понад дванадцять: двоє праворуч у нижньому ряду, далі у верхньому, поки ряди не зрівняються."""
    top, bottom = (1 + max((at[1] for at in taken if at[0] == side), default=-1) for side in ("top", "bottom"))
    spare = ("top", top, 3, "west") if bottom > 5 and top < bottom else ("bottom", bottom, 3, "west")
    return next((s[:4] for s in SEATS if s[:2] not in taken), spare)


def _street_seat(taken: set[tuple], wide: bool) -> dict:
    """Перше вільне в кварталах: місто росте квадратом, спершу новий ряд, тоді по одному місцю праворуч у кожному ряду.

    Ряди 0 і 1 обабіч вулиці 0, ряди 2 і 3 обабіч вулиці 1 і так далі. Проспект іде перед кожним місцем 2, 5, 8 …
    Вулиця площі (spine) згори й знизу з різних боків, тоді лінії двох площ, що стоять одна проти одної, не злипаються.
    Широка площа займає два місця, між якими нема проспекту.
    """
    for size in count(1):
        for place, row in [(p, size - 1) for p in range(size)] + [(size - 1, r) for r in range(size - 1)]:
            seat = {"side": ("top", "bottom")[row % 2], "place": place, "cols": 4 if wide else 2,
                    "spine": "west" if (place % 3 == 2) == (row % 2 == 0) else "east", "street": row // 2}
            beside = (seat["side"], place + 1, seat["street"])
            if _at(seat) in taken or wide and (place % 3 not in ((0, 2), (0,))[row % 2] or beside in taken):
                continue
            if wide:
                taken.add(beside)
            return seat


def _wide(key: str, content: dict, memory: dict) -> bool:
    """Чи треба площі чотири колонки: понад чотири картки на дошці або ланцюжок із трьох."""
    ids = {i for i, c in memory["cards"].items() if c["dir"] == key and c["freed"] is None}
    waits = {i: [q["b"] for q in content["links"] if q["t"] == "d" and q["a"] == i and q["b"] in ids] for i in ids}
    return len(ids) > 4 or any(waits[b] for before in waits.values() for b in before)


def _color(used: set[str]) -> str:
    """Колір, якого ще нема: спершу з готових, далі найдальший від усіх ужитих."""
    if ready := next((c for c in (*(s[4] for s in SEATS), *SPARE_COLORS) if c not in used), None):
        return ready
    parts = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in used if c]
    tones = [[round(255 * v) for v in hls_to_rgb(hue / 36, light, 0.6)] for light in (0.3, 0.4, 0.5) for hue in range(36)]
    best = max(tones, key=lambda t: min(sum(w * (a - b) ** 2 for w, a, b in zip((3, 4, 2), t, p)) for p in parts))
    return "#" + "".join(f"{v:02x}" for v in best)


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
    """Розкласти дошку заново, щоб зв'язані стояли ближче. Місця міняються, коди, букви й кольори ні.

    Напрямки в кварталах теж дістають місця заново: без дірок від прибраних і завширшки під свої картки.
    """
    memory = sync(content, memory)
    _begin(content, memory)
    if sum(not d.get("apart") for d in content["dirs"]) not in RING or any("street" in s for s in memory["seats"].values()):
        _seats(content, memory, anew=True)
    return memory
