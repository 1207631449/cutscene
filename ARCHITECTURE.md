# `cutscene` 架构与实现详解

> 本文档说明 **`cutscene` v0.2.0（开源互动影游一键编译器、双缓冲播放器与本地可视化 Studio）** 的整体架构、输入输出数据流动、核心算法设计与模块边界。

---

## 1. 设计哲学与核心取舍

传统互动影游要么绑定 B 站站内后台（无法导出独立网页），要么动用重型 Unity 工程。`cutscene` 的核心设计思想是 **“把互动电影当成代码来编译”**：

1. **纯文本单一真相源（Markdown + YAML Frontmatter）**：人类和 AI 编程代理都可以直接读写 `story.md`；Studio 可视化编辑和源码编辑共享同一套解析器（`parser.py`）与序列化器（`serializer.py`），绝不维护两套冲突格式。
2. **编译期拦截逻辑 Bug**：在转码视频之前先通过 14 项静态规则检查（死胡同、悬空跳转、未声明变量、永假条件、倒计时越界等），做到“编译通过即能通关”。
3. **增量转码 + 双 `<video>` 零黑屏切镜**：用内容哈希缓存避免重复转码；播放器用双视频槽位提前静默预加载，等下一帧真正合成上屏后再切换 `opacity`，把分支切换黑屏降到肉眼无感。
4. **纯静态产物**：编译产物可直接扔进 GitHub Pages、任意静态空间或通过内置 HTTP Range 服务器本地试玩，零后端依赖。

---

## 2. 整体系统架构图

```mermaid
flowchart LR
    subgraph Input["输入层"]
        MD["story.md (YAML Frontmatter + 场景与分支)"]
        VID["clips/*.mp4 / mov / webm"]
    end

    subgraph Compiler["Python 编译管线 (src/cutscene/)"]
        P["parser.py + expr.py (词法/AST 表达式解析)"]
        C["checker.py (14 项静态图与变量校验)"]
        M["media.py (SHA-256 增量缓存 + FFmpeg 标准化)"]
        B["builder.py (装配 story.json + 复制 Runtime)"]
    end

    subgraph Output["纯静态可玩产物 (dist/ 或 docs/)"]
        JSON["story.json (含 AST 与 revision 哈希)"]
        MEDIA["media/*.mp4 + *.jpg (关键帧对齐视频与缩略图)"]
        RT["index.html + player.js + style.css"]
    end

    subgraph Authoring["双端创作与运行入口"]
        CLI["cli.py + server.py (Range 206 本地预览服)"]
        STUDIO["studio.py + serializer.py + studio/* (可视化工作台)"]
    end

    MD --> P
    P --> C
    VID --> C
    C -- "0 Error 放行" --> M
    VID --> M
    M --> MEDIA
    C --> B
    M --> B
    B --> JSON
    B --> RT
    STUDIO <--> P
    STUDIO --> B
    CLI --> B
    CLI --> Output
```

---

## 3. 输入 → 中间表示（IR）→ 输出 数据流动

### 3.1 输入形态
- **`story.md`**：顶部 YAML Frontmatter 声明 `title`、`start`、`subtitle`、`resolution`（如 `1280x720`）、`fps`（如 `24`/`30`）和初始标量变量 `vars`；正文以 `## <scene_id> <标题>` 划分场景，字段包含 `video:`、`prompt:`、`prompt_at:`（支持负数表示距结尾秒数）、`countdown:`、`default:`、`next:`、`on_enter:`、`ending:`、`ending_title:` 以及 `- 选项文本 -> 目标场景 [when: ...] [set: ...] [default]`。
- **视频片段**：位于剧本相对路径下的 `.mp4`/`.mov`/`.webm`/`.mkv` 文件（禁止绝对路径和目录穿越）。

### 3.2 核心中间表示（`models.py`）
1. **`Story`**：持有全局元数据、`vars` 初始值表、`scenes: dict[str, Scene]`、用于精准报错行号的 `lines` 映射表以及解析阶段收集的 `diagnostics: list[Diagnostic]`。
2. **`Scene`**：记录场景元数据、相对视频路径、实测时长 `duration`、`on_enter: list[VarMutation]` 和 `choices: list[Choice]`。
3. **`Choice` & `VarMutation`**：条件 `when` 和赋值表达式 `expr` 均被 `expr.py` 编译为**安全的嵌套列表 AST**（如 `["and", [">=", ["var", "trust"], ["lit", 2]], ["var", "has_key"]]`），绝不在前端使用 `eval()`。

### 3.3 媒体流水线数据变换（`media.py`）
1. 计算 `SHA-256("v2/{resolution}/{fps}" + 视频文件流)` 作为内容寻址 Key。
2. 命中 `.cutscene-cache/<hash>.mp4` 与 `.jpg` 时直接零耗时复用。
3. 未命中时调用 FFmpeg 统一执行：
   - 画面等比缩放 + 黑边补齐到统一分辨率 + `yuv420p` + 固定帧率 + 强制每秒关键帧（`-g fps -sc_threshold 0`）+ `+faststart`（moov 前置，利于浏览器秒开与 Range 请求）。
   - 音频统一重采样至 `AAC 48kHz 双声道`。
   - 自动在 `min(2.0, duration * 0.25)` 秒处截取非黑屏缩略图（384px 宽 JPG）供故事线地图展示。

### 3.4 最终输出产物
- **`story.json`**：剥离本机路径与行号诊断后的纯数据模型，并附加全内容哈希 `revision`（用于前端 `localStorage` 存档隔离，改剧本自动避免旧存档串档）。
- **`media/*.mp4` + `media/*.jpg`**：标准化视频与节点缩略图。
- **`index.html` / `player.js` / `style.css`**：自包含 HTML5 双缓冲播放器。

---

## 4. 核心模块逐一拆解

| 模块路径 | 核心职责与实现细节 |
| :--- | :--- |
| [src/cutscene/models.py](src/cutscene/models.py) | 定义 `Story`、`Scene`、`Choice`、`VarMutation`、`Diagnostic` 不可变/结构化数据模型。 |
| [src/cutscene/expr.py](src/cutscene/expr.py) | 递归下降表达式解析器与求值器，支持逻辑/比较/加减运算与变量读写；同时提供 `references(ast)` 供静态分析提取变量依赖。 |
| [src/cutscene/parser.py](src/cutscene/parser.py) | 解析 YAML Frontmatter（通过 `yaml.compose` 保留精确行号）、剥离 HTML 注释并保持行号偏移不变，解析场景指令与分支选项元数据。 |
| [src/cutscene/checker.py](src/cutscene/checker.py) | 14 项静态检查引擎：包含 `E001–E009`（Frontmatter 无效、重复 ID、未知跳转目标、无出口死胡同、缺视频、表达式语法错、未声明变量、默认项冲突、出口互斥）与 `W001–W005`（从 `start` 正向 BFS 不可达、只读变量导致条件永假、未使用变量、选项/倒计时超出视频时长、从 `ending` 反向 BFS 无法到达任何结局的死循环岛屿）。 |
| [src/cutscene/media.py](src/cutscene/media.py) | `ffprobe` 时长探测 + 内容哈希增量缓存 + FFmpeg 原子临时目录转码与防黑帧缩略图提取。 |
| [src/cutscene/builder.py](src/cutscene/builder.py) | 串联 `parse_story → check → prepare → 写 story.json → 复制 runtime`，存在任一 `E*` 错误即中止构建。 |
| [src/cutscene/serializer.py](src/cutscene/serializer.py) | 反向将结构化 `story` JSON 稳定序列化回规范的 `story.md`，支撑 Studio 可视化编辑与源码模式双向无损同步。 |
| [src/cutscene/server.py](src/cutscene/server.py) | 支持 HTTP `Range: bytes=start-end`（`206 Partial Content`）的轻量本地预览服，确保浏览器流畅拖动与预加载 MP4。 |
| [src/cutscene/studio.py](src/cutscene/studio.py) | 本地单工作区 Studio 服务端：提供项目切换/新建、视频流式上传、临时目录内存级实时体检（不污染磁盘）、原子替换保存、增量编译、导出含 `.nojekyll` 的发布 ZIP。 |
| [src/cutscene/runtime/player.js](src/cutscene/runtime/player.js) | 核心前端运行时（详见第 5 节）。 |

---

## 5. 双缓冲播放器与本地 Studio 运行机制

### 5.1 前端播放器（[src/cutscene/runtime/player.js](src/cutscene/runtime/player.js)）
1. **安全状态机**：内置与 Python `expr.py` 语义完全一致的 `evaluate()` 与 `mutate()`，直接解释 `story.json` 中的 AST，彻底零 `eval`。
2. **双 `<video>` 槽位无缝切镜（`#slotA` / `#slotB`）**：
   - 进入场景后立即调用 `preload()`：将首条候选分支加载到闲置槽位，其余分支通过 `fetch().then(r => r.blob())` 预热浏览器缓存；鼠标悬停/聚焦某个选项按钮时立刻把闲置槽位切换为该目标视频。
   - 触发 `jump()` 时，让新槽位 `play()` 并等待 `requestVideoFrameCallback`（最多兜底 180ms）确认首帧合成上屏后，再交换 `zIndex` 和 `opacity`，旧画面保持到最后一毫秒，消除黑屏闪烁。
3. **按住 `Ctrl` 3 倍速快进**：监听全局 `keydown`/`keyup`（以及 `blur`/`visibilitychange` 防粘键），仅在剧情播放期间且未弹出选项或地图时把当前视频 `playbackRate` 设为 `3`，选项弹出自动复位为 `1`。
4. **可回溯 DAG 故事线地图**：`layout(story)` 用 BFS + 拓扑层级（Kahn 入度松弛）自动计算各幕横向坐标；每个已解锁节点保存进入前的 `varsSnapshot`，点击任意已解锁节点时调用 `jump(id, rewind=true)` 精确恢复当时的变量快照，避免二周目状态污染。

### 5.2 本地 Studio 架构（[studio.py](src/cutscene/studio.py) + [studio/studio.js](src/cutscene/studio/studio.js)）
- 左侧场景/树图、中间视频预听与可视化表单（选项/变量/倒计时实时编辑）、右侧实时静态体检与内置 `/preview/` iframe 试玩。
- 所有写操作均受 `Workspace.lock` 互斥保护，带 `project_dir` 防多标签错写，实时保存采用同目录临时文件 `path.replace()` 原子落盘。

---

## 6. 安全边界与测试覆盖

- **路径与上传安全**：所有视频/媒体/预览路径必须通过 `local(root, rel)` 的 `resolve().is_relative_to(root)` 校验，拒绝符号链接、盘符与 `..` 穿越；上传限制单视频 500 MiB、JSON 8 MiB。
- **同源防护**：Studio 仅绑定 `127.0.0.1`，校验 `Host`、`Origin` 与 `Sec-Fetch-Site`，返回 `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN`。
- **自动化验证**：覆盖表达式 AST、Markdown 解析/序列化双向往返、14 项检查规则、FFmpeg 缓存命中、Studio API 与安全拦截、以及真实 Chromium 播放与 `Ctrl` 3× 快进实测。
