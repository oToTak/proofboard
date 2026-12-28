"""Навчання на карті. Курс із файлом kurs.md стає лінією: теми це станції за порядком програми (course.py). Решта
знань лежить як була: наука це площа, тема це точка з кольором того, наскільки її знаєш. Не задачі: без кнопок і лічби.

    python bot/uni.py <тека знань> [--courses <тека курсів>] | python3 bot/board.py uni     (друга команда там, де база)
    python bot/uni.py <тека знань> --check                                                  (перевірити файли курсів)

Тека знань: <наука>/<тема>.md з назвою «# …» і розділами «## Як розумію», «## Знає», «## Чув», «## Не знає або плутає».
Тека курсів типово `uni` на три рівні вище теки знань (там, де вона є). Обидві лише читаємо. База тримає знімок
(kv "uni"), який щоразу замінюється цілим, руками його не правлять.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import course

NAMES = {"ai": "ШІ", "electronics": "Електроніка", "math": "Математика", "physics": "Фізика",
         "probability": "Ймовірність", "programming": "Програмування", "robotics": "Робототехніка"}
SECTIONS = ("Як розумію", "Знає", "Чув", "Не знає або плутає")
# стан теми → колір точки й слова на картці
STATES = {"gap": ("now", "є що розібрати"), "known": ("done", "знаєш"), "heard": ("open", "лише чув")}


def topic(text: str) -> dict:
    name, sections, current = "", {s: [] for s in SECTIONS}, ""
    for line in text.splitlines():
        if line.startswith("# "):
            name = line[2:].strip()
        elif line.startswith("## "):
            current = line[3:].strip()
        elif line.startswith("- ") and current in sections:
            sections[current].append(line[2:].strip())
    own, knows, heard, gaps = (sections[s] for s in SECTIONS)
    state = "gap" if gaps else "known" if own or knows else "heard"
    count = " · ".join(f"{word} {len(rows)}" for word, rows in
                       (("знаєш", knows), ("чув", heard), ("плутаєш", gaps)) if rows)
    body = "\n\n".join(f"## {s}\n" + "\n".join(f"- {row}" for row in sections[s]) for s in SECTIONS if sections[s])
    return {"name": name, "state": state, "count": count, "text": body}


def cards_of(root: Path, science: str) -> dict | None:
    """Картки знань однієї теки для файла курсу; None: такої теки нема."""
    folder = root / science
    if not folder.is_dir():
        return None
    out = {}
    for f in sorted(folder.glob("*.md")):
        text = f.read_text(encoding="utf-8", errors="replace")
        found, part = {"Знає": [], "Не знає або плутає": []}, ""
        for line in text.splitlines():
            if line.startswith("## "):
                part = line[3:].strip()
            elif line.startswith("- ") and part in found:
                found[part].append(line[2:].strip())
        if (t := topic(text))["name"]:
            out[f.stem] = {"name": t["name"], "shown": STATES[t["state"]], "text": t["text"],
                           "knows": found["Знає"], "gaps": found["Не знає або плутає"]}
    return out


def courses(root: Path, knowledge: Path) -> list[dict]:
    out = []
    for folder in course.folders(root):
        try:
            out.append(course.read(folder, lambda science: cards_of(knowledge, science)))
        except OSError as e:        # один зламаний курс не ховає решту
            out.append({"key": folder.name, "name": folder.name, "science": folder.name, "groups": [], "topics": [],
                        "actions": [], "dates": [], "here": None, "problems": [f"не читається: {type(e).__name__}"]})
    return out


def read(root: Path, skip: tuple[str, ...] = ("other",)) -> dict:
    areas = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and p.name not in skip):
        topics = [{"key": f.stem, **topic(f.read_text(encoding="utf-8"))} for f in sorted(folder.glob("*.md"))]
        if topics := [t for t in topics if t["name"]]:
            areas.append({"key": folder.name, "name": NAMES.get(folder.name, folder.name), "topics": topics})
    return {"areas": areas}


def _slug(*parts: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", "-".join(("u", *parts)).lower())[:40]


def _lines(data: dict) -> tuple[list[dict], list[dict]]:
    """Курси → напрямки з «course» і картки: станції (stop) та дії (at)."""
    dirs, cards = [], []
    for c in data.get("courses", []):
        key = _slug("c", c["key"])
        ids = {t["key"]: _slug("c", c["key"], t["key"]) for t in c["topics"]}
        if len(set(ids.values())) < len(ids):       # задовгі ключі обрізались до того самого
            ids = {t: f"{v[:31]}-{i}" for i, (t, v) in enumerate(ids.items())}
        dirs.append({"key": key, "name": f"Уні · {c['name']}", "apart": True, "course": {
            "groups": c["groups"], "here": ids.get(c["here"]), "warn": c["problems"],
            "dates": [{"date": d["date"], "title": d["title"], "after": ids.get(d["after"])} for d in c["dates"]]}})
        for n, t in enumerate(c["topics"], 1):
            cards.append({"id": ids[t["key"]], "dir": key, "title": t["name"], "status": t["status"], "says": t["says"],
                          "sub": t["sub"], "text": t["text"], "stop": t["group"], "code": str(n),
                          "part": c["groups"][t["group"]]})
        for a in c["actions"]:
            cards.append({"id": _slug("c", c["key"], a["key"]), "dir": key, "title": a["text"], "status": "open",
                          "says": "зробити", "code": "дія", "at": [ids[t] for t in a["topics"]]})
    return dirs, cards


def shown(data: dict, only: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Знімок → напрямки й картки ядра. only: які науки показувати (теки); порожньо: усі. Курси показуємо завжди."""
    dirs, cards = _lines(data)
    taken = {c["science"] for c in data.get("courses", [])}     # ця наука вже стоїть лінією
    for area in data["areas"]:
        if area["key"] in taken or only and area["key"] not in only:
            continue
        dirs.append({"key": _slug(area["key"]), "name": f"Уні · {area['name']}", "apart": True})
        for t in area["topics"]:
            status, says = STATES[t["state"]]
            cards.append({"id": _slug(area["key"], t["key"]), "dir": _slug(area["key"]), "title": t["name"],
                          "status": status, "says": says, "part": t["count"], "text": t["text"]})
    return dirs, cards


def report(found: list[dict]) -> int:
    """Перевірка файлів курсів для людини. 1: щось не зрозуміло."""
    for c in found:
        print(f"{c['key']}: {c['name']}. Тем {len(c['topics'])}, дій {len(c['actions'])}, дат {len(c['dates'])}, "
              f"ти тут: {c['here'] or 'не вказано'}")
        for problem in c["problems"]:
            print(f"  ПРОБЛЕМА: {problem}")
        if loose := [t["name"] for t in c["topics"] if c["groups"][t["group"]] == course.LOOSE]:
            print(f"  не розкладено в kurs.md: {', '.join(loose)}")
    return 1 if any(c["problems"] for c in found) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path)
    ap.add_argument("--skip", action="append", help="теки, які не брати (типово other)")
    ap.add_argument("--courses", type=Path, help="тека курсів")
    ap.add_argument("--check", action="store_true", help="лише перевірити файли курсів")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    data = read(a.root, tuple(a.skip or ("other",)))
    if not data["areas"]:
        print(f"у «{a.root}» тем не знайдено", file=sys.stderr)
        return 1
    up = a.root.resolve().parents
    home = a.courses or (up[2] / "uni" if len(up) > 2 else None)
    if home and home.is_dir():
        data["courses"] = courses(home, a.root)
    if a.check:
        return report(data.get("courses", []))
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
