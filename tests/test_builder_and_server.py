import json, threading, unittest, tempfile, subprocess
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import HTTPError
from cutscene.demo_gen import generate
from cutscene.parser import parse_story
from cutscene.checker import check
from cutscene.builder import build
from cutscene.server import server


class Pipeline(unittest.TestCase):
    def test_compile_and_serve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate(root)
            path = root / "story.md"
            self.assertEqual(len(list(root.glob("*.mp4"))), 7)
            self.assertEqual(check(parse_story(path)), [])
            dist = root / "dist"
            self.assertEqual(build(path, dist), 0)
            self.assertEqual(build(path, dist), 7)
            for name in ["player.js", "index.html", "style.css"]:
                self.assertTrue((dist / name).is_file())
            data = json.loads((dist / "story.json").read_text(encoding="utf-8"))
            self.assertEqual(sum(s["ending"] for s in data["scenes"].values()), 3)
            for scene in data["scenes"].values():
                self.assertTrue(
                    (dist / scene["thumbnail"]).read_bytes().startswith(b"\xff\xd8")
                )
                video = dist / scene["video"]
                info = json.loads(
                    subprocess.check_output(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_streams",
                            "-of",
                            "json",
                            str(video),
                        ]
                    )
                )
                v, a = info["streams"]
                self.assertEqual(
                    (v["width"], v["height"], v["codec_name"], a["codec_name"]),
                    (1280, 720, "h264", "aac"),
                )
                self.assertTrue(6 <= float(v["duration"]) <= 8)
            source = video.read_bytes()
            self.assertLess(source.index(b"moov"), source.index(b"mdat"))
            with server(dist, 0) as http:
                worker = threading.Thread(target=http.serve_forever, daemon=True)
                worker.start()
                try:
                    url = f"http://127.0.0.1:{http.server_port}/" + scene["video"]
                    opener = build_opener(ProxyHandler({}))
                    for spec, expected in [
                        ("0-19", source[:20]),
                        ("-7", source[-7:]),
                        ("99-", source[99:]),
                    ]:
                        req = Request(url, headers={"Range": "bytes=" + spec})
                        with opener.open(req, timeout=5) as response:
                            self.assertEqual(response.status, 206)
                            self.assertEqual(response.read(), expected)
                            self.assertTrue(
                                response.headers["Content-Range"].endswith(
                                    "/" + str(len(source))
                                )
                            )
                    with self.assertRaises(HTTPError) as err:
                        opener.open(
                            Request(url, headers={"Range": "bytes=9999999999-"}),
                            timeout=5,
                        )
                    self.assertEqual(err.exception.code, 416)
                    err.exception.close()
                finally:
                    http.shutdown()
                    worker.join()
