# cutscene

> **Write a branching Markdown screenplay, drop in your video clips, and compile a zero-black-screen HTML5 interactive film (FMV game) in one command.**
>
> **用极简 Markdown 剧本 + 本地/AI 视频切片，一键编译出《隐形守护者》《完蛋》风格的纯静态互动影游——零前端构建、双缓冲无缝切换、倒计时分支、变量条件、树状故事线回溯地图开箱即用。**

### ▶ Live Playable Demo / 立即在线试玩

**[体验《雨夜第七号 / NOCTURNE 07》（10 场景 · 4 结局 · 双人中文配音 · 原声氛围配乐）→](https://1207631449.github.io/cutscene/)**

*Shortcuts / 快捷键：按住 `Ctrl` 3× 快进剧情 · `1–9` 选择分支 · `M` 打开故事线回溯地图 · `Esc` 关闭地图*

| 开场海报 / Title Screen | 限时抉择 / Timed Decision |
| :---: | :---: |
| ![Title Screen](assets/preview_home.png) | ![Timed Decision](assets/preview_decision.png) |

| 树状故事线回溯地图 / Rewindable Story Map | 隐藏真结局 / Hidden True Ending |
| :---: | :---: |
| ![Storyline Map](assets/preview_story_map.png) | ![True Ending](assets/preview_ending_dawn.png) |

---

## 🎨 Cutscene Studio（v0.2 可视化创作工坊 / Visual GUI）

不想手写 Markdown 语法？运行 **`cutscene studio`**（或在 Windows 上直接双击仓库根目录的 [`启动 Cutscene Studio.bat`](启动%20Cutscene%20Studio.bat)），即可在浏览器中打开零额外依赖的本地可视化创作工坊：

- **三栏所见即所得编辑器**：左侧管理项目初始变量与场景列表，中间通过表单配置剧情选项、条件表达式、变量赋值、倒计时与默认分支，右侧内置 HTML5 视频监视器。
- **拖拽上传视频 & 一键打点 `prompt_at`**：把 MP4 / MOV / WebM 拖进窗口即可自动归档到项目 `clips/` 目录；播放视频到合适画面，点击 **「使用当前播放时间」** 自动写入正/负 `prompt_at` 弹出点。
- **双向同步 + 实时分支流程图**：可视化表单、**自动分层 SVG 分支流程图** 与 **`story.md` 源码编辑器** 实时双向同步，每次保存都会自动跑完 14 条静态逻辑检查并在底部栏标红/标绿。
- **一键编译试玩 & 静态站点 ZIP 导出**：点击 **「▶ 编译并试玩」** 在弹窗里直接玩；满意后点击 **「导出静态包 (.zip)」**，自动打包含 `.nojekyll` 的纯静态网站，拖到 GitHub Pages / Cloudflare Pages / Netlify 即可发布。

| 三栏可视化编辑器 & 视频打点 / Visual Editor & Video Monitor | 自动分层分支流程图 / Live SVG Branching Flowchart |
| :---: | :---: |
| ![Cutscene Studio Editor](assets/studio_editor.png) | ![Cutscene Studio Flowchart](assets/studio_graph.png) |

```sh
# 打开现有剧本目录，或在空白目录内直接新建项目
cutscene studio examples/nocturne07

# 不传路径时启动项目引导页（支持新建或切换本地项目）
cutscene studio
```

---

## 核心特性 / Features

- **Cutscene Studio 本地可视化创作工坊（v0.2）**：零新增依赖，内置三栏可视化表单、拖拽上传视频与时间轴一键打点 `prompt_at`、实时 SVG 分支流程图、与 `story.md` 源码双向同步、一键弹窗试玩及 `.zip` 静态包导出。
- **极简 Markdown 剧本语法（AI 极度友好）**：YAML Frontmatter 声明初始变量，`## scene_id` 写场景与选项/条件/赋值，人类和 Claude Code / Codex 都能直接读写与修改。
- **双 `<video>` 缓冲零黑屏切换 & 按住 `Ctrl` 3× 快进**：预加载候选后继视频并通过 `requestVideoFrameCallback` 等新帧合成后再切换层，杜绝分支切换黑屏闪动；二周目可长按 `Ctrl` 3 倍速快进并在选项/结局处自动减速。
- **树状故事线回溯地图（防剧透迷雾）**：自动 DAG 分层排布，未解锁分支以迷雾隐藏；点击任意已解锁节点**完整恢复进入该节点前的变量快照**，随时改写命运。
- **编译期 14 条静态逻辑检查（`cutscene check`）**：行号定位死胡同（`E004`）、悬空跳转（`E003`）、缺失视频（`E005`）、未声明变量（`E007`）、永假条件（`W002`）、无结局死循环（`W005`）与时长越界（`W004`）。
- **FFmpeg 增量媒体管线 + Range 预览服**：自动统一 H.264 / AAC / `+faststart` / 关键帧对齐并截取片中缩略图（内容哈希缓存秒级复编译）；`cutscene serve` 原生支持 HTTP `206 Partial Content`。
- **零重依赖 & 纯静态部署**：核心编译器仅依赖 Python 3.10+ 与 `PyYAML`；编译产物可直接托管在 GitHub Pages / Cloudflare Pages / Vercel。

---

## 快速开始 / Quick Start

需要 **Python 3.10+**、**FFmpeg + ffprobe**（加入 PATH，支持 `libx264` 与 `aac`）。核心依赖仅 `PyYAML`；离线演示生成器额外使用 `Pillow`。

```sh
python -m pip install -e ".[demo]"

# 1. 生成离线 7 场景可玩赛博 Demo（0 外网依赖）
cutscene demo demo_game

# 2. 静态检查剧本（有错误返回 1，可接入 CI）
cutscene check demo_game/story.md

# 3. 编译打包纯静态互动影游
cutscene build demo_game/story.md -o demo_dist

# 4. 启动支持 HTTP Range 的本地预览服
cutscene serve demo_dist --port 18080

# 5. 启动可视化创作工坊 GUI（自动打开浏览器）
cutscene studio demo_game
```

在未执行可编辑安装时，也可直接从源码运行（PowerShell），或在 Windows 上直接双击 `启动 Cutscene Studio.bat`：

```powershell
$env:PYTHONPATH = "src"
python -m cutscene studio examples/nocturne07
python -m cutscene init my_film
python -m cutscene check examples/nocturne07/story.md --skip-media-check
python -m unittest discover -s tests -v
```

---

## 剧本语法速览 / Screenplay Syntax

完整 10 场景 / 4 结局示例见 [`examples/nocturne07/story.md`](examples/nocturne07/story.md)。

```markdown
---
title: 雨夜第七号
subtitle: "NOCTURNE 07"
start: opening
resolution: 1280x720
fps: 24
vars:
  trust: 0
  has_key: false
  exposure: 0
---

## opening 午夜来电
video: clips/opening.mp4
午夜一点，暴雨冲刷旧城区。
prompt: 无人机还有十秒抵达天台，你的决定？
prompt_at: -5.2
countdown: 5.0
default: bookshop
- 接应林晚，潜入旧书店暗室 -> bookshop [set: trust += 1, default]
- 冲出天台拦截无人机 -> alley_ambush [set: exposure += 1; has_key = true]

## alley_ambush 霓虹暗巷
video: clips/alley_ambush.mp4
on_enter: exposure += 1
next: vault_gate

## vault_gate 第七号记忆中枢
video: clips/vault_gate.mp4
prompt: 最终抉择？
prompt_at: -6.0
countdown: 6.0
default: ending_exile
- 【隐藏】广播全城记忆 -> ending_dawn [when: has_key == true and trust >= 2 and exposure <= 1]
- 毁掉密钥，消失在雾里 -> ending_exile [default]

## ending_dawn 破晓协议
video: clips/ending_dawn.mp4
ending: true
ending_title: 真结局 · 破晓协议
```

- `prompt_at`：正数表示片头第 N 秒弹出，负数表示距离片尾 N 秒弹出；省略 `countdown` 则停留在最后一帧等待选择。
- 安全表达式（无 `eval`，Python 与浏览器共用同一套 JSON AST）：支持 `== != < <= > >=`、`and && or || not !`、括号、字符串、`=`、`+=`、`-=`。
- 在浏览器控制台可查看 `window.__cutsceneDebug.switches` 获取每次分支切换的毫秒耗时。

---

## 静态检查规则 / Static Checks

| 级别 | 规则编号 | 检查内容 |
| :--- | :--- | :--- |
| **Error** | `E001`–`E003` | 非法 Frontmatter / 重复场景 ID / 悬空跳转目标 |
| **Error** | `E004`–`E005` | 死胡同非结局场景 / 缺失视频文件（`--skip-media-check` 可跳过） |
| **Error** | `E006`–`E009` | 表达式语法错误 / 未声明变量 / 冲突 `default` / 冲突出口指令 |
| **Warning** | `W001`–`W003` | 不可达场景 / 静态永假条件 / 未使用的声明变量 |
| **Warning** | `W004`–`W005` | 倒计时或弹出点越界 / 无法到达任何结局的死循环 |

---

## MIT License

Copyright (c) 2026 cutscene contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
