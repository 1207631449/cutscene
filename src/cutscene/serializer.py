"""Canonical Markdown for the visual editor. Source comments are not AST nodes."""

from dataclasses import asdict
from decimal import Decimal
import yaml
from .expr import LEVELS
from .models import Story

FIELDS = ("title", "subtitle", "start", "resolution", "fps", "vars")
PREC = {op: i for i, ops in enumerate(LEVELS) for op in ops}


def format_expr(node, minimum=0):
    if not node:
        return ""
    op, value, *rest = node
    if op == "var":
        return value
    if op == "lit":
        if isinstance(value, str):
            escapes = {"\\": "\\\\", '"': '\\"', "\n": "\\n", "\r": "\\r", "\t": "\\t"}
            return '"' + "".join(escapes.get(c, c) for c in value) + '"'
        if type(value) is bool:
            return str(value).lower()
        # The grammar accepts decimals but no scientific notation.
        return format(Decimal(str(value)), "f").removesuffix(".0")
    level = PREC[op]
    if op == "not":
        text = "not " + format_expr(value, level)
    else:
        left = format_expr(value, level + (level == 3))
        text = f"{left} {op} {format_expr(rest[0], level + 1)}"
    return f"({text})" if level < minimum else text


def format_mutations(items):
    return ", ".join(f"{m.name} {m.op} {format_expr(m.expr)}" for m in items)


def story_to_dict(st: Story) -> dict:
    data = {k: getattr(st, k) for k in FIELDS}
    data["scenes"] = []
    for scene in st.scenes.values():
        row = asdict(scene)
        row["on_enter_text"] = format_mutations(scene.on_enter)
        for choice, item in zip(scene.choices, row["choices"]):
            item["when_text"] = format_expr(choice.when)
            item["set_text"] = format_mutations(choice.mutations)
        data["scenes"].append(row)
    return data


def serialize_story(data: dict) -> str:
    header = {k: data[k] for k in FIELDS if k in data}
    raw = yaml.safe_dump(header, allow_unicode=True, sort_keys=False, width=10**7)
    lines = ["---", raw.rstrip(), "---"]
    for scene in data["scenes"]:
        lines.extend(["", f"## {scene['id']} {scene.get('title', '')}".rstrip()])

        def put(key, value):
            if value is not None and value != "":
                lines.append(f"{key}: {value}")

        put("video", scene.get("video"))
        if scene.get("caption"):
            lines.append(scene["caption"])
        put("on_enter", scene.get("on_enter_text"))
        put("prompt", scene.get("prompt"))
        timing = scene.get("prompt_at")
        if (
            timing != -3.5
            or "prompt_at" in scene.get("lines", {})
            or scene.get("choices")
        ):
            put("prompt_at", timing)
        for key in ("countdown", "default", "next"):
            put(key, scene.get(key))
        if scene.get("ending"):
            put("ending", "true")
        put("ending_title", scene.get("ending_title"))
        for c in scene.get("choices", []):
            meta = [
                f"{k}: {c[k+'_text']}" for k in ("when", "set") if c.get(k + "_text")
            ]
            if c.get("default"):
                meta.append("default")
            suffix = f" [{', '.join(meta)}]" if meta else ""
            lines.append(f"- {c['text']} -> {c['target']}{suffix}")
    return "\n".join(lines) + "\n"
