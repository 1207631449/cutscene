from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Diagnostic:
    code: str
    line: int
    message: str


@dataclass
class VarMutation:
    name: str
    op: str
    expr: list


@dataclass
class Choice:
    text: str
    target: str
    line: int
    when: list | None = None
    mutations: list[VarMutation] = field(default_factory=list)
    default: bool = False


@dataclass
class Scene:
    id: str
    title: str
    line: int
    video: str = ""
    caption: str = ""
    prompt: str = ""
    prompt_at: float = -3.5
    countdown: float | None = None
    default: str = ""
    next: str = ""
    ending: bool = False
    ending_title: str = ""
    on_enter: list[VarMutation] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    lines: dict = field(default_factory=dict)
    thumbnail: str = ""
    duration: float = 0


@dataclass
class Story:
    path: Path
    title: str = ""
    start: str = ""
    subtitle: str = ""
    resolution: str = "1280x720"
    fps: int = 30
    vars: dict = field(default_factory=dict)
    scenes: dict[str, Scene] = field(default_factory=dict)
    lines: dict = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
