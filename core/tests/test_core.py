"""python -m unittest discover -s core/tests -t .   (з кореня репо; браузер не потрібен)"""

import copy
import json
import re
import unittest

import core
from core import data, places
from core.tests.cases import CASES, DEMO, bare, city, demo, few, growth, grown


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
            "лише разом": lambda c: c["dirs"][0].update(side="top"),
            "top 1 двічі": lambda c: [d.update(side="top", place=1) for d in c["dirs"][:2]],
            "centre 2 нема": lambda c: c["dirs"][0].update(side="centre", place=2),
            "не менше": lambda c: c["dirs"][0].update(side="top", place=-1),
        }
        for word, spoil in broken.items():
            with self.subTest(word):
                content = copy.deepcopy(demo()["content"])
                spoil(content)
                self.assertIn(word, " ".join(core.check(content)))


    def test_course_line(self):
        stop = {"dir": "c", "title": "Тема", "status": "open", "stop": 0}
        good = {"dirs": [{"key": "c", "name": "Курс", "apart": True, "course": {
            "groups": ["Розділ"], "here": "a", "warn": [], "dates": [{"date": "2031-02-01", "title": "Залік", "after": "a"}]}}],
            "people": [], "links": [], "records": [],
            "cards": [{"id": "a", **stop}, {"id": "b", "dir": "c", "title": "Дія", "status": "open", "at": ["a"]}]}
        self.assertEqual(core.check(good), [])
        for spoil in (lambda c: c["cards"][0].update(stop=5), lambda c: c["cards"][1].update(at=["zzz"]),
                      lambda c: c["cards"][1].pop("at"), lambda c: c["dirs"][0]["course"].update(here="b"),
                      lambda c: c["dirs"][0].pop("course")):
            content = copy.deepcopy(good)
            spoil(content)
            self.assertNotEqual(core.check(content), [])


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

    def test_city_of_any_size(self):
        steps = growth()
        at = lambda s: (s["street"], s["side"], s["place"])
        for n, (before, after) in enumerate(zip(steps, steps[1:]), 1):
            old, new = before["memory"]["seats"], after["memory"]["seats"]
            self.assertEqual({k: new[k] for k in old}, old, n)
            for what in (at, lambda s: s["color"], lambda s: s["mark"]):
                self.assertEqual(len({what(s) for s in new.values()}), n + 1)
        for n in range(1, len(steps) + 1):  # показане одразу: теж без повторів, широкі площі нікого не накривають
            seats = city(n)["memory"]["seats"].values()
            if n in places.RING:
                self.assertFalse(any("street" in s for s in seats))
                continue
            busy = [(s["street"], s["side"], s["place"] + i) for s in seats for i in range(s["cols"] // 2)]
            self.assertEqual(len(busy), len(set(busy)), n)

    def test_ring_goes_on_after_fourteen(self):
        state = bare()
        for n in range(8):
            state, _ = core.perform(state, "add_dir", {"key": f"x{n}", "name": f"Назва {n}"})
        added = [state["memory"]["seats"][f"x{n}"] for n in range(8)]
        self.assertEqual([(s["side"], s["place"]) for s in added], [
            ("bottom", 4), ("bottom", 5), ("top", 4), ("top", 5), ("bottom", 6), ("top", 6), ("bottom", 7), ("top", 7)])
        fresh, _ = core.perform(state, "rearrange")  # завелике кільце стає кварталами; букви й кольори ті самі
        before, after = state["memory"]["seats"], fresh["memory"]["seats"]
        self.assertTrue(all("street" in s for s in after.values()))
        self.assertEqual({k: (s["mark"], s["color"]) for k, s in after.items()}, {k: (s["mark"], s["color"]) for k, s in before.items()})

    def test_map_knows_the_same_seats(self):
        """map.js лишає порожнім місцям стільки ж колонок, скільки роздає places.py."""
        line = re.search(r"const CITY = \{(.*?)\};", (DEMO.parent / "map.js").read_text(encoding="utf-8"))[1]
        there = {side: json.loads(cols) for side, cols in re.findall(r"(\w+): (\[[^]]*\])", line)}
        here = {side: [cols for _, cols in sorted((s[1], s[2]) for s in places.SEATS if s[0] == side)] for side in there}
        self.assertEqual(there, here)

    def test_free_seat_goes_to_the_next_direction(self):
        state = core.new({"dirs": [{"key": f"d{n}", "name": f"Назва {n}"} for n in range(9)], "people": [], "cards": [],
                          "links": [], "records": []})
        seats = state["memory"]["seats"]
        state, _ = core.perform(state, "remove_dir", {"key": "d3"})
        state, _ = core.perform(state, "add_dir", {"key": "late", "name": "Пізня"})
        late = state["memory"]["seats"].pop("late")
        self.assertEqual([late[k] for k in places.SEAT], [seats["d3"][k] for k in places.SEAT])
        self.assertEqual(state["memory"]["seats"], {k: v for k, v in seats.items() if k != "d3"})

    def test_own_place_wins_but_marks_stay(self):
        state = few()
        seats = state["memory"]["seats"]
        mine = next(k for k, s in seats.items() if (s["side"], s["place"]) == ("top", 0))
        content = copy.deepcopy(state["content"])
        content["dirs"].append({"key": "own", "name": "Своя", "side": "top", "place": 0})
        self.assertEqual(core.check(content), [])
        moved = places.sync(content, state["memory"])["seats"]
        self.assertEqual((moved[mine]["side"], moved[mine]["place"]), ("bottom", 4))
        self.assertEqual([moved[mine][k] for k in ("mark", "color")], [seats[mine][k] for k in ("mark", "color")])
        self.assertEqual({k: moved[k] for k in seats if k != mine}, {k: seats[k] for k in seats if k != mine})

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
