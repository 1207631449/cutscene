import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
from cutscene.parser import parse_story
from cutscene.checker import check

BASE = """---
title: test
start: a
vars:
  x: 0
---
## a
video: v.mp4
- ok -> b [when: x == 0, default]
## b
video: v.mp4
ending: true
"""


class Checker(unittest.TestCase):
    def issues(self, text, skip=False):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("cutscene.checker.probe", return_value=6),
        ):
            path = Path(tmp) / "story.md"
            path.write_text(text, encoding="utf-8")
            (path.parent / "v.mp4").touch()
            return [(d.code, d.line) for d in check(parse_story(path), skip)]

    def test_clean(self):
        self.assertEqual(self.issues(BASE), [])
        self.assertEqual(
            self.issues(
                BASE.replace("x == 0", "x == 1").replace(
                    "ending: true", "ending: true\non_enter: x += 1"
                )
            ),
            [],
        )
        self.assertEqual(self.issues(BASE.replace("v.mp4", "missing"), True), [])

    def test_diagnostics(self):
        for code, line, old, new in [
            ("E001", 3, "start: a", "start: 2"),
            ("E002", 13, "ending: true", "ending: true\n## a"),
            ("E003", 9, "-> b", "-> nowhere"),
            ("E003", 3, "start: a", "start: lost"),
            ("E003", 12, "ending: true", "next: lost"),
            ("E003", 13, "ending: true", "ending: true\ndefault: lost"),
            ("E004", 10, "ending: true", ""),
            ("E005", 8, "v.mp4", "absent.mp4"),
            ("E006", 9, "x == 0", "x = 0"),
            ("E006", 9, "default]", "set: x *= 2]"),
            ("E006", 13, "ending: true", "ending: true\non_enter: x++"),
            ("E007", 9, "x == 0", "y == 0"),
            ("E007", 9, "default]", "set: y = x]"),
            ("E008", 10, "## b", "default: a\n## b"),
            ("E008", 10, "## b", "- again -> a [default]\n## b"),
            ("E009", 13, "ending: true", "ending: true\nnext: a"),
            ("E009", 10, "## b", "next: b\n## b"),
            (
                "W001",
                13,
                "ending: true",
                "ending: true\n## c\nvideo: v.mp4\nending: true",
            ),
            ("W002", 9, "x == 0", "x > 1"),
            ("W003", 5, "x == 0", "true"),
            ("W004", 10, "## b", "prompt_at: -10\n## b"),
            ("W004", 10, "## b", "countdown: 4\n## b"),
            ("W005", 7, "ending: true", "next: a"),
        ]:
            with self.subTest(code=code, new=new):
                self.assertIn((code, line), self.issues(BASE.replace(old, new, 1)))
