import hashlib, subprocess, shutil, tempfile, math
from pathlib import Path


def probe(path):
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=duration",
                "-of",
                "csv=p=0",
                str(path),
            ],
            stderr=subprocess.DEVNULL,
        )
        d = float(out)
        return d if math.isfinite(d) and d > 0 else 0
    except (ValueError, OSError, subprocess.CalledProcessError):
        return 0


def prepare(source, out, cache, resolution, fps):
    digest = hashlib.sha256(f"v2/{resolution}/{fps}".encode("utf-8"))
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    key = digest.hexdigest()
    files = [key + ext for ext in (".mp4", ".jpg")]
    cache.mkdir(exist_ok=True)
    hit = all((cache / name).is_file() for name in files)
    if not hit:
        w, h = resolution.split("x")
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p"
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            video, thumb = [Path(tmp) / name for name in files]
            base = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
            subprocess.run(
                base
                + [
                    "-i",
                    str(source),
                    "-map",
                    "0:v:0",
                    "-map",
                    "0:a:0?",
                    "-vf",
                    vf,
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "20",
                    "-g",
                    str(fps),
                    "-sc_threshold",
                    "0",
                    "-c:a",
                    "aac",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    "-movflags",
                    "+faststart",
                    str(video),
                ],
                check=True,
            )
            dur = probe(video)
            thumb_at = min(2.0, dur * 0.25) if dur > 0.5 else 0.0
            subprocess.run(
                base
                + [
                    "-ss",
                    f"{thumb_at:.2f}",
                    "-i",
                    str(video),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=384:-2",
                    "-q:v",
                    "3",
                    str(thumb),
                ],
                check=True,
            )
            for p in (video, thumb):
                p.replace(cache / p.name)
    for name in files:
        dest = out / name
        if not dest.exists() or dest.stat().st_size != (cache / name).stat().st_size:
            shutil.copyfile(cache / name, dest)
    return "media/" + files[0], "media/" + files[1], hit
