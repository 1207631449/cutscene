"use strict";

function evaluate(node, vars) {
  const [op, left, right] = node;
  if (op === "lit") return left;
  if (op === "var") return vars[left];
  const a = evaluate(left, vars);
  if (op === "not") return !a;
  if (op === "and") return Boolean(a && evaluate(right, vars));
  if (op === "or") return Boolean(a || evaluate(right, vars));
  const b = evaluate(right, vars);
  if (op === "==") return a === b;
  if (op === "!=") return a !== b;
  if (op === "+" || op === "-") {
    const n = op === "+" ? a + b : a - b;
    if (typeof a !== "number" || typeof b !== "number" || !Number.isFinite(n))
      throw Error("需要有限数值");
    return n;
  }
  if (typeof a !== typeof b) return false;
  // Compare Unicode scalar values, including supplementary characters.
  if (typeof a === "string") {
    const x = Array.from(a), y = Array.from(b);
    let i = 0;
    while (i < x.length && x[i] === y[i]) i++;
    const diff = (x[i]?.codePointAt(0) ?? -1) - (y[i]?.codePointAt(0) ?? -1);
    return compare(op, diff, 0);
  }
  return compare(op, a, b);
}
function compare(op, a, b) {
  switch (op) {
    case "<": return a < b;
    case ">": return a > b;
    case "<=": return a <= b;
    case ">=": return a >= b;
    default: throw Error("invalid operator");
  }
}
function mutate(vars, items) {
  for (const {name, op, expr} of items)
    vars[name] = evaluate(op === "=" ? expr : [op[0], ["var", name], expr], vars);
}
function enter(state, scene, rewind = false, changes = []) {
  // Variables are scalars. Copy before applying entry effects, even on replay.
  const vars = {...(rewind ? state.unlockedNodes[scene.id].varsSnapshot : state.vars)};
  mutate(vars, changes);
  const varsSnapshot = {...vars};
  mutate(vars, scene.on_enter);
  state.unlockedNodes[scene.id] = {varsSnapshot, order: ++state.order};
  state.vars = vars;
  state.current = scene.id;
}
function targets(s) {
  return [...new Set([s.next, s.choices.find(c => c.default)?.target, s.default,
    ...s.choices.map(c => c.target)].filter(Boolean))];
}
function layout(story) {
  const queue = [story.start], levels = new Map([[story.start, 0]]), edges = [];
  for (const id of queue) {
    for (const to of targets(story.scenes[id])) {
      edges.push([id, to]);
      if (!levels.has(to)) {
        levels.set(to, levels.get(id) + 1);
        queue.push(to);
      }
    }
  }
  // Push merges beyond all parents on an acyclic route. Back edges stay finite.
  const degree = new Map(queue.map(id => [id, 0]));
  for (const [, to] of edges) degree.set(to, degree.get(to) + 1);
  const roots = queue.filter(id => !degree.get(id));
  for (const id of roots) {
    for (const to of targets(story.scenes[id])) {
      levels.set(to, Math.max(levels.get(to), levels.get(id) + 1));
      degree.set(to, degree.get(to) - 1);
      if (!degree.get(to)) roots.push(to);
    }
  }
  const cols = [], nodes = Object.create(null);
  for (const [id, level] of levels) (cols[level] ??= []).push(id);
  const height = Math.max(...cols.map(c => c.length)) * 158;
  cols.forEach((col, i) => col.forEach((id, j) => {
    nodes[id] = {x: i * 234 + 31, y: height/2 + (j - (col.length-1)/2)*158 - 65};
  }));
  return {nodes, edges, height, width: cols.length * 234};
}
if (typeof module !== "undefined") module.exports = {evaluate, mutate, enter, layout};
if (typeof document !== "undefined") {
  fetch("story.json", {cache:"no-store"}).then(r => r.json()).then(run)
    .catch(e => document.getElementById("title").textContent = String(e));
}

function run(story) {
  const $ = id => document.getElementById(id);
  const scenes = story.scenes, key = "cutscene:" + story.revision;
  const state = {vars:{...story.vars}, unlockedNodes:Object.create(null), order:0};
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (saved && Object.hasOwn(scenes, saved.current)) {
      Object.assign(state, saved);
      state.unlockedNodes = Object.assign(Object.create(null), saved.unlockedNodes);
    }
  } catch {}
  const debug = window.__cutsceneDebug = {state, switches:[], fastForward:false, playbackRate:1};
  const slots = [$("slotA"), $("slotB")];
  let active = 1, scene, busy = false, muted = false, toastId, ctrlHeld = false;
  let visible = [], remaining = null, lastTick = 0, finished = false;
  const map = $("map");
  function setFast(on) {
    const canFast = Boolean(on && scene && !finished && !map.open && $("decision").hidden && $("home").hidden);
    const rate = canFast ? 3 : 1;
    slots[active].playbackRate = rate;
    $("speed").hidden = !canFast;
    debug.fastForward = canFast;
    debug.playbackRate = rate;
  }
  document.title = $("title").textContent = story.title;
  $("subtitle").textContent = story.subtitle;
  $("resume").hidden = !state.current;
  function toast(text) {
    clearTimeout(toastId);
    $("toast").textContent = text;
    $("toast").hidden = false;
    toastId = setTimeout(() => $("toast").hidden = true, 2400);
  }
  function sound(value) {
    muted = value;
    slots.forEach(v => v.muted = value);
    $("sound").textContent = muted ? "开启声音" : "静音";
  }
  function load(id) {
    const v = slots[1-active];
    if (v.dataset.id !== id || v.error) {
      v.dataset.id = id;
      v.src = scenes[id].video;
      v.load();
    }
    return v;
  }
  const warmed = new Set();
  function preload() {
    const ids = targets(scene);
    if (ids.length) load(ids.shift());
    for (const id of ids) {
      const url = scenes[id].video;
      if (warmed.has(url)) continue;
      warmed.add(url);
      fetch(url).then(r => r.blob()).catch(() => warmed.delete(url));
    }
  }
  const first = load(story.start);
  first.style.opacity = 1;
  $("start").disabled = false;
  async function play(v) {
    try { await v.play(); }
    catch (e) {
      if (e.name !== "NotAllowedError") throw e;
      sound(true);
      await v.play();
      toast("已静音播放，点击「开启声音」");
    }
  }
  async function jump(id, rewind=false, changes=[], reset=false) {
    if (busy) return;
    busy = true;
    const t = performance.now(), old = slots[active], v = load(id);
    old.pause();
    try {
      if (v.currentTime || v.ended) v.currentTime = 0;
      await play(v);
      // Leave the previous frame on screen until a decoded frame is composited.
      await new Promise(resolve => {
        if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(resolve);
        else requestAnimationFrame(() => requestAnimationFrame(resolve));
        setTimeout(resolve, 180);
      });
      const prev = reset ? story.vars : state.vars;
      if (reset) state.vars = {...story.vars};
      enter(state, scenes[id], rewind, changes);
      scene = scenes[id];
      active = 1-active;
      old.playbackRate = 1;
      v.style.zIndex = 1;
      v.style.opacity = 1;
      old.style.zIndex = 0;
      old.style.opacity = 0;
      debug.lastSwitchMs = Math.round(performance.now()-t);
      debug.switches.push({id, ms:debug.lastSwitchMs});
      $("chapter").textContent = scene.title;
      $("home").hidden = $("finish").hidden = $("decision").hidden = true;
      finished = false;
      visible = [];
      remaining = null;
      setFast(ctrlHeld);
      const diff = Object.keys(state.vars).filter(k => prev[k] !== state.vars[k]);
      if (diff.length) toast(diff.map(k => k+" → "+state.vars[k]).join("　"));
      try { localStorage.setItem(key, JSON.stringify(state)); } catch { toast("无法保存到本机"); }
      preload();
    } catch (err) {
      v.pause();
      toast("无法进入场景 " + err.message);
    } finally { busy = false; }
  }
  function choose(c) {
    if (!busy && !map.open && visible.includes(c)) jump(c.target, false, c.mutations);
  }
  function showChoices(now) {
    setFast(false);
    visible = scene.choices.filter(c => !c.when || evaluate(c.when, state.vars));
    $("prompt").textContent = visible.length ? scene.prompt : "没有可用选项，请打开故事线地图回溯";
    $("options").replaceChildren();
    visible.forEach((c,i) => {
      const b = document.createElement("button");
      b.textContent = (i+1)+"　"+c.text;
      b.onclick = () => choose(c);
      b.onpointerenter = b.onfocus = () => { if (!busy) load(c.target); };
      $("options").append(b);
    });
    remaining = visible.length ? scene.countdown : null;
    lastTick = now;
    $("timer").hidden = remaining === null;
    $("decision").hidden = false;
  }
  function tick(now) {
    requestAnimationFrame(tick);
    if (busy || !scene || map.open || finished) return;
    const v = slots[active];
    if (scene.choices.length) {
      const dur = Number.isFinite(v.duration) && v.duration > 0 ? v.duration : scene.duration;
      const at = scene.prompt_at < 0 ? dur + scene.prompt_at : scene.prompt_at;
      if ($("decision").hidden &&
          (v.ended || (dur > 0 && v.currentTime >= Math.max(0, Math.min(dur, at)))))
        showChoices(now);
      if (remaining !== null) {
        remaining -= (now-lastTick)/1000;
        lastTick = now;
        $("timer").value = Math.max(0,remaining/scene.countdown);
        if (remaining <= 0) {
          remaining = null;
          choose(visible.find(c=>c.default) || visible.find(c=>c.target===scene.default) || visible[0]);
        }
      }
    } else if (v.ended && scene.next) jump(scene.next);
    else if (v.ended && scene.ending) {
      finished = true;
      setFast(false);
      const ends = Object.values(scenes).filter(s => s.ending);
      $("collection").textContent = "结局收集　"+ends.filter(s => state.unlockedNodes[s.id]).length+" / "+ends.length;
      $("badge").textContent = scene.ending_title || scene.title;
      $("summary").textContent = Object.entries(state.vars).map(([k,v]) => k+"  "+v).join("　");
      $("finish").hidden = false;
    }
  }
  requestAnimationFrame(tick);

  let resumeVideo = false;
  function openMap() {
    if (busy) return;
    ctrlHeld = false;
    setFast(false);
    resumeVideo = !slots[active].paused;
    slots[active].pause();
    const {nodes,edges,height,width} = layout(story);
    const tree = $("tree");
    tree.replaceChildren();
    tree.style.width = width+"px";
    tree.style.height = height+"px";
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("width",width);
    svg.setAttribute("height",height);
    tree.append(svg);
    for (const [a,b] of edges) {
      const x = nodes[a].x+172, y = nodes[a].y+65, u = nodes[b].x, w = nodes[b].y+65;
      const path = document.createElementNS(svg.namespaceURI,"path");
      path.setAttribute("d",`M${x} ${y} C${x+35} ${y} ${u-35} ${w} ${u} ${w}`);
      path.setAttribute("fill","none");
      path.setAttribute("stroke",state.unlockedNodes[a] && state.unlockedNodes[b] ? "#64ebda" : "#48596d");
      svg.append(path);
    }
    for (const [id,{x,y}] of Object.entries(nodes)) {
      const b = document.createElement("button"), s = scenes[id], record = state.unlockedNodes[id];
      b.className = "node"+(state.current===id?" current":"");
      b.style.left = x+"px";
      b.style.top = y+"px";
      b.disabled = !record;
      if (record) {
        const img = document.createElement("img");
        img.src = s.thumbnail;
        img.alt = "";
        b.append(img, s.ending ? "◆ "+(s.ending_title||s.title) : s.title);
        b.title = "#"+record.order+" "+s.caption;
        b.onclick = () => { resumeVideo=false; map.close(); jump(id,true); };
      } else b.textContent = "◇　未解锁";
      tree.append(b);
    }
    map.showModal();
    tree.querySelector(".current")?.scrollIntoView({block:"nearest",inline:"center"});
  }
  map.onclose = () => {
    lastTick = performance.now();
    if (resumeVideo) play(slots[active]).catch(e=>toast(e.message));
  };
  $("close").onclick = () => map.close();
  $("atlas").onclick = $("rewrite").onclick = openMap;
  $("start").onclick = $("restart").onclick = () => jump(story.start,false,[],true);
  $("resume").onclick = () => jump(state.current,true);
  $("sound").onclick = () => sound(!muted);
  document.addEventListener("keydown", e => {
    if (e.key === "Control") {
      if (!e.repeat && !e.altKey && !e.metaKey) {
        ctrlHeld = true;
        setFast(true);
      }
      return;
    }
    if (e.repeat || e.altKey || e.ctrlKey || e.metaKey || map.open) return;
    if (/^[1-9]$/.test(e.key) && visible[e.key-1]) choose(visible[e.key-1]);
    if (e.key.toLowerCase()==="m") openMap();
  });
  document.addEventListener("keyup", e => {
    if (e.key === "Control") { ctrlHeld = false; setFast(false); }
  });
  window.addEventListener("blur", () => { ctrlHeld = false; setFast(false); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { ctrlHeld = false; setFast(false); }
  });
}
