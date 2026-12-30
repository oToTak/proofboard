"""Карта: дані з board.db, сталі місця, вхід на сторінку. python -m unittest discover -s bot"""

import datetime as dt
import http.client
import json
import tempfile
import threading
import unittest
import urllib.parse
from pathlib import Path

import adapter
import board
import web

TODAY = dt.date(2030, 5, 10)


def card(key, project="demo", **extra):
    return {"project": project, "key": key, "text": f"картка {key}", "at": "2030-05-01T10:00:00", **extra}


class Map(unittest.TestCase):
    def setUp(self):
        self.db = board.connect(":memory:")
        self.add(card("cv", kind="питання", options=["Python", "інше"]))                    # 1
        self.add(card("site", after=["cv"], next="підписки", time="10 хв"))                 # 2
        self.add(card("лист", project="Інший проєкт"))                                      # 3
        self.add(card("voice", project="Інший проєкт", **{"from": "12.05", "due": "31.05"}))  # 4

    def add(self, row):
        with self.db:
            board.upsert(self.db, row)

    def page(self, today=TODAY):
        page = adapter.page(self.db, today)
        self.assertEqual(adapter.core.check(adapter.content(self.db, today)), [])
        return page

    def cards(self, today=TODAY):
        return {c["id"]: c for c in self.page(today)["board"]["cards"]}

    def on_map(self):
        kept = json.loads(self.db.execute("SELECT v FROM kv WHERE k='places'").fetchone()["v"])["cards"]
        return {i for i, c in kept.items() if c["freed"] is None}

    def test_about_is_under_the_question(self):
        asked = card("мова", kind="питання", how="кроки", about="**Суть:** перенесено.\n\n**Пояснення:**\n- перше")
        self.add(asked)
        self.assertTrue(self.cards()["5"]["text"].startswith("**Суть:** перенесено.\n**Пояснення:**\n- перше\n\nЯк:"))

    def test_task_file_goes_under_its_card_and_big_one_stands_alone(self):
        rows = [{"project": "Demo", "key": "CV", "title": "а", "state": "відкрита", "how": "крок", "path": "D:\\x\\cv.md", "big": True},
                {"project": "demo", "key": "велика", "title": "Переробка", "state": "відкрита · пишемо", "big": True, "path": "D:\\x\\v.md"},
                {"project": "demo", "key": "дрібна", "title": "лише для сесій", "path": "D:\\x\\d.md"},
                {"project": "demo", "key": "стара", "title": "зроблена", "big": True, "done": True},
                {"project": "нема такого", "key": "x", "title": "без площі", "big": True}]
        before = len(self.cards())
        self.assertEqual(adapter.put_tasks(self.db, rows), "")
        cards = self.cards()
        self.assertEqual(len(cards), before + 1)  # ні дрібна, ні зроблена, ні друга cv не з'явились
        self.assertIn("**Як робимо:**\nкрок", cards["1"]["text"])
        self.assertIn("D:\\x\\cv.md", cards["1"]["text"])
        big = next(c for c in cards.values() if c["title"] == "Переробка")
        self.assertEqual((big["status"], big["part"], big["form"]), ("open", "велика задача", "task"))
        self.assertNotIn("form", cards["1"])  # питання лишається звичайною карткою
        self.assertIn("пишемо", big["text"])
        self.assertNotIn(big["id"], self.page()["buttons"])
        self.assertTrue(adapter.put_tasks(self.db, {"не": "список"}))
        self.assertEqual(adapter.put_tasks(self.db, []), "")
        self.assertEqual(len(self.cards()), before)

    def test_projects_states_and_arrows(self):
        shown = self.page()["board"]
        self.assertEqual([d["name"] for d in shown["dirs"][:2]], ["demo", "Інший проєкт"])
        self.assertEqual(len(shown["dirs"]), 2)
        self.assertEqual({c["id"]: c["status"] for c in shown["cards"]}, {"1": "now", "2": "open", "3": "now", "4": "open"})
        self.assertEqual(shown["links"], [{"a": "2", "b": "1", "t": "d"}])
        self.assertEqual(shown["cards"][1]["code"], "№2")
        self.assertIn("Далі: підписки", shown["cards"][1]["text"])
        self.assertEqual(self.cards(dt.date(2030, 5, 12))["4"]["status"], "now")

    def test_every_project_has_an_area_that_stays(self):
        board.put_projects(self.db, ["demo", "порожній"])
        empty = {d["name"]: d["key"] for d in self.page()["board"]["dirs"]}
        self.assertEqual(sorted(empty), sorted(["demo", "Інший проєкт", "порожній"]))
        with self.db:
            board.add_task(self.db, "порожній", "перша задача")
        page = self.page()["board"]
        self.assertEqual({d["name"]: d["key"] for d in page["dirs"]}, empty)
        self.assertEqual([c["dir"] for c in page["cards"] if c["title"] == "перша задача"], [empty["порожній"]])

    def test_closing_what_the_session_forgot_is_marked(self):
        self.assertIn({"text": "Вже виконано", "say": "вже"}, self.page()["buttons"]["1"])  # і на питанні з варіантами
        board.reply(self.db, "1 вже", TODAY)
        self.assertEqual(self.cards()["1"]["status"], "done")
        self.assertEqual([(m["card"], m["project"]) for m in board.missed(self.db)], [(1, "demo")])
        board.reply(self.db, "1 назад", TODAY)
        self.assertEqual([a["kind"] for a in board.entry.asks(self.db, 0)], [board.ANSWERED] * 2)
        self.assertEqual(board.missed(self.db), [])

    def test_entry_card_says_whether_it_is_there(self):
        now = dt.datetime(2030, 5, 10, 12, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(web.entry.status(self.db, now), {"host": "", "seen": "", "asked": False})
        web.entry.alive(self.db, "pc", True, now)
        self.assertEqual(web.entry.status(self.db, now)["host"], "комп")
        later = now + dt.timedelta(minutes=10)
        web.entry.press(self.db, "Помічник", later)
        self.assertEqual(web.entry.status(self.db, later), {"host": "", "seen": now.isoformat(timespec="seconds"), "asked": True})

    def test_decor_lines_block_nothing(self):
        before = self.page()["board"]
        with self.db:
            self.db.execute("INSERT INTO kv VALUES('decor', '[[1, 3], [3, 1], [1, 2], [1, 99]]')")
        after = self.page()["board"]
        self.assertEqual(after["links"], before["links"] + [{"a": "3", "b": "1", "t": "d"}])
        self.assertEqual([c["status"] for c in after["cards"]], [c["status"] for c in before["cards"]])

    def test_chain_goes_to_archive_whole_and_returns(self):
        self.page()
        board.reply(self.db, "1 1", TODAY)
        self.assertEqual(self.cards()["1"]["status"], "done")
        self.assertEqual(self.on_map(), {"1", "2", "3", "4"})
        board.reply(self.db, "2 готово, усе", TODAY)
        shown = self.page()["board"]
        self.assertEqual(self.on_map(), {"3", "4"})
        record, = shown["records"]
        self.assertEqual((record["id"], record["title"]), ("r1", "картка site"))
        self.assertLess(record["text"].index("1: Python"), record["text"].index("готово: усе"))
        board.reply(self.db, "2 назад", TODAY)
        self.assertEqual(self.page()["board"]["records"], [])
        self.assertEqual(self.on_map(), {"1", "2", "3", "4"})

    def test_new_card_after_closed_one_brings_it_back(self):
        board.reply(self.db, "3 відмова: не треба", TODAY)
        self.page()
        self.assertNotIn("3", self.on_map())
        self.add(card("далі", project="Інший проєкт", after=["лист"]))
        self.assertEqual(self.cards()["5"]["status"], "now")
        self.assertLessEqual({"3", "5"}, self.on_map())

    def test_closed_cards_carry_time_and_refusal(self):
        """Архів днями бере час закриття з when, а відмову малює перекресленою станцією."""
        board.reply(self.db, "3 відмова: не треба", TODAY)
        board.reply(self.db, "1 1", TODAY)
        shown = self.cards()
        self.assertEqual((shown["3"]["status"], shown["3"].get("tone"), shown["1"].get("tone")), ("done", "no", None))
        self.assertTrue(shown["3"]["when"] and shown["1"]["when"])
        self.assertNotIn("when", shown["2"])

    def test_closed_cards_tell_who_answered(self):
        """Своя відповідь стає підписом станції, запис сесії позначено окремо, просте «готово» без підпису."""
        board.reply(self.db, "1 свій: зробимо так", TODAY)
        board.reply(self.db, "3 готово", TODAY)
        shown = self.cards()
        self.assertEqual((shown["1"].get("said"), shown["1"].get("by")), ("зробимо так", None))
        self.assertEqual((shown["3"].get("said"), shown["3"].get("by"), shown["3"].get("tone")), (None, None, None))
        for answer, said in (("готово (сесія)", "готово"), ("готово (сесія): злито", "злито"), (board.MISSED, "було зроблено раніше")):
            self.db.execute("UPDATE cards SET answer=? WHERE id=3", (answer,))
            self.db.commit()
            shown = self.cards()
            self.assertEqual((shown["3"].get("said"), shown["3"].get("by")), (said, "ses"))

    def test_places_only_grow(self):
        """Старі картки не рухаються: стартова укладка та сама, журнал лише дописується, місця проєктів ті самі."""
        before = self.page()["board"]
        self.assertEqual(self.page()["board"], before)
        self.add(card("нова", after=["site"]))
        self.add(card("перша", project="третій"))
        board.reply(self.db, "3 готово", TODAY)
        after = self.page()["board"]
        self.assertEqual(after["start"], before["start"])
        self.assertEqual(after["log"][:len(before["log"])], before["log"])
        self.assertGreater(len(after["log"]), len(before["log"]))
        seats = [{d["key"]: (d["side"], d["place"], d["color"], d["mark"]) for d in b["dirs"]} for b in (before, after)]
        self.assertEqual(seats[1]["p1"], seats[0]["p1"])
        self.assertEqual(seats[1]["p3"], seats[0]["p3"])

    def test_rows_from_sessions_never_break_the_map(self):
        for bad in (card("a", after=["b", "a", "нема", "b"]), card("b", after=["c"]), card("c", after=["a"]),
                    card("x", project="DEMO", text="# <b>злий</b> [[r1]] **"), card("y", project="??"), card("z", project="?!")):
            self.add(bad)
        links = {(q["a"], q["b"]) for q in self.page()["board"]["links"]}
        self.assertEqual(len(links), 3)  # 2→1 і дві з трьох по колу
        self.assertEqual(sum(d["name"].casefold() == "demo" for d in self.page()["board"]["dirs"]), 1)
        self.add(card("a", removed=True, at="2030-05-02T00:00:00"))
        self.assertNotIn("5", self.cards())

    def lines(self):
        """Зв'язки між напрямками: (хто чекає, на кого)."""
        shown = self.page()["board"]
        area = {c["id"]: c["dir"] for c in shown["cards"]}
        return [(q["a"], q["b"]) for q in shown["links"] if q["t"] == "d" and area[q["a"]] != area[q["b"]]]

    def test_link_between_projects_moves_nothing(self):
        before = self.page()["board"]
        self.add(card("лист", project="Інший проєкт", after=["DEMO/site"], at="2030-05-02T00:00:00"))  # 3 чекає на 2
        after = self.page()["board"]
        self.assertEqual(self.lines(), [("3", "2")])
        self.assertEqual({c["id"]: c["status"] for c in after["cards"]}["3"], "open")
        self.assertEqual((after["start"], after["log"]), (before["start"], before["log"]))
        for part in ("code", "dir"):
            self.assertEqual([c[part] for c in after["cards"]], [c[part] for c in before["cards"]])

    def test_link_to_a_card_that_comes_later(self):
        self.add(card("далі", project="Інший проєкт", after=["сад/ключ"]))     # 5
        self.assertEqual((self.lines(), self.cards()["5"]["status"]), ([], "now"))
        self.add(card("ключ", project="Сад"))                                   # 6
        self.assertEqual((self.lines(), self.cards()["5"]["status"]), ([("5", "6")], "open"))

    def test_each_project_archives_its_own_chain(self):
        self.add(card("далі", project="Інший проєкт", after=["лист", "demo/site"]))  # 5
        self.page()
        board.reply(self.db, "1 1\n2 готово", TODAY)
        shown = self.page()["board"]
        self.assertEqual(self.on_map(), {"3", "4", "5"})  # свій ланцюжок demo пішов, хоч на нього чекав інший проєкт
        self.assertEqual({c["id"]: c["status"] for c in shown["cards"]}["5"], "open")  # ще чекає на свою 3
        board.reply(self.db, "3 готово\n5 готово", TODAY)
        records = {r["id"]: (r["dir"], dict(r["facts"])["Картки"]) for r in self.page()["board"]["records"]}
        self.assertEqual(records, {"r1": ("p1", "№1, №2"), "r3": ("p3", "№3, №5")})
        self.assertEqual(self.on_map(), {"4"})

    def test_circle_across_projects_never_breaks_the_map(self):
        self.add(card("x", after=["інший проєкт/y"]))                  # 5
        self.add(card("y", project="Інший проєкт", after=["demo/x"]))  # 6
        self.assertEqual(len(self.lines()), 1)

    def test_empty_and_crowded(self):
        self.assertEqual(adapter.page(board.connect(":memory:"), TODAY)["board"]["cards"], [])
        for n in range(20):
            self.add(card("k", project=f"проєкт {n}"))
            self.page()
        self.assertFalse([d for d in self.page()["board"]["dirs"] if d["key"].startswith("free")])

    def test_buttons_are_bot_answers(self):
        say = lambda n: [b["say"] for b in self.page()["buttons"][n]]
        self.assertEqual(say("1"), ["1", "2", "пізніше завтра", "відмова", "вже", "свій"])
        self.assertEqual(say("2")[0], "готово")
        for n, buttons in self.page()["buttons"].items():
            for b in buttons:
                got = web.answer(self.db, {"id": n, "a": b["say"], "own": "слово" if b.get("ask") else ""}, TODAY)
                self.assertIn("✅", got)
                self.assertIn("назад", say(n))
                self.assertIn("↩️", web.answer(self.db, {"id": n, "a": "назад"}, TODAY))


class Door(unittest.TestCase):
    """Вхід: лише свій комп'ютер, заголовок від tailscale і своя сторінка."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        db = board.connect(self.home / "board.db")
        with db:
            board.upsert(db, card("cv"))
        db.close()
        self.start()

    def start(self):
        self.server = web.serve(self.home, 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method="GET", path="/", login=True, data=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        self.addCleanup(link.close)
        link.request(method, path, urllib.parse.urlencode(data or {}), {**({"Tailscale-User-Login": "owner"} if login else {}), **headers})
        answer = link.getresponse()
        return answer.status, answer.read().decode("utf-8")

    def test_only_owner(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        for path in (*web.FILES, "/board.json", "/board.db"):
            self.assertEqual(self.ask(path=path, login=False)[0], 403, path)
        self.assertEqual(self.ask("POST", login=False, data={"id": "1", "a": "готово"})[0], 403)
        self.assertEqual(self.ask("POST", data={"id": "1", "a": "готово"}, Origin="https://evil.example")[0], 403)
        self.assertEqual(json.loads(self.ask(path="/board.json")[1])["board"]["cards"][0]["status"], "now")

    def test_files(self):
        for path in web.FILES:
            self.assertEqual(self.ask(path=path)[0], 200, path)
        for path in ("/board.db", "/config.json", "/../bot/board.py", "/core/data.py"):
            self.assertEqual(self.ask(path=path)[0], 404, path)

    def test_long_answer_keeps_its_lines(self):
        own = "перше:\n- пункт\n1 готово\n\nкінець " + "є" * 3000
        got = json.loads(self.ask("POST", data={"id": "1", "a": "свій", "own": own.replace("\n", "\r\n") + "\n"})[1])
        self.assertTrue(got["ok"], got["said"])
        report, = got["page"]["board"]["cards"][0]["reports"]
        self.assertEqual(report["text"], "свій: " + own)
        self.assertEqual(self.ask("POST", data={"id": "1", "a": "свій", "own": "є" * 40_000})[0], 413)

    def test_where_and_how_on_the_card(self):
        how = "крок один\n  python x.py  --all"
        db = board.connect(self.home / "board.db")
        with db:
            board.upsert(db, {**card("a"), "where": "https://example.org/a", "how": how})
            board.upsert(db, {**card("b"), "where": "C:\\dir\\file.txt"})
        db.close()
        data = json.loads(self.ask(path="/board.json")[1])
        texts = [c["text"] for c in data["board"]["cards"][1:]]
        self.assertEqual(texts, [f"Де: https://example.org/a\n\nЯк:\n```\n{how}\n```", "Де:\n```\nC:\\dir\\file.txt\n```"])
        self.assertRegex(data["version"], "^[0-9a-f]{12}$")

    def test_entry_button_on_the_page(self):
        press = lambda: json.loads(self.ask("POST", data={"id": "", "a": "entry"})[1])
        self.assertEqual(json.loads(self.ask(path="/board.json")[1])["entry"], "")
        self.assertFalse(press()["ok"])  # без ключа в config.json кнопки нема
        (self.home / "config.json").write_text('{"entry": "кнопка", "token": "t"}', encoding="utf-8")
        got = press()
        self.assertEqual((got["ok"], got["said"].splitlines()[0]), (True, "Попросив запустити."))
        self.assertEqual(got["page"]["entry"], "кнопка")
        self.assertNotIn('"token"', self.ask(path="/board.json")[1])

    def test_refresh_from_the_page(self):
        post = lambda: json.loads(self.ask("POST", data={"id": "", "a": "refresh"})[1])
        data = lambda: json.loads(self.ask(path="/board.json")[1])
        self.assertEqual((data()["collector"], data()["refreshed"]), (False, None))
        first = post()
        self.assertEqual((first["ok"], first["said"].split(":")[0]), (True, "Комп мовчить"))
        self.assertEqual(post()["ask"], first["ask"])  # подвійне натискання не плодить запитів
        db = board.connect(self.home / "board.db")
        self.addCleanup(db.close)
        board.entry.alive(db, "pc", False)
        self.assertEqual(post()["said"], "Оновлюю з компа й Лондона…")
        self.assertEqual([a["kind"] for a in board.entry.asks(db, 0)], ["оновити"])
        self.assertTrue(board.entry.take(db, first["ask"], "pc"))
        board.entry.refreshed(db, first["ask"], "нових 2")
        got = data()
        self.assertEqual((got["collector"], got["refreshed"]["id"], got["refreshed"]["text"]), (True, first["ask"], "нових 2"))
        self.assertGreater(post()["ask"], first["ask"])

    def test_light_schedule_is_kept_and_checked(self):
        db = board.connect(":memory:")
        self.assertIsNone(board.entry.last_light(db))
        self.assertEqual(board.entry.light(db, {"group": "1.1", "days": {"2030-05-01": [["4:00", "07:00"], ["22:00", "24:00"]], "2030-05-02": []}}), "")
        self.assertEqual(board.entry.last_light(db)["days"], {"2030-05-01": [["04:00", "07:00"], ["22:00", "24:00"]], "2030-05-02": []})
        for wrong in ([], {"days": {}}, {"group": "1", "days": {"завтра": []}}, {"group": "1", "days": {"2030-05-01": [["25:00", "26:00"]]}}):
            self.assertTrue(board.entry.light(db, wrong), wrong)
        self.assertEqual(board.entry.last_light(db)["group"], "1.1")

    def test_health_from_two_machines(self):
        data = lambda: json.loads(self.ask(path="/board.json")[1])
        self.assertEqual(data()["health"], {})
        db = board.connect(self.home / "board.db")
        self.addCleanup(db.close)
        self.assertTrue(board.entry.health(db, "pc", {"не": "масив"}))
        self.assertEqual(board.entry.health(db, "pc", [{"name": "збір", "state": "ok", "project": "demo", "last": "2030-05-01T10:00:00+00:00"}]), "")
        self.assertEqual(board.entry.health(db, "london", [{"name": "бот", "state": "щось", "note": "x" * 500}]), "")
        got = data()["health"]
        self.assertEqual(sorted(got), ["london", "pc"])
        self.assertEqual((got["london"]["items"][0]["state"], len(got["london"]["items"][0]["note"])), ("bad", 120))
        self.assertEqual((got["pc"]["items"][0]["project"], got["london"]["items"][0]["project"]), ("demo", ""))

    def test_watch_list_and_marks(self):
        data = lambda: json.loads(self.ask(path="/board.json")[1])["watch"]
        self.assertEqual(data(), [])
        db = board.connect(self.home / "board.db")
        self.addCleanup(db.close)
        self.assertTrue(board.watch.put(db, [{"без": "назви"}]))
        self.assertEqual(board.watch.put(db, [{"title": "Перший фільм", "date": "2030-05-01"}, {"title": "Другий"}]), "")
        first = data()[0]["key"]
        status, _ = self.ask("POST", data={"a": "watch", "id": first, "mark": "liked", "own": " добре "})
        self.assertEqual(status, 200)
        self.assertEqual((data()[0]["mark"], data()[0]["text"]), ("liked", "добре"))
        self.assertIn("❓", board.watch.mark(db, "нема", "no", ""))
        self.assertIn("❓", board.watch.mark(db, first, "чуже", ""))
        board.watch.put(db, [{"title": "Другий"}])  # оцінене не губиться, коли випало зі списку
        self.assertEqual([(i["title"], i["mark"]) for i in data()], [("Другий", ""), ("Перший фільм", "liked")])
        board.watch.mark(db, first, "", "")
        self.assertEqual([i["title"] for i in data()], ["Другий"])

    def test_task_from_the_page_field(self):
        post = lambda project, own: json.loads(self.ask("POST", data={"id": project, "a": "task", "own": own})[1])
        db = board.connect(self.home / "board.db")
        self.addCleanup(db.close)
        self.assertEqual(board.put_projects(db, ["Demo", "порожній", " "]), "")
        self.assertTrue(board.put_projects(db, {"не": "список"}))
        self.assertEqual(json.loads(self.ask(path="/board.json")[1])["projects"], ["demo", "порожній"])
        self.assertFalse(post("чужий", "щось")["ok"])
        self.assertFalse(post("порожній", " \n ")["ok"])
        long = "зроби " + "дуже " * 40 + "довге\nі другий рядок"
        got = post("порожній", long)
        self.assertEqual(got["said"], "✅ Записав: №2 у «порожній».")
        card = next(c for c in got["page"]["board"]["cards"] if c["id"] == "2")
        self.assertEqual((card["status"], card["part"], card["title"][-1]), ("open", "задача", "…"))
        self.assertEqual(card["form"], "task")
        self.assertIn("і другий рядок", card["text"])
        self.assertEqual([(a["kind"], a["text"]) for a in board.entry.asks(db, 0)], [("задача", "порожній")])
        self.assertEqual([b["say"] for b in got["page"]["buttons"]["2"] if "say" in b], ["готово", "відмова", "вже"])
        self.assertEqual([b["act"] for b in got["page"]["buttons"]["2"] if "act" in b], ["allow", "edit"])
        # сесії проєкту вона видна зі своїм ключем, власнику окремо від того, що чекає на нього
        self.assertEqual(board.unclosed(db, "порожній"),
                         [{"id": 2, "project": "порожній", "key": "задача-2", "kind": "задача", "text": " ".join(long.split()), "state": "open",
                           "allow": "", "edited": "", "was": ""}])
        said = board.listing(db, TODAY)
        self.assertLess(said.index("Чекає на тебе"), said.index("Твої задачі сесіям (1)"))
        self.assertNotIn("зроби", said.split("Твої задачі")[0])
        # переписати її сесія не може, закрити може
        row = {"project": "порожній", "key": "задача-2", "at": "2999-01-01T00:00:00+00:00"}
        with db:
            self.assertEqual(board.upsert(db, {**row, "text": "інше"}), "")
            self.assertEqual(board.upsert(db, {**row, "done": "тести"}), "закрита")
        self.assertEqual(board.unclosed(db, "порожній"), [])

    def test_launch_from_the_page_field(self):
        post = lambda project, own="": json.loads(self.ask("POST", data={"id": project, "a": "launch", "own": own})[1])
        db = board.connect(self.home / "board.db")
        self.addCleanup(db.close)
        board.put_projects(db, ["demo"])
        self.assertFalse(post("чужий")["ok"])
        self.assertIn("Комп мовчить", post("demo", "спершу звук\nпотім решта")["said"])
        self.assertIn("Уже попросив", post("demo")["said"])  # порожній повтор не дублюється, нові слова не губляться
        web.entry.alive(db, "pc", False)
        self.assertIn("✅", post("demo", "ще одне")["said"])
        self.assertEqual([(a["kind"], json.loads(a["text"])["text"]) for a in board.entry.asks(db, 0)],
                         [("оркестратор", "спершу звук\nпотім решта"), ("оркестратор", "ще одне")])

    def test_answer_from_card_and_restart(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        got = json.loads(self.ask("POST", data={"id": "1", "a": "готово"}, Origin=origin)[1])
        self.assertTrue(got["ok"])
        self.assertEqual(got["said"], "✅ №1: готово")
        self.assertFalse(json.loads(self.ask("POST", data={"id": "9", "a": "готово"})[1])["ok"])
        before = self.ask(path="/board.json")[1]
        self.start()
        self.assertEqual(self.ask(path="/board.json")[1], before)


if __name__ == "__main__":
    unittest.main()
