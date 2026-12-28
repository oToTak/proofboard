"""python -m unittest discover -s core/tests -t .   (з кореня репо; браузер не потрібен)"""

import copy
import json
import re
import unittest

import core
from core import data, places
from core.tests.cases import CASES, DEMO, bare, demo, grown


def freed(state, i):
    return state["memory"]["cards"][i]["freed"]


def code(state, i):
    kept = state["memory"]["cards"][i]
    return kept["n"], kept["step"]


class Format(unittest.TestCase):
    def test_demo_page_shows_demo_content(self):
        self.assertEqual(json.loads((DEMO / "board.json").read_text(encoding="utf-8")), core.view(demo(), me=1))

    def test_every_case_is_valid_json(self):
        for name, make in CASES.items():
            with self.subTest(name):
                state = make()
                self.assertEqual(core.check(state["content"]), [])
                self.assertEqual(json.loads(json.dumps(state)), state)

    def test_check_names_the_problem(self):
        broken = {
            "dirs": lambda c: c["cards"][0].update(dir="nowhere"),
            "двічі": lambda c: c["cards"].append(c["cards"][0]),
            "по колу": lambda c: c["links"].append({"a": "c25", "b": "c31", "t": "d"}),
            "їх два": lambda c: c["links"].append({"a": "c25", "b": "c26", "t": "w"}),
            "буває": lambda c: c["cards"][0].update(status="maybe"),
            "такого поля нема": lambda c: c["cards"][0].update(colour="red"),
            "не підходить": lambda c: c["dirs"][0].update(color="red;}"),
            "records": lambda c: c["cards"][0].update(look=["nothing"]),
        }
        for word, spoil in broken.items():
            with self.subTest(word):
                content = copy.deepcopy(demo()["content"])
                spoil(content)
                self.assertIn(word, " ".join(core.check(content)))


class Places(unittest.TestCase):
    def test_codes_never_change_and_nothing_jumps(self):
        before, after = demo(), grown()
        self.assertEqual(before["memory"]["start"], after["memory"]["start"])
        for i in before["memory"]["cards"].keys() - {"c30", "c104"}:
            self.assertEqual(code(before, i), code(after, i), i)

    def test_second_look_changes_nothing(self):
        state = grown()
        self.assertEqual(places.sync(state["content"], state["memory"]), state["memory"])

    def test_chain_leaves_only_whole_and_with_a_story(self):
        state = demo()
        for i in ("c97", "c98"):
            state, _ = core.perform(state, "change_card", {"id": i, "status": "done"})
        self.assertIsNone(freed(state, "c97"))
        state, _ = core.perform(state, "change_card", {"id": "c99", "status": "done"})
        self.assertEqual(state["memory"]["log"][-1], {"dir": "budget", "finish": ["c97", "c98", "c99"]})
        state, _ = core.perform(state, "change_card", {"id": "c98", "status": "now"})  # усі троє назад, коди ті самі
        self.assertEqual([freed(state, i) for i in ("c97", "c98", "c99")], [None] * 3)
        self.assertEqual([code(state, i) for i in ("c97", "c98", "c99")], [(1, 0), (1, 1), (1, 2)])

    def test_removed_card_comes_back_with_its_code(self):
        state = demo()
        card = next(c for c in state["content"]["cards"] if c["id"] == "c103")
        gone, _ = core.perform(state, "remove_card", {"id": "c103"})
        self.assertIsNotNone(freed(gone, "c103"))
        content = copy.deepcopy(gone["content"])
        content["cards"].append(card)
        memory = places.sync(content, gone["memory"])
        self.assertEqual((memory["cards"]["c103"]["n"], memory["cards"]["c103"]["step"]), code(state, "c103"))

    def test_new_direction_keeps_others_in_place(self):
        state = demo()
        seats = copy.deepcopy(state["memory"]["seats"])
        state, _ = core.perform(state, "add_dir", {"key": "extra", "name": "Сюрпризи"})
        self.assertEqual({k: v for k, v in state["memory"]["seats"].items() if k != "extra"}, seats)
        self.assertNotIn(state["memory"]["seats"]["extra"]["mark"], [s["mark"] for s in seats.values()])
        state, _ = core.perform(state, "remove_dir", {"key": "extra"})
        self.assertEqual(state["memory"]["seats"], seats)

    def test_rearrange_keeps_codes(self):
        state = grown()
        fresh, _ = core.perform(state, "rearrange")
        self.assertEqual(fresh["memory"]["log"], [])
        self.assertEqual(fresh["memory"]["cards"], state["memory"]["cards"])


class Actions(unittest.TestCase):
    def test_empty_board_grows_by_actions_only(self):
        state = core.new()
        state, _ = core.perform(state, "add_dir", {"key": "garden", "name": "Сад"})
        state, who = core.perform(state, "add_person", {"name": "Хтось"})
        state, a = core.perform(state, "add_card", {"dir": "garden", "title": "Скопати", "who": who["id"]})
        state, b = core.perform(state, "add_card", {"dir": "garden", "title": "Посадити", "after": [a["id"]]})
        state, _ = core.perform(state, "put_record", {"id": "beds", "dir": "garden", "title": "Грядки", "text": "Дві."})
        state, _ = core.perform(state, "change_card", {"id": a["id"], "record": "beds"})
        for i in (a, b):
            state, _ = core.perform(state, "add_report", {"card": i["id"], "text": "готово"})
        shown = core.perform(state, "read_board")[1]
        self.assertEqual([c["archived"] for c in shown["cards"]], [True, True])
        self.assertEqual([c["record"] for c in core.view(state)["cards"]], ["beds", "beds"])
        state, _ = core.perform(state, "remove_record", {"id": "beds"})
        self.assertEqual([freed(state, i["id"]) for i in (a, b)], [None, None])

    def test_refusal_changes_nothing(self):
        state = demo()
        was = copy.deepcopy(state)
        for name, args, word in (
                ("fly", {}, "нема"), ("add_card", {"dir": "story"}, "title: бракує"), ("add_card", {"dir": "x", "title": "Т"}, "«x»"),
                ("link", {"a": "c25", "b": "c31", "t": "d"}, "по колу"), ("remove_dir", {"key": "story"}, "ще є"),
                ("change_card", {"id": "c1", "status": 1}, "string"), ("add_dir", {"key": "ring", "name": "Кільце"}, "ring"),
                ("undo_report", {"report": "r999"}, "нема")):
            with self.subTest(name), self.assertRaises(core.Refused) as said:
                core.perform(state, name, args)
            self.assertIn(word, str(said.exception))
        self.assertEqual(state, was)

    def test_report_closes_and_undo_returns(self):
        state = demo()
        state, one = core.perform(state, "add_report", {"card": "c27", "text": "раз"})
        state, two = core.perform(state, "add_report", {"card": "c27", "text": "два"})
        card = lambda: next(c for c in state["content"]["cards"] if c["id"] == "c27")
        self.assertEqual(card()["status"], "done")
        state, _ = core.perform(state, "undo_report", {"report": one["id"]})
        self.assertEqual(card()["status"], "done")
        state, _ = core.perform(state, "undo_report", {"report": two["id"]})
        self.assertEqual((card()["status"], card()["reports"], "when" in card()), ("now", [], False))
        state, _ = core.perform(state, "attach_report", {"report": two["id"], "card": "c28"})
        self.assertNotIn(two["id"], [r["id"] for r in state["content"]["inbox"]])

    def test_removed_person_leaves_nothing_behind(self):
        state, _ = core.perform(demo(), "remove_person", {"id": 1})
        self.assertNotIn('"who": 1,', json.dumps(state["content"]))

    def test_own_catalogue(self):
        said = []
        own = {"answer": core.Action("Відповісти на картку.", data.shape("id text", id=data.ID, text=data.TEXT),
                                     lambda state, id, text: said.append((id, text)) or "записано")}
        _, answer = core.perform(bare(), "answer", {"id": "c1", "text": "так"}, own)
        self.assertEqual((said, answer), ([("c1", "так")], "записано"))

    def test_tools_fit_mcp(self):
        for tool in core.tools():
            self.assertRegex(tool["name"], re.compile(r"^[a-z_]{1,64}$"))
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertTrue(tool["description"])
        json.dumps(core.tools())


if __name__ == "__main__":
    unittest.main()
