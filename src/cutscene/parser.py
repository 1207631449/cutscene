import math, re
from pathlib import Path
import yaml
from .models import Story, Scene, Choice, Diagnostic
from .expr import ID, mutations, split_items, parse_expr


def header(st, raw):
    data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ValueError("expected YAML mapping")
    for k, v in yaml.compose(raw, Loader=yaml.SafeLoader).value:
        line = k.start_mark.line + 2
        if k.value in st.lines:
            raise ValueError("duplicate field " + k.value)
        st.lines[k.value] = line
        if k.value == "vars" and isinstance(v, yaml.MappingNode):
            for name, _ in v.value:
                key = "vars." + name.value
                if key in st.lines:
                    raise ValueError("duplicate variable")
                st.lines[key] = name.start_mark.line + 2
    for key in ("title", "start", "subtitle", "resolution", "fps", "vars"):
        value = data.get(key, getattr(st, key))
        valid = type(value) == type(getattr(st, key))
        if valid and key == "title":
            valid = value.strip()
        if valid and key == "start":
            valid = re.fullmatch(ID, value)
        if valid and key == "fps":
            valid = value > 0
        if valid and key == "resolution":
            valid = re.fullmatch("[1-9][0-9]*x[1-9][0-9]*", value) and all(
                int(n) % 2 == 0 for n in value.split("x")
            )
        if valid and key == "vars":
            valid = all(
                isinstance(k, str)
                and re.fullmatch(ID, k)
                and type(x) in (str, bool, int, float)
                and (type(x) != float or math.isfinite(x))
                and (type(x) != int or abs(x) <= 2**53 - 1)
                for k, x in value.items()
            )
        if valid:
            setattr(st, key, value)
        else:
            st.diagnostics.append(
                Diagnostic("E001", st.lines.get(key, 1), "missing or invalid " + key)
            )


def option(scene, s, line):
    m = re.fullmatch(rf"-\s+(.+?)\s*->\s*({ID})(?:\s*\[(.*)\])?", s)
    if not m:
        raise ValueError("invalid choice")
    c = Choice(m[1], m[2], line)
    scene.choices.append(c)
    if m[3] is None:
        return
    setting = False
    for part in split_items(m[3]):
        if part == "default":
            if c.default:
                raise KeyError("duplicate default")
            c.default = True
            setting = False
        elif part.startswith("when:") and c.when is None:
            c.when = parse_expr(part[5:], False)
            setting = False
        elif part.startswith("set:") or setting:
            setting = True
            c.mutations.extend(mutations(part.removeprefix("set:")))
        else:
            raise ValueError("invalid metadata " + part)


def parse_story(path):
    path = Path(path)
    st = Story(path)
    lines = path.read_text(encoding="utf-8").removeprefix("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in lines[1:]:
        st.diagnostics.append(Diagnostic("E001", 1, "missing YAML frontmatter"))
        return st
    end = lines.index("---", 1)
    try:
        header(st, "\n".join(lines[1:end]))
    except (ValueError, yaml.YAMLError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        st.diagnostics.append(Diagnostic("E001", mark.line + 2 if mark else 1, str(e)))
    scene = None
    body = re.sub(
        r"<!--.*?-->",
        lambda m: "\n" * m[0].count("\n"),
        "\n".join(lines[end + 1 :]),
        flags=re.S,
    )
    for i, row in enumerate(body.splitlines(), end + 2):
        s = row.strip()
        if not s:
            continue
        if s.startswith("## "):
            m = re.fullmatch(rf"##\s+({ID})(?:\s+(.+))?", s)
            if not m:
                st.diagnostics.append(Diagnostic("E009", i, "invalid scene id"))
                scene = None
                continue
            scene = Scene(m[1], m[2] or m[1], i)
            if scene.id in st.scenes:
                st.diagnostics.append(Diagnostic("E002", i, "duplicate " + scene.id))
            else:
                st.scenes[scene.id] = scene
            continue
        if scene is None:
            continue
        key, sep, value = s.partition(":")
        value = value.strip()
        try:
            if s.startswith("- "):
                option(scene, s, i)
                continue
            if (
                not sep
                or key
                not in "video prompt prompt_at countdown default next on_enter ending ending_title".split()
            ):
                scene.caption = (scene.caption + "\n" + s).strip()
                continue
            if key in scene.lines:
                raise ValueError("duplicate " + key)
            scene.lines[key] = i
            if key == "on_enter":
                value = mutations(value)
            elif key in ("prompt_at", "countdown"):
                value = float(value)
                if not math.isfinite(value) or (key == "countdown" and value <= 0):
                    raise ValueError("invalid " + key)
            elif key == "ending":
                if value.lower() not in ("true", "false"):
                    raise ValueError("invalid ending")
                value = value.lower() == "true"
            elif key in ("next", "default") and not re.fullmatch(ID, value):
                raise ValueError("invalid target")
            elif key == "video" and Path(value).is_absolute():
                raise ValueError("expected relative video path")
            setattr(scene, key, value)
        except (KeyError, ValueError) as e:
            code = (
                "E008"
                if isinstance(e, KeyError) or key == "default"
                else "E006" if key == "on_enter" or s.startswith("- ") else "E009"
            )
            st.diagnostics.append(Diagnostic(code, i, str(e)))
    return st
