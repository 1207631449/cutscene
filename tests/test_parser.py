from pathlib import Path
import tempfile, unittest
from cutscene.parser import parse_story


class Parser(unittest.TestCase):
    def parse(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "story.md"
            p.write_text(text, encoding="utf-8")
            return parse_story(p)

    def test_story(self):
        st = self.parse(
            """---
title: 电影
start: a
vars: {trust: 0, chip: false}
---
<!-- two
lines -->
## a 城市
video: 电影 01.mp4
字幕
<!-- hello -->简介
prompt: 你呢？
on_enter: trust += 1
- 逃跑 -> b [when: trust >= 1, set: trust += 1; chip = true, default]
## b
video: b.mp4
ending: true
"""
        )
        self.assertFalse(st.diagnostics)
        self.assertEqual((st.subtitle, st.fps, st.resolution), ("", 30, "1280x720"))
        a = st.scenes["a"]
        self.assertEqual((a.line, a.lines["video"], a.prompt_at), (8, 9, -3.5))
        self.assertEqual(a.caption, "字幕\n简介")
        self.assertEqual(a.title, "城市")
        self.assertEqual(a.prompt, "你呢？")
        self.assertEqual(a.on_enter[0].name, "trust")
        c = a.choices[0]
        self.assertEqual(
            (c.line, c.text, c.target, c.default, len(c.mutations)),
            (14, "逃跑", "b", True, 2),
        )
        self.assertEqual(st.scenes["b"].title, "b")

    def test_bad_header(self):
        for header in [
            "",
            "---\na: x\n---",
            "---\nvars: [\n---",
            "---\ntitle: 1\nstart: a\n---",
            "---\ntitle: t\nstart: a\nvars: {x: []}\n---",
        ]:
            self.assertEqual(self.parse(header).diagnostics[0].code, "E001")
