"""python -m unittest discover -s bot"""

import datetime as dt
import unittest

import board
import web

TODAY = dt.date(2030, 5, 10)


def card(key, **extra):
    return {"project": "demo", "key": key, "text": f"картка {key}", "at": "2030-05-01T10:00:00", **extra}


class Board(unittest.TestCase):
    def setUp(self):
        self.db = board.connect(":memory:")
        board.upsert(self.db, card("cv", kind="питання", options=["Python", "інше"]))
        board.upsert(self.db, card("site", after=["cv"], next="підписки"))

    def say(self, text):
        return board.reply(self.db, text, TODAY)

    def state(self, n):
        return self.db.execute("SELECT state, answer, until FROM cards WHERE id=?", (n,)).fetchone()

    def test_blocked_card_opens_after_answer(self):
        self.assertIn("після 1", self.say("дошка"))
        out = self.say("1 1")
        self.assertIn("✅ №1: 1: Python", out)
        self.assertIn("відкрилась 2", out)

    def test_several_lines_and_continuation(self):
        out = self.say("1 свій: щось\nще трохи\n2 готово, все")
        self.assertEqual(out.count("✅"), 2)
        self.assertEqual(self.state(1)["answer"], "свій: щось ще трохи")

    def test_bad_line_changes_nothing(self):
        for text in ("1 5", "1 мабуть", "2 так", "2 пізніше колись", "9 готово"):
            self.assertIn("❓", self.say(text))
        self.assertEqual(self.state(1)["state"], "open")
        self.assertEqual(self.state(2)["state"], "open")

    def test_later_returns_on_date(self):
        self.say("1 пізніше 12.05")
        self.assertEqual(self.state(1)["until"], "2030-05-12")
        self.assertNotIn("картка cv", self.say("дошка"))
        self.assertIn("картка cv", board.listing(self.db, dt.date(2030, 5, 12)))

    def test_undo(self):
        self.say("2 готово")
        self.say("2 назад")
        self.assertEqual(self.state(2)["state"], "open")

    def test_repeat_keeps_answer_and_new_text_reopens(self):
        self.say("2 готово")
        later = "2030-05-02T10:00:00"
        self.assertEqual(board.upsert(self.db, card("site", after=["cv"], next="підписки", at=later)), "")
        self.assertEqual(self.state(2)["state"], "done")
        self.assertEqual(board.upsert(self.db, card("site", text="інакше", at="2030-05-03T10:00:00")), "оновлена")
        self.assertEqual(self.state(2)["state"], "open")

    def test_older_line_is_ignored_and_removed_hides(self):
        self.assertEqual(board.upsert(self.db, card("cv", text="старе", at="2030-04-01T00:00:00")), "")
        self.assertEqual(board.upsert(self.db, card("cv", removed=True, at="2030-05-02T00:00:00")), "знята")
        self.assertNotIn("картка cv", self.say("дошка"))
        self.assertNotIn("⛔", self.say("дошка"))

    def test_dated_card_waits_and_shows_due(self):
        board.upsert(self.db, card("voice", **{"from": "12.05", "due": "31.05"}))
        out = self.say("дошка")
        self.assertIn("Згодом:\nз 12.05: 3", out)
        self.assertIn("до 31.05", board.listing(self.db, dt.date(2030, 5, 12)).split("Спершу")[0])

    def test_refusal_does_not_lock_next(self):
        self.assertIn("чи ще треба", self.say("1 відмова"))

    def test_session_closes_and_owner_reopens(self):
        done = card("site", done="зробив у чаті", at="2030-05-02T00:00:00")
        self.assertEqual(board.upsert(self.db, done), "закрита")
        self.assertEqual(self.state(2)["answer"], "готово (сесія): зробив у чаті")
        self.say("2 назад")
        self.assertEqual(board.upsert(self.db, done), "")
        self.assertEqual(self.state(2)["state"], "open")

    def test_line_older_than_answer_does_not_reopen(self):
        self.say("2 готово")
        late = card("site", text="уточнено", at="2000-01-01T00:00:00")
        self.db.execute("UPDATE cards SET at='1999-01-01' WHERE id=2")
        board.upsert(self.db, late)
        self.assertEqual(self.state(2)["state"], "done")

    def test_page_answers_like_chat(self):
        board.upsert(self.db, card("x", text="<b>злий</b>"))
        self.assertNotIn("<b>злий", web.page(self.db, TODAY))
        self.assertIn("✅ №1", web.answer(self.db, {"id": "1", "a": "1"}, TODAY))
        self.assertIn("✅ №2: свій: так вийшло", web.answer(self.db, {"id": "2", "a": "свій", "own": "так вийшло"}, TODAY))
        self.assertIn("Ти відповів", web.page(self.db, TODAY))
        web.answer(self.db, {"id": "2", "a": "назад"}, TODAY)
        self.assertEqual(self.state(2)["state"], "open")

    def test_answers_export(self):
        self.say("1 2")
        rows = board.answers(self.db, 0)
        self.assertEqual((rows[0]["key"], rows[0]["answer"]), ("cv", "2: інше"))
        self.assertEqual(board.answers(self.db, rows[-1]["event"]), [])

    def test_long_list_is_split(self):
        self.assertTrue(all(len(p) <= board.LIMIT for p in board.pieces("рядок\n" * 3000)))


if __name__ == "__main__":
    unittest.main()
