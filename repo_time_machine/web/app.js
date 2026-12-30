"use strict";

const $ = id => document.getElementById(id);
const report = JSON.parse($("data").textContent);
const commits = report.commits;
const last = commits.length - 1;
const icons = {
  branch: "M6 3v12m0 0a3 3 0 1 0 .1 0M18 9a3 3 0 1 0-.1 0M6 15c7 0 12-1 12-6",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2.3c-1.5 1-2 1.2-2 2.7M12 17v.1",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  prev: "M5 5v14M19 5 9 12l10 7Z",
  next: "M19 5v14M5 5l10 7-10 7Z",
  play: "M7 4v16l12-8Z", pause: "M6 5h4v14H6zM14 5h4v14h-4z",
  map: "M3 4h18v16H3zM11 4v16m0-9h10",
  list: "M4 6h1m4 0h11M4 12h1m4 0h11M4 18h1m4 0h11",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  folder: "M3 5h7l2 3h9v12H3z",
  file: "M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h4",
};

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function svg(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
  return node;
}
function icon(name, size = 16) {
  const image = svg("svg", {width: size, height: size, viewBox: "0 0 24 24",
    "aria-hidden": "true", fill: ["play", "pause"].includes(name) ? "currentColor" : "none",
    stroke: "currentColor", "stroke-width": 1.8, "stroke-linejoin": "round", "stroke-linecap": "round"});
  image.append(svg("path", {d: icons[name]}));
  return image;
}
function button(cls, label, action) {
  const node = el("button", cls);
  node.title = label;
  node.setAttribute("aria-label", label);
  node.onclick = action;
  return node;
}
const bytes = n => {
  const i = Math.min(4, Math.floor(Math.log2(Math.max(1, n)) / 10));
  return Number((n / 1024 ** i).toFixed(1)) + " " + ["B","KiB","MiB","GiB","TiB"][i];
};
const signed = n => (n < 0 ? "−" : n > 0 ? "+" : "") + bytes(Math.abs(n));
const day = i => new Date(commits[i].date + "T00:00:00Z").toLocaleDateString("en-US",
  {month:"short", day:"numeric", year:"numeric", timeZone:"UTC"});
const subject = i => commits[i].subject || "Commit " + commits[i].id.slice(0, 8);
const basename = path => path.split("/").pop();
const totalBase = Object.values(report.base).reduce((n, size) => n + size, 0);
const state = {index: last, folder: "", selected: null, activity: false, list: false, changes: false};
let timer = null, speed = 1, live, touches, changed;

// Keep one materialized snapshot. Advancing by one frame costs only that delta.
let built = -1;
function reset() {
  live = new Map(Object.entries(report.base));
  touches = new Map();
  built = -1;
}
function touch(path, i, size) {
  if (!touches.has(path)) touches.set(path, []);
  touches.get(path).push({i, size});
}
function snapshot(i) {
  if (!live || i < built) reset();
  while (built < i) {
    const batch = commits[++built].changes;
    for (const c of batch) {
      if (c.old || c.kind === "delete") {
        live.delete(c.old || c.path);
        touch(c.old || c.path, built, 0);
      }
    }
    for (const c of batch) {
      if (c.kind !== "delete") {
        live.set(c.path, c.size);
        touch(c.path, built, c.size);
      }
    }
  }
  changed = new Set(commits[i].changes.map(c => c.path));
}

// Timeline x is commit order, independent of clock skew and long idle periods.
function drawTimeline() {
  const chart = $("chart");
  const w = chart.clientWidth, h = chart.clientHeight;
  const peak = commits.reduce((max, c) => Math.max(max, c.bytes), 1);
  const x = i => last ? w * i / last : w;
  const y = i => h - 2 - (h - 9) * commits[i].bytes / peak;
  const line = commits.map((_, i) => x(i) + "," + y(i)).join(" ");
  const start = last ? "" : "0," + y(0) + " ";
  const gradient = svg("linearGradient", {id:"fade", x2:"0", y2:"1"});
  gradient.append(svg("stop", {offset:0, "stop-color":"#b8a4ff", "stop-opacity":.55}),
                  svg("stop", {offset:1, "stop-color":"#eae5ff", "stop-opacity":.25}));
  chart.replaceChildren(gradient);
  for (let i = 0; i <= 10; i++) {
    chart.append(svg("line", {x1:w*i/10, x2:w*i/10, y1:0, y2:h, stroke:"#ecebf4", "stroke-dasharray":"3 3"}));
  }
  chart.append(svg("polygon", {points:"0,"+h+" "+start+line+" "+w+","+h, fill:"url(#fade)"}),
               svg("polyline", {points:start+line, fill:"none", stroke:"#7051df", "stroke-width":2.3, "stroke-linejoin":"round"}));
  const pos = x(state.index);
  chart.append(svg("rect", {x:pos, y:0, width:w-pos, height:h, fill:"white", opacity:.6}),
               svg("line", {x1:pos, x2:pos, y1:0, y2:h, stroke:"#5636da", "stroke-width":2}),
               svg("circle", {cx:pos, cy:y(state.index), r:5.8, fill:"#5636da", stroke:"white", "stroke-width":2}));
}

function updateHeader() {
  const i = state.index, c = commits[i];
  const diff = c.bytes - (i ? commits[i-1].bytes : totalBase);
  $("count").textContent = "Commit " + (i + 1) + " of " + commits.length;
  $("hash").textContent = c.id.slice(0, 8);
  $("hash").title = c.id;
  $("when").textContent = day(i);
  $("title").textContent = $("title").title = subject(i);
  $("size").textContent = bytes(c.bytes);
  $("files").textContent = c.files.toLocaleString("en-US");
  $("delta").textContent = signed(diff);
  $("delta").className = diff < 0 ? "down" : diff > 0 ? "up" : "";
  $("prev").disabled = !i;
  $("next").disabled = i === last;
  $("seek").value = i;
  $("seek").setAttribute("aria-valuetext", (i+1) + " of " + commits.length + ", " + subject(i));
  $("nChanges").textContent = c.changes.length;
  drawTimeline();
}

// Binary treemap: partition a descending list near half of the weight and
// split along the longer axis. Keep each directory in a single rectangle.
function partition(items, x, y, w, h, draw) {
  if (!items.length || w < 1 || h < 1) return;
  if (items.length === 1) return draw(items[0], x, y, w, h);
  const total = items.reduce((n, item) => n + item.weight, 0);
  let a = items[0].weight, cut = 1;
  while (cut < items.length - 1 && Math.abs(2*(a+items[cut].weight)-total) < Math.abs(2*a-total)) {
    a += items[cut++].weight;
  }
  const vertical = w >= h;
  const edge = Math.round((vertical ? w : h) * a / total);
  partition(items.slice(0,cut), x, y, vertical ? edge : w, vertical ? h : edge, draw);
  partition(items.slice(cut), vertical ? x+edge : x, vertical ? y : y+edge,
            vertical ? w-edge : w, vertical ? h : h-edge, draw);
}

const palette = [
  ["#5130b8", "#efebff", "#d6cbff"], ["#076659", "#dff6ef", "#ace9d6"],
  ["#2355a0", "#e7f1ff", "#bfdcff"], ["#944116", "#fff0df", "#ffcfab"],
  ["#96385f", "#ffedf4", "#fac8dc"], ["#505874", "#eef0f7", "#dbe0ee"],
  ["#785808", "#fff8d8", "#f9e793"]
];
const folders = new Map();
function colors(key) {
  if (!key) return palette[5];
  if (!folders.has(key)) folders.set(key, folders.size % palette.length);
  return palette[folders.get(key)];
}
function place(node, x, y, w, h) {
  Object.assign(node.style, {left:x+"px", top:y+"px", width:w+"px", height:h+"px"});
}
function openFolder(folder) {
  state.folder = folder;
  $("find").value = "";
  drawFiles();
}
function choose(path) {
  pause();
  state.selected = path;
  state.changes = false;
  if (!path.startsWith(state.folder) || !path.toLowerCase().includes($("find").value.toLowerCase())) {
    state.folder = "";
    $("find").value = "";
  }
  markSelection();
  drawInspector();
  if (window.innerWidth <= 800) $("details").parentElement.scrollIntoView({block:"nearest"});
}
function markSelection() {
  for (const node of document.querySelectorAll("[data-path]")) {
    const active = node.dataset.path === state.selected;
    node.classList.toggle("chosen", active);
    node.setAttribute("aria-pressed", active);
  }
}
function valueLabel(f) {
  return state.activity ? f.count + (f.count === 1 ? " touch" : " touches") : bytes(f.size);
}
function renderGroup(group, x, y, width, height) {
  if (width < 7 || height < 7) return;
  const box = el("div", "group");
  const [tone, wash, fill] = colors(group.name);
  for (const [k, v] of Object.entries({tone, wash, fill})) box.style.setProperty("--"+k, v);
  place(box, x+2, y+2, width-4, height-4);
  const head = group.name && height > 58 && width > 65 ? 30 : 4;
  if (head === 30) {
    const top = button("groupTitle", "Open " + group.name, () => openFolder(state.folder + group.name + "/"));
    top.append(icon("folder", 15), el("span", "name", group.name));
    if (width > 135) top.append(el("small", "", group.items.length + (group.items.length === 1 ? " file" : " files")));
    box.append(top);
  }
  partition(group.items, 4, head, width-12, height-head-8, (f, a, b, w, h) => {
    if (w < 4 || h < 4) return;
    const tile = button("tile", f.path + " · " + valueLabel(f), () => choose(f.path));
    tile.dataset.path = f.path;
    place(tile, a+1, b+1, w-2, h-2);
    if (w > 43 && h > 22) tile.append(el("strong", "", f.path.slice(state.folder.length+group.name.length+(group.name ? 1 : 0))));
    if (w > 72 && h > 52) tile.append(el("small", "", valueLabel(f)));
    if (changed.has(f.path) && w > 30 && h > 45) tile.append(el("span","dot"));
    box.append(tile);
  });
  $("map").append(box);
}
function drawFiles() {
  const query = $("find").value.toLowerCase();
  const list = state.list || !!query;
  $("map").hidden = list;
  $("list").hidden = !list;
  $("map").replaceChildren();
  $("list").replaceChildren();
  for (const [id, active] of [["mapButton", !list], ["listButton", list],
      ["bySize", !state.activity], ["byActivity", state.activity]]) $(id).setAttribute("aria-pressed", active);
  const root = button("", "Repository root", () => openFolder(""));
  root.append(icon("folder"), el("strong", "name", report.name));
  $("crumbs").replaceChildren(root);
  let parent = "";
  for (const name of state.folder.split("/").filter(Boolean)) {
    parent += name + "/";
    const path = parent;
    const crumb = button("", path, () => openFolder(path));
    crumb.append(el("strong", "name", name));
    $("crumbs").append(el("span","","/"), crumb);
  }
  const entries = [];
  for (const [path, size] of live) {
    if (!path.startsWith(state.folder) || !path.toLowerCase().includes(query)) continue;
    const count = touches.get(path)?.length || 0;
    const metric = state.activity ? count : size;
    entries.push({path, size, count, metric, weight:Math.max(1,metric)});
  }
  entries.sort((a,b) => b.metric - a.metric || a.path.localeCompare(b.path));
  $("visible").textContent = entries.length + " of " + live.size + " files";
  $("hint").textContent = list ? "Select a file to inspect its history" :
    (state.activity ? "Area by commits" : "Area by bytes") + "  ·  Dots mark changes";
  if (!entries.length) {
    $(list ? "list" : "map").append(el("p","empty", query ? "No matching files at this commit." :
      "No files here at this commit."));
  } else if (list) {
    const fragment = document.createDocumentFragment();
    for (const f of entries) {
      const row = button("row", f.path, () => choose(f.path));
      row.dataset.path = f.path;
      row.append(icon("file"), el("span","name", f.path), el("small","",valueLabel(f)));
      fragment.append(row);
    }
    $("list").append(fragment);
  } else {
    const groups = new Map();
    for (const f of entries) {
      const rel = f.path.slice(state.folder.length);
      const name = rel.includes("/") ? rel.split("/")[0] : "";
      if (!groups.has(name)) groups.set(name,{name, weight:0, items:[]});
      const group = groups.get(name);
      group.weight += f.weight;
      group.items.push(f);
    }
    const ordered = Array.from(groups.values()).sort((a,b) => b.weight - a.weight);
    partition(ordered, 0, 0, $("map").clientWidth, $("map").clientHeight, renderGroup);
  }
  markSelection();
}

function related(path, history) {
  const counts = new Map();
  for (const {i} of history) {
    const batch = commits[i].changes;
    if (batch.length > 50) continue;
    for (const {path: other} of batch) {
      if (other !== path && live.has(other)) counts.set(other, (counts.get(other) || 0) + 1);
    }
  }
  return Array.from(counts).sort(([a,x],[b,y]) => y-x || a.localeCompare(b)).slice(0,3);
}

function sparkline(path, history) {
  const graph = el("div","spark");
  const peak = history.reduce((max, c) => Math.max(max,c.size), Math.max(1,report.base[path] || 0));
  const byIndex = new Map(history.map(t => [t.i,t.size]));
  let size = report.base[path] || 0;
  // Cap the number of buttons, sampling each bucket at its final commit.
  const step = Math.ceil((state.index+1)/60);
  let touched = false;
  for (let i = 0; i <= state.index; i++) {
    if (byIndex.has(i)) {
      touched = true;
      size = byIndex.get(i);
    }
    if ((i+1)%step && i !== state.index) continue;
    const bar = button(touched ? "touch" : "", day(i) + " · " + bytes(size), () => go(i));
    bar.style.height = (100*size/peak) + "%";
    graph.append(bar);
    touched = false;
  }
  return graph;
}

function drawChanges(panel) {
  const batch = commits[state.index].changes;
  panel.append(el("p","note","Changes against the first parent. Deleted files open at the previous step when available."));
  if (!batch.length) panel.append(el("p","empty","No tracked paths changed."));
  for (const c of batch) {
    const removed = c.kind === "delete";
    const name = c.old ? c.old + " → " + c.path : c.path;
    const row = button("row", c.kind + " " + name, () => {
      if (removed) go(state.index-1);
      choose(c.path);
    });
    row.disabled = removed && !state.index;
    row.append(el("span","kind "+c.kind, {add:"A", edit:"M", rename:"R", delete:"D"}[c.kind]),
               el("span","name",name), el("small","",signed(c.size-(c.before || 0))));
    panel.append(row);
  }
}

function drawInspector() {
  $("inspectTab").setAttribute("aria-pressed", !state.changes);
  $("changesTab").setAttribute("aria-pressed", state.changes);
  const panel = $("details");
  panel.replaceChildren();
  panel.scrollTop = 0;
  if (state.changes) return drawChanges(panel);
  const path = state.selected;
  if (!path || !live.has(path)) {
    panel.append(el("p","empty","Select a file on the map or in the list."));
    return;
  }
  const history = touches.get(path) || [];
  const file = el("div","file"), emblem = el("i","icon"), text = el("div");
  emblem.append(icon("file",22));
  file.title = path;
  text.append(el("strong","ellipsis",basename(path)),el("small","ellipsis",path));
  file.append(emblem, text);
  const facts = el("div","facts");
  for (const [name, value] of [["Current size",bytes(live.get(path))],["Commits",history.length]]) {
    const fact = el("div","",name);
    fact.append(el("strong","",value));
    facts.append(fact);
  }
  panel.append(file, facts, el("h3","","Size history"), sparkline(path, history));
  const pairs = el("div","section");
  pairs.append(el("h3","","Changed together"));
  const results = related(path,history);
  if (!results.length) pairs.append(el("p","note","No shared commits with other current files."));
  for (const [other, count] of results) {
    const link = button("pair",other, () => choose(other));
    link.append(el("span","ellipsis",other), el("small","",count + (count === 1 ? " commit" : " commits")));
    pairs.append(link);
  }
  const jumps = el("div","section");
  jumps.append(el("h3","","Recent changes"));
  for (const {i} of history.slice(-5).reverse()) {
    const jump = button("jump",subject(i), () => go(i));
    jump.append(el("span","ellipsis",subject(i)), el("small","",day(i).split(",")[0]));
    jumps.append(jump);
  }
  if (!history.length) jumps.append(el("p","note","Unchanged in this window."));
  panel.append(pairs, jumps);
}

function render() {
  snapshot(state.index);
  if (!live.has(state.selected)) {
    state.selected = commits[state.index].changes.find(c => live.has(c.path))?.path || live.keys().next().value;
  }
  updateHeader();
  drawFiles();
  drawInspector();
}
function go(i) {
  state.index = Math.max(0,Math.min(last,i));
  pause();
  render();
}
function pause() {
  clearInterval(timer);
  timer = null;
  $("play").replaceChildren(icon("play",19));
  $("play").setAttribute("aria-label",state.index === last ? "Replay history" : "Play history");
}
function play() {
  if (!last) return;
  if (state.index === last) go(0);
  $("play").replaceChildren(icon("pause",19));
  $("play").setAttribute("aria-label","Pause history");
  timer = setInterval(() => {
    state.index++;
    render();
    if (state.index === last) pause();
  }, 1100/speed);
}
function toggle() {
  if (timer) pause();
  else play();
}
function save() {
  const blob = new Blob([JSON.stringify(report,null,2)], {type:"application/json"});
  const link = el("a");
  link.href = URL.createObjectURL(blob);
  link.download = "replay.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

document.title = report.name + " · Repo Time Machine";
for (const target of document.querySelectorAll("[data-icon]")) target.append(icon(target.dataset.icon));
$("repo").textContent = report.name;
$("ref").textContent = report.ref;
$("sample").hidden = !report.demo;
$("start").textContent = day(0);
$("end").textContent = day(last);
$("scope").textContent = "First-parent history · " + (report.limited ? "Latest " : "") + commits.length +
  (last ? " commits" : " commit") + (report.shallow ? " · Shallow clone" : "") + " · Offline report";
$("help").onclick = () => { pause(); $("guide").showModal(); };
$("export").onclick = save;
$("play").onclick = toggle;
$("play").disabled = $("seek").disabled = !last;
$("prev").onclick = () => go(state.index-1);
$("next").onclick = () => go(state.index+1);
$("speed").onclick = () => {
  speed = speed === 4 ? .5 : speed*2;
  $("speed").textContent = speed + "×";
  if (timer) { pause(); play(); }
};
$("seek").max = last;
$("seek").oninput = e => go(Number(e.target.value));
$("seek").onpointermove = e => {
  const rect = e.target.getBoundingClientRect();
  const fraction = Math.min(1, Math.max(0, (e.clientX-rect.left-8)/(rect.width-16)));
  const i = Math.round(fraction*last);
  $("tip").hidden = false;
  $("tip").textContent = day(i)+" · "+bytes(commits[i].bytes);
  $("tip").style.left = Math.max(84,Math.min(rect.width-100,fraction*(rect.width-16)))+"px";
};
$("seek").onpointerleave = () => { $("tip").hidden = true; };
$("mapButton").onclick = () => { state.list = false; $("find").value = ""; drawFiles(); };
$("listButton").onclick = () => { state.list = true; drawFiles(); };
$("bySize").onclick = () => { state.activity = false; drawFiles(); };
$("byActivity").onclick = () => { state.activity = true; drawFiles(); };
$("find").oninput = () => { pause(); drawFiles(); };
$("inspectTab").onclick = () => { state.changes = false; drawInspector(); };
$("changesTab").onclick = () => { state.changes = true; drawInspector(); };
document.addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey || $("guide").open || e.target === $("find")) return;
  if (e.key === "/") { e.preventDefault(); $("find").focus(); }
  if (e.key === " " && !e.target.closest("button")) { e.preventDefault(); toggle(); }
  if (e.target === $("seek")) return;
  if (e.key === "ArrowLeft") go(state.index-1);
  if (e.key === "ArrowRight") go(state.index+1);
});
window.addEventListener("resize", () => { drawTimeline(); drawFiles(); });
pause();
render();
