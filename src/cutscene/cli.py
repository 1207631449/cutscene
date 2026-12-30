import argparse, sys, subprocess
from pathlib import Path
from . import __version__
from .parser import parse_story
from .checker import check, format_report
from .builder import build
from .server import server


def main(argv=None):
    p = argparse.ArgumentParser(prog="cutscene")
    p.add_argument("--version", action="version", version=__version__)
    commands = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("init", "demo", "check", "build", "serve"):
        sub = commands.add_parser(cmd)
        sub.add_argument("path", type=Path)
        if cmd == "check":
            sub.add_argument("--skip-media-check", action="store_true")
            sub.add_argument("--json", action="store_true")
        if cmd == "build":
            sub.add_argument("-o", "--output", type=Path, default=Path("dist"))
        if cmd == "serve":
            sub.add_argument("--port", type=int, default=8000)
            sub.add_argument("--host", default="127.0.0.1")
    studio = commands.add_parser("studio", help="Open Cutscene Studio")
    studio.add_argument("path", nargs="?", type=Path)
    studio.add_argument("--host", default="127.0.0.1")
    studio.add_argument("--port", type=int, default=18088)
    studio.add_argument("--no-browser", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.cmd == "studio":
            from .studio import run

            run(a.path, a.port, a.host, a.no_browser)
        if a.cmd == "check":
            issues = check(parse_story(a.path), a.skip_media_check)
            print(format_report(issues, a.json))
            return int(any(d.code.startswith("E") for d in issues))
        if a.cmd == "build":
            build(a.path, a.output)
        if a.cmd == "init":
            a.path.mkdir(exist_ok=True, parents=True)
            with (a.path / "story.md").open("x", encoding="utf-8") as f:
                f.write(
                    "---\ntitle: First film\nstart: intro\n---\n## intro\nvideo: intro.mp4\nending: true\n"
                )
        if a.cmd == "demo":
            from .demo_gen import generate

            generate(a.path)
        if a.cmd == "serve":
            with server(a.path, a.port, a.host) as http:
                print(f"http://{a.host}:{http.server_port}/", flush=True)
                http.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError, OSError, ImportError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"cutscene: {e}", file=sys.stderr)
        return 1
    return 0
