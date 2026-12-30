import json, shutil, hashlib
from pathlib import Path
from dataclasses import asdict
from .parser import parse_story
from .checker import check, format_report
from .media import prepare


def build(path, out):
    st = parse_story(path)
    issues = check(st)
    print(format_report(issues))
    if any(d.code.startswith("E") for d in issues):
        raise ValueError("build stopped")
    out = Path(out)
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)
    hits = 0
    for scene in st.scenes.values():
        scene.video, scene.thumbnail, hit = prepare(
            st.path.parent / scene.video,
            media,
            st.path.parent / ".cutscene-cache",
            st.resolution,
            st.fps,
        )
        hits += hit
    data = asdict(st)
    for key in ("path", "diagnostics", "lines"):
        del data[key]
    data["revision"] = hashlib.sha256(
        json.dumps(data, sort_keys=True).encode("utf-8")
    ).hexdigest()
    for name in ("index.html", "style.css", "player.js"):
        shutil.copyfile(Path(__file__).with_name("runtime") / name, out / name)
    (out / "story.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{out} | cache hits {hits}/{len(st.scenes)}")
    return hits
