"""Файл курсу `kurs.md`: порядок тем, дії, дати й «ти тут». Веде його оркестратор курсу, тут лише читаємо.

    # Назва курсу
    картки: stars            тека в теці знань; типово така, як тека курсу
    тут: comets              тема, на якій зараз стоїмо
    теми: topics.md          узяти розділи й теми з готового списку («## Розділ», «- Назва: пояснення»)

    ## Розділ
    - sun                    ключ це назва файла картки знань: назву й стан беремо з неї
    - comets: Комети         своя назва (картки може ще не бути)
    - Назва теми             без картки теж можна

    ## Дії
    - Що зробити [sun, comets]

    ## Дати
    - 05.03.2031 Залік [sun]

Рядок із «>» це примітка. Незрозумілий рядок не губиться мовчки: він потрапляє в problems, його видно на дошці й у
перевірці. Решта файла читається далі, тож неповні дані, перестановки, нові й прибрані теми нічого не ламають.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

FILE = "kurs.md"
HEADS = ("картки", "тут", "теми")
ACTIONS, DATES, LOOSE = "Дії", "Дати", "Ще не розкладено"
KEYED = re.compile(r"([a-z0-9][a-z0-9-]*)(?:\s*:\s+(.*))?")
DATE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s+(.+)")
TIED = re.compile(r"\s*\[([^\[\]]*)\]\s*$")


def _hash(text: str) -> str:
    return hashlib.sha1(text.casefold().encode("utf-8")).hexdigest()[:8]


def _text(path: Path, problems: list[str]) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        problems.append(f"{path.name}: не в UTF-8")
        return raw.decode("utf-8-sig", errors="replace")


def _lines(text: str):
    """Значущі рядки з номерами: без порожніх, приміток «>» і <!-- -->."""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    for n, line in enumerate(text.splitlines(), 1):
        if (line := line.strip()) and not line.startswith(">"):
            yield n, line


def _item(text: str) -> dict:
    """«ключ», «ключ: Назва» чи «Назва: пояснення»."""
    if m := KEYED.fullmatch(text):
        return {"key": m[1], "title": (m[2] or "").strip(), "about": ""}
    title, _, about = text.partition(": ")
    title = title.strip().rstrip(".")
    return {"key": "t-" + _hash(title), "title": title, "about": about.strip().rstrip(".")}


def _sections(shown: str, concepts: list[str]) -> str:
    return f"{shown}: " + ", ".join(dict.fromkeys(c.split(":")[0].strip() for c in concepts))


def _topic(item: dict, card: dict | None) -> dict:
    """Стан і підписи теми: усе з картки знань, руками стан ніде не пишуть."""
    if not card:
        return {"key": item["key"], "name": item["title"] or item["key"], "status": "open", "says": "ще не брався",
                "sub": item["about"] or "ще не брався", "text": item["about"]}
    status, says = card["shown"]
    sub = (_sections("плутаєш", card["gaps"]) if card["gaps"]
           else _sections("знаєш", card["knows"]) if card["knows"] else says)
    return {"key": item["key"], "name": item["title"] or card["name"], "status": status, "says": says, "sub": sub,
            "text": card["text"]}


def read(folder: Path, cards_of) -> dict:
    """Один курс. cards_of(тека знань) → {ключ: картка} чи None, коли такої теки нема."""
    problems: list[str] = []
    name, head, section = "", {}, None
    groups: list[tuple[str, list[dict]]] = []
    actions: list[tuple[int, str, list[str]]] = []
    dates: list[tuple[int, str, str, list[str]]] = []

    def group(title: str) -> list[dict]:
        for g, items in groups:
            if g == title:
                return items
        groups.append((title, []))
        return groups[-1][1]

    for n, line in _lines(_text(folder / FILE, problems)):
        where = f"рядок {n}"
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.startswith("# "):
            name = name or line[2:].strip()
        elif section is None:
            key, colon, value = line.partition(":")
            if colon and key.strip() in HEADS:
                head[key.strip()] = value.strip()
            else:
                problems.append(f"{where}: не зрозуміло «{line[:60]}»")
        elif not line.startswith("- ") or not line[2:].strip():
            problems.append(f"{where}: не зрозуміло «{line[:60]}»")
        else:
            body, refs = line[2:].strip(), []
            if section in (ACTIONS, DATES):
                if m := TIED.search(body):
                    body, refs = body[:m.start()].strip(), [r.strip() for r in m[1].split(",") if r.strip()]
            if section == ACTIONS:
                if body.lower().startswith("[x]"):      # зроблене: на дошку не йде
                    continue
                if body := body.removeprefix("[ ]").strip():
                    actions.append((n, body, refs))
            elif section == DATES:
                m = DATE.fullmatch(body)
                try:
                    day = dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat() if m else ""
                except ValueError:
                    day = ""
                if day:
                    dates.append((n, day, m[4].strip(), refs))
                else:
                    problems.append(f"{where}: дата має бути «ДД.ММ.РРРР назва»")
            else:
                group(section).append({**_item(body), "n": n})

    extra: list[tuple[str, list[dict]]] = []
    if listed := head.get("теми"):
        source = folder / listed
        if source.is_file():
            part = None
            for n, line in _lines(_text(source, problems)):
                if line.startswith("## "):
                    part = line[3:].strip()
                elif part and line.startswith("- ") and line[2:].strip():
                    if not extra or extra[-1][0] != part:
                        extra.append((part, []))
                    extra[-1][1].append({**_item(line[2:].strip()), "n": n})
        else:
            problems.append(f"теми: нема файла «{listed}»")

    science = head.get("картки") or folder.name
    cards = cards_of(science)
    if "картки" in head and cards is None:
        problems.append(f"картки: нема теки знань «{science}»")
    seen: dict[str, str] = {}       # ключ → назва
    names, topics = [], []
    for title, items in extra + groups:
        for item in items:
            if item["key"] in seen:
                problems.append(f"рядок {item['n']}: тема «{item['key']}» двічі")
                continue
            card = (cards or {}).get(item["key"])
            if not card and not item["title"]:
                problems.append(f"рядок {item['n']}: нема картки «{item['key']}», дай назву: «- {item['key']}: Назва»")
            if title not in names:
                names.append(title)
            topics.append({**_topic(item, card), "group": names.index(title)})
            seen[item["key"]] = topics[-1]["name"]
    if loose := [key for key in cards or {} if key not in seen]:     # нова картка знань з'являється сама
        names.append(LOOSE)
        for key in loose:
            topics.append({**_topic({"key": key, "title": "", "about": ""}, cards[key]), "group": len(names) - 1})
            seen[key] = topics[-1]["name"]

    by_name = {title.casefold(): key for key, title in seen.items()}

    def keys(n: int, refs: list[str]) -> list[str]:
        found = []
        for ref in refs:
            if key := ref if ref in seen else by_name.get(ref.casefold()):
                found.append(key)
            else:
                problems.append(f"рядок {n}: нема теми «{ref}»")
        return list(dict.fromkeys(found))

    here = head.get("тут", "")
    at = here if here in seen else by_name.get(here.casefold())
    if here and not at:
        problems.append(f"тут: нема теми «{here}»")
    if not topics:
        problems.append("нема жодної теми")
    done, used = [], set()
    for n, text, refs in actions:
        key = "a-" + _hash(text)
        if key not in used:
            used.add(key)
            done.append({"key": key, "text": text, "topics": keys(n, refs)})
    return {"key": folder.name, "name": name or folder.name, "science": science, "groups": names, "topics": topics,
            "actions": done, "here": at or None, "problems": problems,
            "dates": sorted(({"date": day, "title": title, "after": next(iter(keys(n, refs)), None)}
                             for n, day, title, refs in dates), key=lambda d: d["date"])}


def folders(root: Path) -> list[Path]:
    """Теки курсів із kurs.md. Архіви й службові («_…», «.…») не беремо: закритий курс сам зникає з дошки."""
    return [p for p in sorted(root.iterdir()) if p.is_dir() and not p.name.startswith(("_", ".")) and (p / FILE).is_file()]
