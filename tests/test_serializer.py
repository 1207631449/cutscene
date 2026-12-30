import tempfile
import unittest
from pathlib import Path
from cutscene.checker import check
from cutscene.expr import parse_expr
from cutscene.parser import parse_story
from cutscene.serializer import format_expr, serialize_story, story_to_dict


class Serialization(unittest.TestCase):
    def roundtrip(self, path):
        first = parse_story(path)
        data = story_to_dict(first)
        text = serialize_story(data)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "story.md"
            dest.write_text(text, encoding="utf-8")
            second = parse_story(dest)
            self.assertEqual(check(second, skip_media_check=True), [])
            after = story_to_dict(second)
            self.assertEqual(serialize_story(after), text)
            for model in (data, after):
                for scene in model["scenes"]:
                    scene.pop("line")
                    scene.pop("lines")
                    for c in scene["choices"]:
                        c.pop("line")
            self.assertEqual(data, after)
        return text

    def test_nocturne(self):
        path = Path(__file__).resolve().parents[1] / "examples/nocturne07/story.md"
        text = self.roundtrip(path)
        self.assertEqual(text.count("\n## "), 10)
        self.assertIn("when: has_key == true and trust >= 2", text)

    def test_special(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "story.md"
            path.write_text(
                r"""---
title: '夜: #2'
start: intro
vars: {trust: 0, tag: 'yes'}
---
<!-- note -->
## intro 开场
第一行
第二行
on_enter: trust = trust + (2 - 1)
- 确认 [A] -> end [when: not (trust < 1 or tag == "a,b;\"\\\n"), set: trust -= 1; tag = "你好", default]
## end
ending: true
""",
                encoding="utf-8",
            )
            text = self.roundtrip(path)
            self.assertNotIn("note", text)
            self.assertIn('set: trust -= 1, tag = "你好"', text)

    def test_expressions(self):
        for source in [
            "0.00000000001",
            "1 - (2 - 3)",
            "(a == b) != (c < d)",
            "not a and (b and c)",
            "a || !b && c",
            r'"\\\n\t\r\""',
        ]:
            node = parse_expr(source)
            self.assertEqual(parse_expr(format_expr(node)), node)
