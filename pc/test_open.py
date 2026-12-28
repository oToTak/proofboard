"""Що відкриває посилання з дошки. python -m unittest discover -s pc"""

import tempfile
import unittest
import urllib.parse
from pathlib import Path

import open as opener


def link(path) -> str:
    return "boardopen:" + urllib.parse.quote(str(path), safe="")


@unittest.skipUnless(__import__("os").name == "nt", "лише Windows")
class Plan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "тека з пробілом"
        self.home.mkdir()
        for name in ("звіт.md", "run.bat", "page.html"):
            (self.home / name).write_text("x", encoding="utf-8")

    def test_folder_and_documents_open_the_rest_is_only_shown(self):
        self.assertEqual(opener.plan(link(self.home)), ("folder", f"{self.home}\\"))
        self.assertEqual(opener.plan(link(self.home / "звіт.md")), ("file", str(self.home / "звіт.md")))
        self.assertEqual(opener.plan(link(str(self.home / "звіт.md").replace("\\", "/")))[0], "file")
        for name in ("run.bat", "page.html"):
            self.assertEqual(opener.plan(link(self.home / name))[0], "show")

    def test_refuses_what_is_not_a_local_path(self):
        for path in (r"\\server\share\a.txt", "//server/share", "notepad", "https://example.org", r"tasks\handoff.md",
                     str(self.home / "нема.md"), str(self.home / "звіт.md:stream"), f'{self.home}" /x "'):
            self.assertEqual(opener.plan(link(path))[0], "", path)
        self.assertEqual(opener.plan("other:C%3A%5C")[0], "")


if __name__ == "__main__":
    unittest.main()
