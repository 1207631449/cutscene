"""JSON array AST. Both runtimes use finite binary64 numbers and strict types."""

import re, math
from .models import VarMutation

ID = r"[a-zA-Z_][a-zA-Z0-9_]*"
NUMBER = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
STRING = r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*" """
TOKEN = re.compile(f"{STRING.strip()}|{NUMBER}|{ID}|==|!=|<=|>=|&&|[|][|]|[!()+<>-]")
LEVELS = [
    ("or", "||"),
    ("and", "&&"),
    ("not", "!"),
    ("==", "!=", "<", ">", "<=", ">="),
    ("+", "-"),
]


def finite(n):
    if not math.isfinite(n):
        raise ValueError("non-finite number")
    return n


def parse_expr(source, arithmetic=True):
    tokens = []
    i = 0
    while i < len(source):
        if source[i].isspace():
            i += 1
            continue
        m = TOKEN.match(source, i)
        if not m or len(tokens) >= 256:
            raise ValueError("invalid or excessive tokens")
        tokens.append(m.group())
        i = m.end()
    tokens.reverse()

    def peek():
        return tokens[-1] if tokens else ""

    def read(level=0):
        if level < len(LEVELS):
            ops = LEVELS[level]
            if level == 2:
                if peek() in ops:
                    tokens.pop()
                    return ["not", read(level)]
                return read(level + 1)
            node = read(level + 1)
            while peek() in ops:
                op = tokens.pop()
                if level == 4 and not arithmetic:
                    raise ValueError("arithmetic only in assignment")
                node = [{"&&": "and", "||": "or"}.get(op, op), node, read(level + 1)]
                if level == 3:
                    break
            return node
        if not tokens:
            raise ValueError("expected operand")
        t = tokens.pop()
        if t == "(":
            node = read()
            if peek() != ")":
                raise ValueError("expected )")
            tokens.pop()
            return node
        if t in ("-", "+") and re.fullmatch(NUMBER, peek()):
            t += tokens.pop()
        if t[0] in "\"'":
            return [
                "lit",
                re.sub(
                    r"\\(.)",
                    lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m[1], m[1]),
                    t[1:-1],
                ),
            ]
        if t.lower() in ("true", "false"):
            return ["lit", t.lower() == "true"]
        if re.fullmatch(ID, t) and t not in ("and", "or", "not"):
            return ["var", t]
        if re.fullmatch("[+-]?" + NUMBER, t):
            return ["lit", finite(float(t))]
        raise ValueError("bad operand " + t)

    result = read()
    if tokens:
        raise ValueError("unexpected " + peek())
    return result


def split_items(s):
    start = 0
    for m in re.finditer(STRING.strip() + r"|[,;]", s):
        if m.group() in (",", ";"):
            yield s[start : m.start()].strip()
            start = m.end()
    yield s[start:].strip()


def mutations(s):
    result = []
    for part in split_items(s):
        m = re.fullmatch(rf"({ID})\s*(\+=|-=|=)\s*(.+)", part)
        if not m or (m[2] != "=" and not re.fullmatch("[+-]?" + NUMBER, m[3])):
            raise ValueError("bad assignment " + part)
        result.append(VarMutation(m[1], m[2], parse_expr(m[3])))
    return result


def references(node):
    if not node or node[0] == "lit":
        return set()
    if node[0] == "var":
        return {node[1]}
    return set().union(*(references(n) for n in node[1:]))


def evaluate(node, state):
    op = node[0]
    if op == "lit":
        return node[1]
    if op == "var":
        x = state[node[1]]
        return finite(float(x)) if type(x) in (int, float) else x
    a = evaluate(node[1], state)
    if op == "not":
        return not a
    if op == "and":
        return bool(a and evaluate(node[2], state))
    if op == "or":
        return bool(a or evaluate(node[2], state))
    b = evaluate(node[2], state)
    same = type(a) == type(b)
    if op == "==":
        return same and a == b
    if op == "!=":
        return not same or a != b
    if op in ("+", "-"):
        if not same or type(a) != float:
            raise ValueError("numeric operands required")
        return finite(a + b if op == "+" else a - b)
    if not same:
        return False
    return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]


def apply_mutations(items, state):
    for item in items:
        rhs = (
            item.expr if item.op == "=" else [item.op[0], ["var", item.name], item.expr]
        )
        state[item.name] = evaluate(rhs, state)
