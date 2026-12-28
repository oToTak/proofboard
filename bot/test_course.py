"""Файл курсу → знімок → картки ядра. Усі дані вигадані."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import adapter
import board
import core
import course
import uni

COURSE = """# Вигаданий курс
> примітка не йде
картки: stars
тут: Комети

## Початок
- sun
- comets: Комети

## Далі
- Чорні діри: що це

## Дії
- Подивитись на небо [sun, Чорні діри]
- [x] уже зроблене [sun]
- Купити атлас

## Дати
- 05.03.2031 Залік [Комети]
- 01.02.2031 Вступне заняття
"""


class Course(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.knowledge, self.courses = Path(temp.name) / "cards", Path(temp.name) / "courses"
        self.put(self.knowledge / "stars" / "sun.md", "# Сонце\n## Знає\n- Корона: є.\n")
        self.put(self.knowledge / "stars" / "moon.md", "# Місяць\n## Не знає або плутає\n- Фази: плутає.\n")
        self.put(self.courses / "sky" / "kurs.md", COURSE)

    @staticmethod
    def put(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self) -> dict:
        return uni.courses(self.courses, self.knowledge)[0]

    def test_topics_take_names_and_state_from_cards_and_new_cards_show_up(self):
        c = self.read()
        self.assertEqual(c["problems"], [])
        self.assertEqual(c["groups"], ["Початок", "Далі", course.LOOSE])
        self.assertEqual([(t["name"], t["status"]) for t in c["topics"]],
                         [("Сонце", "done"), ("Комети", "open"), ("Чорні діри", "open"), ("Місяць", "now")])
        self.assertEqual(c["here"], "comets")
        self.assertEqual([(a["text"], len(a["topics"])) for a in c["actions"]],
                         [("Подивитись на небо", 2), ("Купити атлас", 0)])
        self.assertEqual([(d["date"], d["after"]) for d in c["dates"]], [("2031-02-01", None), ("2031-03-05", "comets")])

    def test_bad_lines_are_named_and_the_rest_stays(self):
        self.put(self.courses / "sky" / "kurs.md", COURSE + "- 31.02.2031 Нема такого дня\nбез риски\n- 01.04.2031 Щось [нема]\n")
        c = self.read()
        said = " | ".join(c["problems"])
        for word in ("ДД.ММ.РРРР", "без риски", "нема теми «нема»"):
            self.assertIn(word, said)
        self.assertEqual(len(c["topics"]), 4)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(uni.report([c]), 1)

    def test_archived_folders_are_not_shown(self):
        self.put(self.courses / "_old" / "kurs.md", COURSE)
        self.assertEqual([f.name for f in course.folders(self.courses)], ["sky"])

    def test_board_takes_the_snapshot_and_core_accepts_it(self):
        data = {"areas": [{"key": "stars", "name": "Зорі", "topics": []}], "courses": [self.read()]}
        dirs, cards = uni.shown(data)
        self.assertEqual([d["name"] for d in dirs], ["Уні · Вигаданий курс"])   # наука курсу вдруге площею не стоїть
        self.assertEqual(core.check({"dirs": dirs, "people": [], "cards": cards, "links": [], "records": []}), [])
        self.assertEqual(sum("stop" in c for c in cards), 4)
        self.assertEqual([len(c["at"]) for c in cards if "at" in c], [2, 0])
        db = board.connect(":memory:")
        self.addCleanup(db.close)
        self.assertEqual(adapter.put_uni(db, data), "")


if __name__ == "__main__":
    unittest.main()
