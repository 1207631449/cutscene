import unittest
from cutscene.expr import parse_expr, evaluate, references, mutations, apply_mutations


class Expressions(unittest.TestCase):
    def test_precedence(self):
        node = parse_expr("not x < -2 && (ok || !FALSE) and name == '星'")
        self.assertEqual(references(node), {"x", "ok", "name"})
        self.assertIs(evaluate(node, dict(x=0, ok=False, name="星")), True)
        self.assertFalse(evaluate(parse_expr("true == 1"), {}))
        self.assertTrue(evaluate(parse_expr("true or unknown"), {}))

    def test_writes(self):
        state = {"x": 2}
        apply_mutations(
            mutations(r"""x += .5; y = x - -2, name = 'A,;\'B', ok = TrUe, x -= 1"""),
            state,
        )
        self.assertEqual(state, dict(x=1.5, y=4.5, name="A,;'B", ok=True))

    def test_invalid(self):
        for expr in [
            "",
            "foo()",
            "a.b",
            "x[0]",
            "1 * 2",
            "(true",
            "!",
            "1 1",
            "true < 2 < 4",
            "'bad",
            "2#",
        ]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                parse_expr(expr)
        for expr in ["a += other", "a=1,", "a==1", "x /= 2"]:
            with self.assertRaises(ValueError):
                mutations(expr)
        with self.assertRaises(ValueError):
            parse_expr("x + 1", False)
        with self.assertRaises(ValueError):
            evaluate(parse_expr("'x' + 2"), {})
