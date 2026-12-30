"""Local single-workspace editor, sharing the CLI parser, checker and player."""

import errno
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import webbrowser
import zipfile
from dataclasses import asdict
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .builder import build
from .checker import check
from .media import probe
from .models import Diagnostic
from .parser import parse_story
from .serializer import serialize_story, story_to_dict
from .server import RangeHandler

ASSETS = Path(__file__).with_name("studio")
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
MAX_VIDEO = 500 * 1024**2
MAX_JSON = 8 * 1024**2


def local(root, relative):
    path = root / relative
    if not path.resolve().is_relative_to(root):
        raise ValueError("路径超出项目目录")
    return path


def files(root):
    for folder, dirs, names in os.walk(root):
        base = Path(folder)
        dirs[:] = [
            d
            for d in dirs
            if not d.startswith(".")
            and d not in ("node_modules", "__pycache__", "venv")
            and (base / d).resolve() == base / d
        ]
        for name in names:
            if not (base / name).is_symlink():
                yield base / name


def videos(root):
    return sorted(
        p.relative_to(root).as_posix() for p in files(root) if p.suffix.lower() in VIDEO
    )


def duration(path):
    seconds = probe(path)
    if seconds:
        return seconds
    # WebM and Matroska commonly carry duration only in the container.
    try:
        output = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        value = float(output)
        return value if 0 < value < float("inf") else 0
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0


def create(root, title, demo=False):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("请指定新目录或空目录")
    if demo:
        try:
            from .demo_gen import generate
        except ImportError:
            # Source checkouts include a pre-rendered demo for installations without Pillow.
            sample = Path(__file__).resolve().parents[2] / "demo_game"
            if not (sample / "story.md").is_file():
                raise ValueError("生成演示需要可选依赖 Pillow，或仓库中的 demo_game")
            for item in [sample / "story.md", *sample.glob("*.mp4")]:
                shutil.copyfile(item, root / item.name)
        else:
            generate(root)
    else:
        (root / "clips").mkdir()
        story = dict(
            title=title or "我的影片",
            start="intro",
            scenes=[dict(id="intro", title="开场")],
        )
        (root / "story.md").write_text(serialize_story(story), encoding="utf-8")


def initial(root, path):
    if path is not None:
        return (root / path).resolve()
    for candidate in (
        root,
        root / "examples/nocturne07",
        root / "demo_game",
        root / "my_film",
    ):
        if (candidate / "story.md").is_file():
            return candidate.resolve()
    create(root / "my_film", "我的影片")
    return root / "my_film"


class Workspace:
    def __init__(self, path):
        self.root = Path.cwd().resolve()
        self.projects = {p.parent for p in files(self.root) if p.name == "story.md"}
        self.lock = threading.Lock()
        self.activate(initial(self.root, path))

    def activate(self, path):
        if not local(path, "story.md").is_file():
            raise ValueError("项目目录中找不到 story.md")
        self.project = path
        self.projects.add(path)

    @property
    def source(self):
        return local(self.project, "story.md")

    @property
    def dist(self):
        return local(self.project, ".studio-dist")

    def inspect(self, raw=None, save=False):
        if raw is None:
            raw = self.source.read_text(encoding="utf-8")
            st = parse_story(self.source)
        else:
            if not isinstance(raw, str) or len(raw.encode()) > MAX_JSON:
                raise ValueError("无效或过大的剧本")
            # Keep live checks off the project filesystem.
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "story.md"
                path.write_text(raw, encoding="utf-8", newline="")
                st = parse_story(path)
                st.path = self.source
        # Let authors repair external paths without probing files outside the project.
        external = {}
        for scene in st.scenes.values():
            if scene.video:
                try:
                    local(self.project, scene.video)
                except ValueError:
                    external[scene.line] = scene.video
                    scene.video = ""
        diagnostics = check(st)
        for scene in st.scenes.values():
            if scene.line in external:
                scene.video = external[scene.line]
        issues = [
            (
                asdict(Diagnostic("E005", d.line, "视频路径超出项目目录"))
                if d.code == "E005" and d.line in external
                else asdict(d)
            )
            for d in diagnostics
        ]
        if save:
            with tempfile.TemporaryDirectory(dir=self.project) as tmp:
                path = Path(tmp) / "story.md"
                path.write_text(raw, encoding="utf-8", newline="")
                path.replace(self.source)
        return dict(story=story_to_dict(st), raw_markdown=raw, diagnostics=issues)

    def state(self):
        return dict(
            **self.inspect(),
            project_dir=str(self.project),
            projects=sorted(map(str, self.projects)),
            videos=videos(self.project),
            has_preview=(self.dist / "index.html").is_file(),
            ffmpeg=bool(shutil.which("ffmpeg")),
        )

    def upload(self, name, stream, size):
        if not name or any(c in name for c in "/\\:") or ".." in name:
            raise ValueError("非法文件名")
        name = re.sub(r"[^\w.-]", "_", name).lstrip(".")
        stem, ext = os.path.splitext(name)
        if ext.lower() not in VIDEO or not stem or not size:
            raise ValueError("请选择非空的 MP4 / MOV / WebM / MKV")
        clips = local(self.project, "clips")
        clips.mkdir(exist_ok=True)
        dest = clips / name
        i = 1
        while dest.exists():
            dest = clips / f"{stem}-{i}{ext}"
            i += 1
        with dest.open("xb") as out:
            try:
                while size:
                    block = stream.read(min(size, 1024**2))
                    if not block:
                        raise ValueError("上传中断")
                    out.write(block)
                    size -= len(block)
            except Exception:
                out.close()
                dest.unlink(missing_ok=True)
                raise
        return dict(
            video="clips/" + dest.name,
            duration=duration(dest),
            videos=videos(self.project),
        )

    def compile(self):
        data = self.inspect()
        issues = data["diagnostics"]
        if any(d["code"].startswith("E") for d in issues):
            return dict(ok=False, diagnostics=issues, error="请先修复剧本错误")
        for folder in (".cutscene-cache", ".studio-dist", ".studio-dist/media"):
            directory = local(self.project, folder)
            if directory.resolve() != directory or (
                directory.is_dir() and any(p.is_symlink() for p in directory.iterdir())
            ):
                raise ValueError("编译输出和缓存目录不支持符号链接")
        hits = build(self.source, self.dist)
        return dict(
            ok=True,
            diagnostics=issues,
            cache_hits=hits,
            total_scenes=len(data["story"]["scenes"]),
            preview_url="/preview/",
        )

    def export(self, out):
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr(".nojekyll", "")
            for path in sorted(self.dist.rglob("*")):
                name = path.relative_to(self.dist).as_posix()
                if name != ".nojekyll" and local(self.dist, name).is_file():
                    archive.write(path, name)

    def post(self, url, data):
        if url in ("/api/project/open", "/api/project/create"):
            if not data["path"].strip():
                raise ValueError("请填写目录")
            path = (self.root / data["path"]).resolve()
            if url.endswith("create"):
                create(path, data.get("title"), data.get("with_demo", False))
            previous = self.project
            try:
                self.activate(path)
                return self.state()
            except Exception:
                self.project = previous
                raise
        if data.get("project_dir", str(self.project)) != str(self.project):
            raise ValueError("活动项目已切换，请刷新页面")
        if url == "/api/build":
            return self.compile()
        if url in ("/api/save-structured", "/api/save-raw", "/api/check"):
            if url == "/api/save-structured" or (
                url == "/api/check" and "story" in data
            ):
                raw = serialize_story(data["story"])
            elif url == "/api/check" and "markdown" not in data:
                return self.inspect()
            else:
                raw = data["markdown"]
                if not isinstance(raw, str):
                    raise ValueError("markdown 应为文本")
            return self.inspect(raw, url != "/api/check")
        raise ValueError("未知操作")


class StudioHandler(RangeHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        super().end_headers()

    def translate_path(self, path):
        return str(self.asset)

    def reply(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def dispatch(self):
        try:
            size = 0
            body = self.rfile
            if self.command == "POST":
                size = int(self.headers.get("Content-Length", "0"))
                # Unread small POST bodies can cause a TCP reset on Windows
                # when rejecting a filename or origin before sending the error.
                if 0 < size <= 65536:
                    body = io.BytesIO(self.rfile.read(size))
            host = self.headers.get("Host", "")
            if (
                host.split(":")[0].lower() not in self.server.hosts
                or self.headers.get("Origin", "http://" + host) != "http://" + host
                or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")
            ):
                return self.reply(dict(error="仅允许本地同源访问"), 403)
            target = urlsplit(self.path)
            path = unquote(target.path)
            ws = self.server.workspace
            if self.command == "POST":
                upload = path == "/api/upload"
                if size < 0 or size > (MAX_VIDEO if upload else MAX_JSON):
                    return self.reply(dict(error="请求过大"), 413)
                with ws.lock:
                    if upload:
                        params = parse_qs(target.query)
                        if params.get("project_dir", [str(ws.project)])[0] != str(
                            ws.project
                        ):
                            raise ValueError("活动项目已切换")
                        result = ws.upload(params["filename"][0], body, size)
                    else:
                        data = json.loads(body.read(size) or b"{}")
                        if not isinstance(data, dict):
                            raise ValueError("需要 JSON 对象")
                        result = ws.post(path, data)
                return self.reply(result, 400 if result.get("ok") is False else 200)
            if path == "/api/state":
                with ws.lock:
                    data = ws.state()
                return self.reply(data)
            if path == "/api/export-zip":
                with tempfile.TemporaryFile() as out:
                    with ws.lock:
                        requested = parse_qs(target.query).get("project_dir")
                        if requested and requested[0] != str(ws.project):
                            raise ValueError("活动项目已切换，请刷新页面")
                        result = ws.compile()
                        if not result["ok"]:
                            return self.reply(result, 400)
                        ws.export(out)
                        slug = (
                            re.sub("[^A-Za-z0-9_-]+", "-", ws.project.name).strip("-")
                            or "film"
                        )
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header(
                        "Content-Disposition", f'attachment; filename="{slug}-dist.zip"'
                    )
                    self.send_header("Content-Length", str(out.tell()))
                    self.end_headers()
                    out.seek(0)
                    if self.command != "HEAD":
                        self.remaining = None
                        self.copyfile(out, self.wfile)
                return
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path in ("/", "/studio.css", "/studio.js"):
                root, rel = ASSETS, path[1:] or "index.html"
            elif path.startswith("/media/"):
                root, rel = ws.project, path[7:]
                if Path(rel).suffix.lower() not in VIDEO:
                    return self.send_error(403)
            elif path.startswith("/preview/"):
                root, rel = ws.dist, path[9:] or "index.html"
            else:
                return self.send_error(404)
            if (
                "\\" in rel
                or ":" in rel
                or ".." in rel.split("/")
                or rel.startswith("/")
            ):
                return self.send_error(403)
            self.directory = str(root)
            self.asset = root / rel
            if not self.asset.resolve().is_relative_to(root):
                return self.send_error(403)
            if not self.asset.is_file():
                return self.send_error(404)
            if self.command == "HEAD":
                return super().do_HEAD()
            return super().do_GET()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RuntimeError,
            OSError,
            subprocess.SubprocessError,
        ) as e:
            self.reply(dict(ok=False, error=str(e)), 400)

    do_GET = do_HEAD = do_POST = dispatch


def server(path=None, port=18088, host="127.0.0.1"):
    workspace = Workspace(path)
    http = ThreadingHTTPServer((host, port), StudioHandler)
    http.workspace = workspace
    http.hosts = {host.lower(), "localhost", "127.0.0.1", http.server_address[0]}
    return http


def run(path, port, host, no_browser):
    if not 0 <= port <= 65535:
        raise ValueError("端口范围为 0–65535")
    for candidate in range(port, min(port + 10, 65536)):
        try:
            http = server(path, candidate, host)
            break
        except OSError as e:
            if e.errno not in (errno.EADDRINUSE, 10048):
                raise
    else:
        raise ValueError("端口已占用，请用 --port 指定其他端口")
    with http:
        address = "127.0.0.1" if host == "0.0.0.0" else host
        url = f"http://{address}:{http.server_port}/"
        print("Cutscene Studio", url, flush=True)
        if not no_browser:
            webbrowser.open(url)
        http.serve_forever()
