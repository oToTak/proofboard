"""Вхід із телефона й навчання на карті. python -m unittest discover -s bot"""

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import adapter
import board
import entry
import uni

T = dt.datetime(2030, 5, 10, 12, 0, tzinfo=dt.timezone.utc)


def at(seconds):
    return T + dt.timedelta(seconds=seconds)


class Entry(unittest.TestCase):
    def setUp(self):
        self.db = board.connect(":memory:")

    def send(self, text, when=T):
        return entry.message(self.db, "кнопка", text, when)

    def asked(self):
        return [(r["kind"], r["text"], r["taken"]) for r in entry.asks(self.db, 0)]

    def test_press_without_anyone_asks_once_until_taken_or_old(self):
        self.assertIn("Попросив запустити", self.send("кнопка"))
        self.assertIn("Уже попросив", self.send("Кнопка", at(100)))
        self.assertEqual(self.asked(), [("start", "", None)])
        self.assertIn("Попросив запустити", self.send("кнопка", at(400)))
        self.assertEqual(len(self.asked()), 2)

    def test_fresh_mark_answers_instead_of_asking(self):
        entry.alive(self.db, "london", True, T)
        self.assertIn("є: Лондон", self.send("кнопка", at(80)))
        entry.alive(self.db, "pc", True, at(80))
        self.assertIn("є: комп", self.send("кнопка", at(85)))
        self.assertEqual(self.asked(), [])

    def test_no_and_stale_marks_start_and_say_when_last_seen(self):
        entry.alive(self.db, "pc", True, T)
        marks = entry.alive(self.db, "pc", False, at(30))
        self.assertEqual((marks["pc"]["presence"], marks["pc"]["seen"]), (False, T.isoformat()))
        said = self.send("кнопка", at(40))
        self.assertIn("Попросив запустити", said)
        self.assertIn("комп: на звʼязку 10 с тому, кнопка бачили 40 с тому", said)
        self.assertIn("Лондон: ще не озивався", said)
        entry.alive(self.db, "london", True, at(50))
        self.assertIn("Уже попросив", self.send("кнопка", at(200)))  # мітка старша за 90 с

    def test_plus_text_and_other_messages(self):
        self.assertIn("Записав", self.send("+ купити дріт\nі припій"))
        self.assertEqual(self.asked(), [("text", "купити дріт\nі припій", None)])
        self.assertIn("після «+»", self.send("+  "))
        for text in ("дошка", "12 готово", "кнопка щось ще"):
            self.assertEqual(self.send(text), "")

    def test_take_only_once_and_after(self):
        self.send("+ раз")
        self.send("+ два")
        self.assertTrue(entry.take(self.db, 1, "pc"))
        self.assertFalse(entry.take(self.db, 1, "london"))
        self.assertFalse(entry.take(self.db, 9, "pc"))
        self.assertEqual(self.asked()[0][2], "pc")
        self.assertEqual([r["id"] for r in entry.asks(self.db, 1)], [2])

    def test_wait_returns_when_a_request_appears(self):
        naps = []

        def sleep(seconds):
            naps.append(seconds)
            entry.ask(self.db, "start", "", T)

        self.assertEqual([r["id"] for r in entry.asks(self.db, 0, 30, sleep)], [1])
        self.assertEqual(len(naps), 1)
        self.assertEqual(entry.asks(self.db, 1, 0), [])

    def test_bot_uses_the_button_only_when_configured(self):
        sent = []
        update = {"message": {"chat": {"id": 7}, "from": {"id": 7}, "text": "+ щось"}}
        with mock.patch.object(board, "api", lambda token, method, **p: sent.append(p) or {"message_id": 1}):
            board.handle(self.db, "t", 7, update)
            self.assertEqual(self.asked(), [])
            self.assertNotIn("кнопка", sent[-1]["reply_markup"])
            self.assertTrue(json.loads(sent[-1]["reply_markup"])["remove_keyboard"])
            board.handle(self.db, "t", 7, update, label="кнопка")
            self.assertEqual(len(self.asked()), 1)
            self.assertEqual(json.loads(sent[-1]["reply_markup"])["keyboard"], [[{"text": "кнопка"}]])
            board.handle(self.db, "t", 7, update, "https://board.example/", "кнопка")
            self.assertEqual(json.loads(sent[-1]["reply_markup"])["keyboard"],
                             [[{"text": "Дошка", "web_app": {"url": "https://board.example/"}}, {"text": "кнопка"}]])


class Study(unittest.TestCase):
    def setUp(self):
        self.db = board.connect(":memory:")
        self.root = Path(tempfile.mkdtemp())
        self.write("math/sets.md", "# Множини\n\n## Знає\n- Обʼєднання: добре.\n\n## Чув\n\n## Не знає або плутає\n")
        self.write("math/graphs.md", "# Графи\n\n## Чув\n- Дерево: згадували.\n")
        self.write("ai/nets.md", "# Мережі\n\n## Знає\n- Шар: є.\n\n## Не знає або плутає\n- Епоха: плутає.\n")
        self.write("other/ski.md", "# Лижі\n\n## Чув\n- Кант.\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_areas_points_and_no_buttons(self):
        self.assertEqual(adapter.put_uni(self.db, uni.read(self.root)), "")
        with self.db:
            board.upsert(self.db, {"project": "demo", "key": "a", "text": "задача", "at": "2030-05-01T10:00:00"})
        page = adapter.page(self.db, T.date())
        shown = page["board"]
        self.assertEqual([d["name"] for d in shown["dirs"]], ["demo", "Уні · ШІ", "Уні · Математика"])
        self.assertEqual({c["title"]: (c["status"], c.get("says")) for c in shown["cards"]},
                         {"задача": ("now", None), "Мережі": ("now", "є що розібрати"),
                          "Графи": ("open", "лише чув"), "Множини": ("done", "знаєш")})
        self.assertEqual(list(page["buttons"]), ["1"])
        self.assertIn("Чекає на тебе: 1", board.listing(self.db, T.date()))

    def test_study_stands_apart_and_only_chosen_sciences_show(self):
        adapter.put_uni(self.db, uni.read(self.root))
        with self.db:
            board.upsert(self.db, {"project": "demo", "key": "a", "text": "задача", "at": "2030-05-01T10:00:00"})
        both = adapter.page(self.db, T.date())["board"]["dirs"]
        self.assertEqual([("apart" in d, "side" in d) for d in both], [(False, True), (True, False), (True, False)])
        with self.db:
            self.db.execute("INSERT INTO kv VALUES('uni_show', '[\"math\"]')")
        shown = adapter.page(self.db, T.date())["board"]
        self.assertEqual([d["name"] for d in shown["dirs"]], ["demo", "Уні · Математика"])
        self.assertEqual(sorted(c["title"] for c in shown["cards"]), ["Графи", "Множини", "задача"])
        self.assertEqual(shown["dirs"][0], both[0])  # проєкт лишився на місці

    def test_bad_or_empty_snapshot_keeps_the_old_one(self):
        adapter.put_uni(self.db, uni.read(self.root))
        self.assertTrue(adapter.put_uni(self.db, {"areas": []}))
        self.assertTrue(adapter.put_uni(self.db, {"щось": 1}))
        self.assertEqual(len(adapter.content(self.db, T.date())["dirs"]), 2)


if __name__ == "__main__":
    unittest.main()
