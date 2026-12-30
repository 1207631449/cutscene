"""Offline synthesis of seven animated city transmissions."""

import math, random, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

CLIPS = [
    (
        "intro",
        "雨夜来电",
        "NIGHT CALL",
        "警报响了。你会带信使一起走吗？",
        "Sirens. Will you take the courier with you?",
        "#5cfff1",
        "#a63486",
    ),
    (
        "rooftop_hide",
        "静默天台",
        "RADIO SILENCE",
        "信使摊开手心。最后一枚芯片，交给你了。",
        "The courier hands you the last chip.",
        "#70fadd",
        "#345eb3",
    ),
    (
        "rooftop_fight",
        "破门而入",
        "BREACH",
        "你击落了无人机。探照灯锁定了你。",
        "One drone down. The searchlights find you.",
        "#ff8464",
        "#af2453",
    ),
    (
        "server_room",
        "核心机房",
        "THE VAULT",
        "全城的记忆，只剩这一次写入机会。",
        "One last write to the city's memory.",
        "#95baff",
        "#6836b5",
    ),
    (
        "ending_ghost",
        "无名幽灵",
        "GHOST SIGNAL",
        "记忆重返街头。系统里再也没有你的名字。",
        "Memory returns. Your name disappears.",
        "#9affd3",
        "#147e86",
    ),
    (
        "ending_betrayal",
        "背叛者",
        "THE DEAL",
        "你换来了自由。信使的频道从此沉默。",
        "You walk free. The courier goes silent.",
        "#ffcf73",
        "#bd433b",
    ),
    (
        "ending_captured",
        "信号终止",
        "OFFLINE",
        "黑色车门合上。天亮之前，一切归零。",
        "The doors close. A reset before dawn.",
        "#fc739a",
        "#841b62",
    ),
]
SCRIPT = """---
title: 霓虹雨夜：第七号密令
subtitle: "Neon Rain: Protocol 7"
start: intro
resolution: 1280x720
fps: 30
vars:
  trust: 0
  has_chip: false
  alert_level: 0
---
"""
EXITS = [
    """prompt: 追兵逼近，你的决定？
prompt_at: 1.5
countdown: 4.5
default: rooftop_hide
- 带信使躲进暗巷 -> rooftop_hide [when: alert_level == 0, set: trust += 1, default]
- 独自迎击无人机 -> rooftop_fight [set: trust -= 1]""",
    """on_enter: has_chip = true, trust += 1
next: server_room""",
    """on_enter: alert_level += 2
prompt_at: 2
prompt: 封锁线已启动
- 强闯机房 -> server_room
- 放下武器 -> ending_captured""",
    """prompt: 最后的写入权限
prompt_at: 2
- 上传芯片，释放记忆 -> ending_ghost [when: has_chip == true, set: has_chip = false]
- 出卖信使，换取自由 -> ending_betrayal [set: trust -= 3]
- 删除密钥，等待搜捕 -> ending_captured [set: alert_level += 1]""",
]


def font_path(candidates):
    return next((p for p in candidates if Path(p).is_file()), None)


CN = font_path(
    [
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
    ]
)
EN = (
    font_path(
        [
            "C:/Windows/Fonts/consolab.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ]
    )
    or CN
)


def font(size, cn=False):
    try:
        return ImageFont.truetype(CN if cn else EN, size)
    except (OSError, TypeError, AttributeError):
        return ImageFont.load_default()


def render(args):
    out, i = args
    key, title, en, cn, line, accent, glow = CLIPS[i]
    rng = random.Random(710 + i)
    base = Image.new("RGB", (1280, 720), "#080a20")
    d = ImageDraw.Draw(base)
    cx = 880 + (i % 3) * 55
    cy = 255
    for r in range(800, 0, -3):
        color = tuple(
            round(a + (b - a) * (1 - r / 800) ** 2)
            for a, b in zip(
                (8, 10, 32), Image.new("RGB", (1, 1), glow).getpixel((0, 0))
            )
        )
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)
    for j in range(300):
        d.point((rng.randrange(1280), rng.randrange(440)), "#9a95cc")
    for y in range(-136, 137):
        span = int(math.sqrt(136**2 - y * y))
        if y < 0 or y % 10 > y // 22:
            d.line((cx - span, cy + y, cx + span, cy + y), accent)
    for layer in range(3):
        x = -10
        while x < 1280:
            w = rng.randint(25, 89)
            y = 440 - rng.randint(20, 250 - layer * 44)
            if abs(cx - x) < 160:
                y = max(y, 324)
            color = ["#302554", "#181934", "#080d21"][layer]
            d.rectangle((x, y, x + w, 460), color)
            d.line((x, y, x + w, y), glow)
            if rng.random() < 0.4:
                d.line((x + 9, y - 43, x + 9, y), color, 2)
                d.ellipse((x + 7, y - 46, x + 11, y - 42), accent)
            for xx in range(x + 4, x + w - 4, 9):
                for yy in range(y + 6, 450, 10):
                    if rng.random() < 0.32:
                        d.rectangle(
                            (xx, yy, xx + 3, yy + 1),
                            rng.choice([glow, accent, "#534685"]),
                        )
            x += w + 2
    d.rectangle((0, 454, 1280, 720), "#06091a")
    for x in range(-2800, 4200, 180):
        d.line((640, 420, x, 720), "#25365a")
    d.rectangle((0, 420, 1280, 453), "#090e21")
    d.line((0, 454, 1280, 454), accent, 2)
    d.rectangle((54, 86, 690, 277), fill="#080c20")
    d.rectangle((54, 86, 59, 277), accent)
    d.text((84, 105), f"NR  /  0{i+1}    +    {en}", font=font(23), fill=accent)
    if CN:
        d.text((82, 139), title, font=font(43, True))
        d.text((84, 206), cn, font=font(23, True))
    d.text((84, 245 if CN else 170), line, font=font(18 if CN else 21), fill="#c2d5f4")
    rain = [
        (rng.randrange(1400), rng.randrange(720), rng.randrange(160, 480))
        for _ in range(140)
    ]
    clock = font(19)
    freq = [110, 131, 98, 147, 165, 123, 82][i]
    audio = f"aevalsrc=(0.055*sin(2*PI*{freq}*t)+0.034*sin(2*PI*{freq*1.502}*t)+0.02*sin(2*PI*{freq*2.004}*t))*(0.8-0.2*cos(PI*t)):s=48000:d=6,afade=t=in:d=0.4,afade=t=out:st=5:d=1"
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1280x720",
        "-r",
        "12",
        "-i",
        "pipe:0",
        "-f",
        "lavfi",
        "-i",
        audio,
        "-pix_fmt",
        "yuv420p",
        "-r",
        "30",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-preset",
        "ultrafast",
        "-crf",
        "19",
        "-g",
        "30",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(out / (key + ".mp4")),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for n in range(72):
            t = n / 12
            frame = base.copy()
            pen = ImageDraw.Draw(frame, "RGBA")
            r = int(158 + 10 * math.sin(4 * t))
            pen.arc(
                (cx - r, cy - r, cx + r, cy + r), 80 * t, 80 * t + 248, accent + "bb", 2
            )
            for j in range(15):
                y = 455 + int(265 * ((j + t * 3) % 15 / 15) ** 2)
                pen.line((0, y, 1280, y), accent + "54")
            for x, y, v in rain:
                a = (x - t * v / 4) % 1400
                b = (y + t * v) % 720
                pen.line((a, b, a - 4, b + 16), accent + "43")
            pen.line((0, n * 14 % 720, 1280, n * 14 % 720), accent + "38", 2)
            pen.text(
                (1070, 395), f"REC   00:0{n//12}:{n%12:02}", fill=accent, font=clock
            )
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("ffmpeg failed")


def generate(out):
    start = time.perf_counter()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    story = SCRIPT
    for i, (key, title, en, cn, *_) in enumerate(CLIPS):
        exits = EXITS[i] if i < 4 else "ending: true\nending_title: " + title
        story += f"\n## {key} {title}\nvideo: {key}.mp4\n{cn}\n{exits}\n"
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(render, [(out, i) for i in range(7)]))
    (out / "story.md").write_text(story, encoding="utf-8")
    print(f"7 clips in {time.perf_counter()-start:.2f}s | {out}")
