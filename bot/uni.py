"""Навчання на карті: наука це площа, тема це точка з кольором того, наскільки її знаєш. Не задачі: без кнопок і лічби.

    python bot/uni.py <тека знань> [--skip other] | python3 bot/board.py uni     (друга команда там, де база)

Тека знань: <наука>/<тема>.md з назвою «# …» і розділами «## Як розумію», «## Знає», «## Чув», «## Не знає або плутає».
Теку лише читаємо. База тримає знімок (kv "uni"), який щоразу замінюється цілим, руками його не правлять.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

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


def read(root: Path, skip: tuple[str, ...] = ("other",)) -> dict:
    areas = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and p.name not in skip):
        topics = [{"key": f.stem, **topic(f.read_text(encoding="utf-8"))} for f in sorted(folder.glob("*.md"))]
        if topics := [t for t in topics if t["name"]]:
            areas.append({"key": folder.name, "name": NAMES.get(folder.name, folder.name), "topics": topics})
    return {"areas": areas}


def _slug(*parts: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", "-".join(("u", *parts)).lower())[:40]


def shown(data: dict, only: list[str] | None = None) -> tuple[list[dict], list[dict]]:
    """Знімок → напрямки й картки ядра. only: які науки показувати (теки); порожньо: усі."""
    dirs, cards = [], []
    for area in data["areas"]:
        if only and area["key"] not in only:
            continue
        dirs.append({"key": _slug(area["key"]), "name": f"Уні · {area['name']}", "apart": True})
        for t in area["topics"]:
            status, says = STATES[t["state"]]
            cards.append({"id": _slug(area["key"], t["key"]), "dir": _slug(area["key"]), "title": t["name"],
                          "status": status, "says": says, "part": t["count"], "text": t["text"]})
    return dirs, cards


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path)
    ap.add_argument("--skip", action="append", help="теки, які не брати (типово other)")
    a = ap.parse_args(argv)
    data = read(a.root, tuple(a.skip or ("other",)))
    if not data["areas"]:
        print(f"у «{a.root}» тем не знайдено", file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
