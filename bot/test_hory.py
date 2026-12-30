"""Задача: правка й дозвіл на старт; описи «як це побудовано»; зроблене за день в архіві."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path

import adapter
import board
import web


class Hory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = board.connect(Path(self.tmp.name) / "board.db")
        board.put_projects(self.db, ["кухня"])
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.db.close)

    def card(self, n):
        return self.db.execute("SELECT * FROM cards WHERE id=?", (n,)).fetchone()

    def test_edit_keeps_previous_text(self):
        n = board.add_task(self.db, "кухня", "Зварити суп")
        self.assertIn("✅", board.edit_task(self.db, n, "Зварити борщ"))
        card = self.card(n)
        self.assertEqual((card["text"], card["was"]), ("Зварити борщ", "Зварити суп"))
        self.assertTrue(card["edited"])
        self.assertIn("❓", board.edit_task(self.db, n, "   "))
        board.answer_line(self.db, n, "готово", dt.date.today())
        self.assertIn("❓", board.edit_task(self.db, n, "пізно"))

    def test_permission(self):
        n = board.add_task(self.db, "кухня", "Зварити суп")
        self.assertEqual(self.card(n)["allow"], "")
        self.assertEqual(adapter.buttons(self.card(n))[0]["act"], "allow")
        board.allow_task(self.db, n, "presence")
        self.assertEqual(self.card(n)["allow"], "presence")
        self.assertEqual(adapter.buttons(self.card(n))[0]["act"], "disallow")
        self.assertIn("✅", web.task(self.db, "кухня", "Ще одна"))
        self.assertEqual(self.card(n + 1)["allow"], "")

    def test_old_tasks_stay_allowed(self):
        n = board.add_task(self.db, "кухня", "Стара задача")
        for column in ("allow", "edited", "was"):
            self.db.execute(f"ALTER TABLE cards DROP COLUMN {column}")
        self.db.commit()
        board.connect(Path(self.tmp.name) / "board.db").close()
        self.assertEqual(self.card(n)["allow"], "раніше")

    def test_built_and_work(self):
        self.assertEqual(board.put_built(self.db, [{"project": "кухня", "name": "Рецепт", "text": "вода"}]), "")
        self.assertIn("чекаю", board.put_built(self.db, [{"name": "без проєкту"}]))
        self.assertEqual(board.built(self.db)[0]["text"], "вода")
        day = dt.date.today().isoformat()
        self.assertEqual(board.put_work(self.db, [{"day": day, "project": "кухня", "lines": ["купили буряк"]}]), "")
        self.assertEqual(board.put_work(self.db, [{"day": day, "project": "кухня", "lines": ["купили буряк", "зварили"]}]), "")
        self.assertIn("чекаю", board.put_work(self.db, [{"day": "вчора"}]))
        text = str(adapter.page(self.db, dt.date.today())["board"])
        self.assertIn("Зроблено: 2", text)
        self.assertNotIn("Зроблено: 1", text)


if __name__ == "__main__":
    unittest.main()
