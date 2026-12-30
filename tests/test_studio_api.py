import io
import json
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from urllib.request import Request, ProxyHandler, build_opener
from urllib.parse import quote
from urllib.error import HTTPError
from cutscene.studio import server, create, initial


class Studio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = initial(self.root, None)
        http = server(self.project, 0)
        self.addCleanup(http.server_close)
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)
        self.url = f"http://127.0.0.1:{http.server_port}"
        self.client = build_opener(ProxyHandler({}))

    def call(self, path, data=None, status=200, **headers):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        req = Request(self.url + path, data=data, headers=headers)
        try:
            res = self.client.open(req, timeout=120)
        except HTTPError as e:
            res = e
        with res:
            body = res.read()
            self.assertEqual(res.status, status, body[:200])
            self.headers = res.headers
            return (
                json.loads(body)
                if res.headers.get_content_type() == "application/json"
                else body
            )

    def test_edit(self):
        for path in ("/", "/studio.css", "/studio.js"):
            self.assertTrue(self.call(path))
        data = self.call("/api/state")
        self.assertEqual(data["project_dir"], str(self.project))
        self.assertIn("E004", [d["code"] for d in data["diagnostics"]])
        self.call("/api/build", {}, 400)
        story = data["story"]
        story["scenes"][0]["ending"] = True
        checked = self.call("/api/check", dict(story=story))
        self.assertEqual([d["code"] for d in checked["diagnostics"]], ["E005"])
        self.assertEqual(self.call("/api/state")["raw_markdown"], data["raw_markdown"])
        self.call("/api/check", dict(markdown="oops"))
        saved = self.call("/api/save-structured", dict(story=story))
        text = saved["raw_markdown"] + "<!-- 原文 -->\n"
        self.call("/api/save-raw", dict(markdown=text))
        self.assertEqual(self.call("/api/state")["raw_markdown"], text)
        self.call("/api/project/open", dict(path=str(self.root)), 400)
        path = str(self.root / "中文")
        new = self.call("/api/project/create", dict(path=path, title="新片"))
        self.assertEqual(new["story"]["title"], "新片")
        self.call("/api/project/create", dict(path=path), 400)
        self.call("/api/project/open", dict(path=str(self.project)))
        self.call(
            "/api/save-raw", dict(markdown=text), 403, Origin="https://example.com"
        )
        # Reject on headers alone. Sending megabytes after an early 413 can
        # reset a Windows socket before the client reads the response.
        self.call("/api/check", b"", 413, **{"Content-Length": "8388609"})
        self.call(
            "/api/upload?filename=a.mp4",
            b"",
            413,
            **{"Content-Length": str(500 * 1024**2 + 1)},
        )

    def test_project_isolation(self):
        bad = self.root / "broken"
        create(bad, "Broken")
        (bad / "story.md").write_bytes(b"\xff")
        self.call("/api/project/open", dict(path=str(bad)), 400)
        state = self.call("/api/state")
        self.assertEqual(state["project_dir"], str(self.project))
        self.call("/api/save-raw", dict(project_dir=str(bad), markdown="oops"), 400)
        story = state["story"]
        story["scenes"][0].update(video="../outside.mp4", ending=True)
        result = self.call("/api/check", dict(story=story))
        self.assertEqual(result["diagnostics"][0]["code"], "E005")
        self.assertEqual(result["story"]["scenes"][0]["video"], "../outside.mp4")
        self.assertEqual(self.call("/api/state")["raw_markdown"], state["raw_markdown"])

    def test_upload_and_range(self):
        upload = "/api/upload?filename="
        for name in ["../a.mp4", "..\\a.mov", "a.exe", "D:clip.mp4"]:
            self.call(upload + quote(name), b"123", 400)
        url = upload + quote("雨 夜.mp4")
        data = self.call(url, b"0123456789")
        self.assertEqual(data["video"], "clips/雨_夜.mp4")
        self.assertNotEqual(self.call(url, b"abc")["video"], data["video"])
        media = "/media/" + quote(data["video"])
        self.assertEqual(self.call(media, None, 206, Range="bytes=2-4"), b"234")
        self.assertEqual(self.headers["Content-Range"], "bytes 2-4/10")
        self.call(media, None, 416, Range="bytes=99-")
        for prefix in ("/media/", "/preview/"):
            self.call(prefix + "%2e%2e%2fsecret.mp4", None, 403)

    def test_build_preview_export(self):
        video = self.root / "sample.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc=size=320x180:rate=24:duration=1",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=1",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(video),
            ],
            check=True,
        )
        data = self.call("/api/upload?filename=test.mp4", video.read_bytes())
        self.assertGreater(data["duration"], 0)
        self.call(
            "/api/save-raw",
            dict(
                markdown="---\ntitle: Test\nstart: a\nresolution: 320x180\n---\n## a\nvideo: clips/test.mp4\nending: true\n"
            ),
        )
        package = self.call("/api/export-zip")
        self.assertIn("my_film-dist.zip", self.headers["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(package)) as z:
            self.assertIsNone(z.testzip())
            self.assertTrue(
                {"index.html", "story.json", ".nojekyll"} <= set(z.namelist())
            )
            media = json.loads(z.read("story.json"))["scenes"]["a"]["video"]
            clip = z.read(media)
        self.assertTrue(self.call("/api/state")["has_preview"])
        self.assertEqual(self.call("/api/build", {})["cache_hits"], 1)
        self.assertTrue(self.call("/preview/"))
        self.assertEqual(
            self.call("/preview/" + media, None, 206, Range="bytes=-8"), clip[-8:]
        )
        self.call("/preview/" + media, None, 416, Range="bytes=999999999-")

    def test_demo(self):
        state = self.call(
            "/api/project/create", dict(path=str(self.root / "demo"), with_demo=True)
        )
        self.assertEqual(len(state["story"]["scenes"]), 7)
        self.assertEqual(state["diagnostics"], [])
