#!/usr/bin/env python3
"""Перевірка перед злиттям гілки: `python check.py` з кореня репо.
0 пройшли, 77 тут не запустити (треба Windows чи GPU), інше впали. Без мережі й секретів.
Кожен Python-файл розбирається, далі тести."""
import os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def syntax():
    """Кожен Python-файл репо розбирається (нічого не запускає й не пише)."""
    names = subprocess.run(["git", "ls-files", "-z", "--", "*.py", "*.pyw"], cwd=ROOT, capture_output=True,
                           check=True).stdout.decode("utf-8").split("\0")
    bad = []
    for name in names:
        if name and (ROOT / name).is_file():
            try:
                compile((ROOT / name).read_bytes(), name, "exec")
            except (SyntaxError, ValueError) as e:
                bad.append(f"{name}: {e}")
    return bad


TESTS = [[p.relative_to(ROOT).as_posix()] for d in ("bot", "pc") for p in sorted(ROOT.glob(f"{d}/test_*.py"))]
TESTS.append(["-m", "unittest", "discover", "-s", "core/tests", "-t", "."])


def main():
    failed = syntax()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:     # справжню домашню теку тести не бачать
        env = {**os.environ, "HOME": home, "USERPROFILE": home, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        for args in TESTS:
            if subprocess.run([sys.executable, *args], cwd=ROOT, env=env, stdin=subprocess.DEVNULL).returncode:
                failed.append(" ".join(args))
    print("впало: " + "; ".join(failed) if failed else "усе пройшло")
    return 1 if failed else 0


sys.exit(main())
