import json, sys
from dataclasses import asdict
from collections import defaultdict, deque
from .models import Diagnostic
from .expr import evaluate, references
from .media import probe


def flood(graph, seeds):
    seen = set(seeds)
    todo = deque(seen)
    while todo:
        for key in graph[todo.popleft()]:
            if key not in seen:
                seen.add(key)
                todo.append(key)
    return seen


def check(st, skip_media_check=False):
    issues = st.diagnostics.copy()

    def report(*args):
        issues.append(Diagnostic(*args))

    graph, reverse = defaultdict(set), defaultdict(set)
    declared = set(st.vars)
    used, written = set(), set()

    def record(names, line):
        used.update(names)
        for name in sorted(names - declared):
            report("E007", line, "undeclared " + name)

    def writes(items, line):
        for m in items:
            written.add(m.name)
            record({m.name} | references(m.expr), line)

    def target(key, line):
        if key and key not in st.scenes:
            report("E003", line, "unknown target " + key)

    target(st.start, st.lines.get("start", 1))
    for s in st.scenes.values():

        def at(field):
            return s.lines.get(field, s.line)

        target(s.default, at("default"))
        target(s.next, at("next"))
        writes(s.on_enter, at("on_enter"))
        marked = None
        for c in s.choices:
            target(c.target, c.line)
            record(references(c.when), c.line)
            writes(c.mutations, c.line)
            if c.default:
                if marked or (s.default and s.default != c.target):
                    report("E008", c.line, "conflicting defaults")
                marked = c
            graph[s.id].add(c.target)
        if s.default and s.default not in graph[s.id]:
            report("E008", at("default"), "default must be a choice")
        if s.next:
            graph[s.id].add(s.next)
        for dest in graph[s.id]:
            reverse[dest].add(s.id)
        if not graph[s.id] and not s.ending:
            report("E004", s.line, "dead end " + s.id)
        if (s.ending and graph[s.id]) or (s.next and s.choices):
            report(
                "E009",
                max(at("ending"), at("next"), s.choices[0].line if s.choices else 0),
                "conflicting exits",
            )
        if not s.video:
            if not skip_media_check:
                report("E005", s.line, "missing video directive")
        elif not skip_media_check:
            path = st.path.parent / s.video
            if not path.is_file():
                report("E005", at("video"), "missing " + s.video)
            else:
                d = s.duration = probe(path)
                if d and (s.choices or "prompt_at" in s.lines or s.countdown):
                    t = s.prompt_at if s.prompt_at >= 0 else d + s.prompt_at
                    if not 0 <= t <= d:
                        report("W004", at("prompt_at"), "prompt clamped to clip")
                    if s.countdown and max(0, t) + s.countdown > d + 0.001:
                        report("W004", at("countdown"), "timer extends beyond clip")
    reachable = flood(graph, [st.start])
    exits = flood(reverse, [s.id for s in st.scenes.values() if s.ending])
    for s in st.scenes.values():
        if s.id not in reachable:
            report("W001", s.line, "unreachable " + s.id)
        elif s.id not in exits:
            report("W005", s.line, "no route to ending from " + s.id)
        for c in s.choices:
            names = references(c.when)
            if c.when and names <= declared - written and not evaluate(c.when, st.vars):
                report("W002", c.line, "always false " + c.text)
    for name in sorted(declared - used):
        report("W003", st.lines["vars." + name], "unused " + name)
    return sorted(issues, key=lambda x: (x.line, x.code))


def format_report(issues, as_json=False):
    if as_json:
        return json.dumps([asdict(d) for d in issues], ensure_ascii=False)
    errors = sum(d.code.startswith("E") for d in issues)

    def row(d):
        msg = f"{d.code} line {d.line}  {d.message}"
        return (
            f"\033[{31 if d.code.startswith('E') else 33}m{msg}\033[0m"
            if sys.stdout.isatty()
            else msg
        )

    return "\n".join(
        [*map(row, issues), f"{errors} errors, {len(issues)-errors} warnings"]
    )
