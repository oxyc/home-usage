// For both pages. graphs.py puts it in them, after DATA. Each page has its own drawAll().
const DAY = 86400000, $ = id => document.getElementById(id);
const dark = matchMedia("(prefers-color-scheme: dark)"), wideScreen = matchMedia("(min-width: 900px)"), still = matchMedia("(prefers-reduced-motion: reduce)");
const ICONS = {
  home: "M3 11 12 4l9 7M6 9.5V20h12V9.5M10 20v-6h4v6", camera: "M4 7h11v10H4zM15 11l5-3v8l-5-3", play: "M8 5l11 7-11 7z",
  basket: "M4 10h16l-2 9H6zM8 10l3-6M16 10l-3-6", wifi: "M2.5 9.5a14 14 0 0 1 19 0M5.8 13a9 9 0 0 1 12.4 0M9 16.4a4.5 4.5 0 0 1 6 0M12 19.5h.01",
  bolt: "M13 3 5 14h6l-1 7 8-11h-6z", globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M3 12h18M12 3c3 3 3.5 6 3.5 9s-.5 6-3.5 9c-3-3-3.5-6-3.5-9S9 6 12 3",
  start: "M4 4h7v7H4zM14 4h6v7h-6zM4 14h7v6H4zM14 14h6v6h-6z", flat: "M6 21V4h12v17M4 21h16M10 8h.01M14 8h.01M10 12h.01M14 12h.01M11 21v-4h2v4",
  house: "M3 11 12 4l9 7M6 9.5V20h12V9.5M10 20v-6h4v6", bill: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9.5 8h5M9.5 12h5", power: "M12 3v8M6.3 6.8a8 8 0 1 0 11.4 0", clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3 2",
  date: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", wind: "M3 9h11a3 3 0 1 0-3-3M3 14h15a3 3 0 1 1-3 3", card: "M3 6h18v12H3zM3 10h18M7 14.5h4",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2.5V4M12 20v1.5M2.5 12H4M20 12h1.5M5.3 5.3l1 1M17.7 17.7l1 1M5.3 18.7l1-1M17.7 6.3l1-1", moon: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z",
  partly: "M9 20h8.5a3.5 3.5 0 0 0 .3-7A5 5 0 0 0 8.3 14.1 3 3 0 0 0 9 20zM5.3 12.6a4 4 0 0 1 6.4-4.3M8.5 3v1.5M2 9.5h1.5M3.8 4.8l1 1M13.2 4.8l-1 1", cloud: "M7 18h10.5a4 4 0 0 0 .3-8A6 6 0 0 0 6.3 11 3.5 3.5 0 0 0 7 18z",
  drop: "M12 3c4 4.6 6.5 8 6.5 11.5a6.5 6.5 0 0 1-13 0C5.5 11 8 7.6 12 3z", fog: "M4 7h13M7 11h13M4 15h13M8 19h9", rain: "M7 14h10.5a4 4 0 0 0 .3-8A6 6 0 0 0 6.3 7 3.5 3.5 0 0 0 7 14zM8.5 17.5l-1 3M12.5 17.5l-1 3M16.5 17.5l-1 3", thunder: "M7 14h10.5a4 4 0 0 0 .3-8A6 6 0 0 0 6.3 7 3.5 3.5 0 0 0 7 14zM12.5 14l-2.5 4h4l-2.5 4",
};
const num = (v, d = 0) => v.toLocaleString("en", { minimumFractionDigits: d, maximumFractionDigits: d });
// Money is in pesos, or in US dollars at today's rate if that was picked. Both pages remember which.
const RATE = DATA.dollar?.pesos;
let usd = !!RATE && localStorage.cash === "usd";
const cash = v => usd ? v / RATE : v, unit = () => usd ? "US dollars" : "pesos";
const peso = v => `${Math.round(cash(v)) < 0 ? "−" : ""}${usd ? "US$" : "$"}\u00a0${num(Math.abs(Math.round(cash(v))))}`;
const when = (day, o) => new Date(day + "T00:00Z").toLocaleDateString("en-GB", { timeZone: "UTC", ...o }).replace(",", "");
const dayName = d => when(d, { day: "numeric", month: "short" });
const weekday = d => when(d, { weekday: "short", day: "numeric", month: "short" });
const monthName = m => when(m + "-01", { month: "long", year: "numeric" });
const sum = l => l.reduce((a, b) => a + b, 0);
const mean = l => sum(l) / (l.length || 1);
const median = l => [...l].sort((a, b) => a - b)[Math.floor(l.length / 2)] ?? 0;
const shift = (day, by) => new Date(Date.parse(day) + by * DAY).toISOString().slice(0, 10);
const calendar = (a, b) => { const l = []; for (let d = a; d <= b; d = shift(d, 1)) l.push(d); return l; };
const times = r => r >= 1.95 ? `${num(r, 1)} times` : null;
const versus = r => times(r) ?? (Math.abs(r - 1) < .03 ? "about the same as" : `${num(Math.abs(r - 1) * 100)}% ${r > 1 ? "more" : "less"} than`);
const capital = s => s[0].toUpperCase() + s.slice(1);
const count = (n, word) => `${num(n)} ${word}${n === 1 ? "" : "s"}`;
const list = l => l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} and ${l.at(-1)}`;
const inDays = wait => wait === 0 ? "Today." : wait === 1 ? "Tomorrow." : `In ${wait} days.`;

const TODAY = new Date().toLocaleDateString("en-CA");
// The dates in config.json that this phone or computer was told are done
const DONE = new Set(JSON.parse(localStorage.done ?? "[]")), dateKey = d => `${d.due} ${d.name}`;

function node(tag, text, cls, attrs) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  return el;
}
function fill(id, ...kids) { (typeof id === "string" ? $(id) : id).replaceChildren(...kids.filter(k => k != null)); }
function icon(name, cls = "") {
  const t = document.createElement("template");
  t.innerHTML = `<svg class="icon ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name] ?? ICONS.globe}"/></svg>`;
  return t.content.firstChild;
}
const chevron = () => { const t = document.createElement("template"); t.innerHTML = '<svg class="icon chev" viewBox="0 0 8 14" aria-hidden="true"><path d="M1 1l6 6-6 6"/></svg>'; return t.content.firstChild; };
const fig = (value, unit, cls = "") => { const el = node("span", value, "fig " + cls); if (unit) el.append(node("small", unit)); return el; };
function span(first, last, year = true) {
  const y = year ? { year: "numeric" } : {}, full = { day: "numeric", month: "short", ...y };
  if (first === last) return when(first, full);
  const same = first.slice(0, 7) === last.slice(0, 7);
  const start = same ? { day: "numeric" } : first.slice(0, 4) === last.slice(0, 4) || !year ? { day: "numeric", month: "short" } : full;
  return `${when(first, start)}${same ? "–" : " – "}${when(last, full)}`;
}

// The money in both pages: what is known for the next 30 days, without the dates that are done
const soon = () => DATA.money.coming.filter(c => c.day >= TODAY && !DONE.has(`${c.day} ${c.what}`));
// A card statement comes once a month
const noStatement = until => until < shift(TODAY, -45);
const thanNormal = m => `${versus(m.pesos / m.normal)} ${m.whole ? "a normal month" : "the same days of a normal month"}`;
const KINDS = [["house", "Fixed"], ["people", "Day to day"], ["once", "Big single purchases"]];
const groupName = group => group === "fees" ? "Delivery and charges" : capital(group.replaceAll("-", " "));

// ---------- Drawing ----------
// The colours of the sky by the hour, and the hills and the stars behind the words at the top
function sky() {
  const asked = new URLSearchParams(location.search).get("sky"), hour = new Date().getHours();
  const sky = dark.matches ? "night" : asked ?? (hour >= 7 && hour < 19 ? "day" : "dusk");
  document.documentElement.dataset.sky = sky;
  document.querySelector("[name=theme-color]").content = { day: "#2f6694", dusk: "#35416f", night: "#0c1222" }[sky];
  const back = document.createElement("template"), floor = 28;
  const stars = [[56, 6], [64, 14], [71, 5], [78, 20], [84, 9], [91, 16], [96, 6], [47, 4], [88, 30], [60, 26], [97, 34]];
  back.innerHTML = `<div class="stars">${stars.map(([x, y]) => `<i style="left:${x}%;top:${y}%"></i>`).join("")}</div>
    <svg class="back" style="bottom:${floor - 14}px" height="50" viewBox="0 0 400 62" preserveAspectRatio="none" aria-hidden="true"><path fill="var(--hill)" d="M0 40C40 34 70 22 118 20c52-2 74 14 128 18 60 4 96-22 154-20v44H0z"/><path fill="var(--sea)" d="M0 44h400v18H0z"/></svg>
    <svg class="back" style="bottom:-1px" height="${floor}" viewBox="0 0 400 60" preserveAspectRatio="none" aria-hidden="true"><path fill="var(--page)" d="M0 14C70 2 130 0 200 6s140 6 200-2v56H0z"/></svg>`;
  return back.content;
}
function legend(id, items) {
  fill(id, ...items.map(([color, label, cls]) => {
    const el = node("span");
    if (color?.nodeType) el.append(color);
    else { const i = node("i", null, cls); i.style.background = cls === "ramp" ? color : `var(--${color})`; el.append(i); }
    el.append(label);
    return el;
  }));
}
function ticks(max, n = 3) {
  const raw = max / n, size = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 3, 5, 10].map(k => k * size).find(s => s >= raw), l = [];
  for (let i = 0; i * step < max + step * .999; i++) l.push(i * step);
  return { l, top: l.at(-1), d: Number.isInteger(step) ? 0 : step < .1 || Math.abs(step - .25) < .001 ? 2 : 1 };
}
const R = 36; // room for the numbers on the right
function grid(max, PW, T, H, n) {
  const { l, top, d } = ticks(Math.max(max, .001), n), y = v => T + H * (1 - v / top), short = t => top < 10000 ? num(t, d) : t >= 1e6 ? `${num(t / 1e6, t % 1e6 ? 1 : 0)}M` : t ? `${num(t / 1000, l[1] % 1000 ? 1 : 0)}k` : "0";
  return { y, out: l.map(t => `<line x1="0" x2="${PW}" y1="${y(t)}" y2="${y(t)}" stroke="var(--grid)"/><text x="${PW + 6}" y="${y(t) + 4}">${short(t)}</text>`).join("") };
}
// A column of one or more parts from the bottom up, rounded at the top
function column(x, wide, y, parts, faint) {
  let base = 0, out = "";
  const shown = [], pixels = v => y(0) - y(v);
  for (const [color, v] of parts) if (v > 0) { if (shown.length && pixels(v) < 1.5) shown.at(-1)[1] += v; else shown.push([color, v]); }
  shown.forEach(([color, v], n) => {
    const last = n === shown.length - 1, y0 = y(base), y1 = y(base += v), h = Math.max(.5, y0 - y1 - (!last && y0 - y1 > 4 && wide > 5 ? 2 : !last && y0 - y1 > 3 ? 1 : 0)), r = last ? Math.min(4, wide / 2, h) : 0;
    out += `<path fill="var(--${color})" ${faint ? 'opacity=".45"' : ""} d="M${x.toFixed(2)} ${y0}v${-(h - r)}q0 ${-r} ${r} ${-r}h${(wide - 2 * r).toFixed(2)}q${r} 0 ${r} ${r}v${h - r}z"/>`;
  });
  return out;
}
const svg = (W, H, label, out) => `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="img" aria-label="${label}">${out}</svg>`;

// Finger, mouse and arrow keys on a chart, in one place. show(i, final) and hide() do the rest.
function scrub(el, n, PW, { label, text, show, hide, open, tap }) {
  let at = null, held = false;
  Object.entries({ tabindex: 0, role: "slider", "aria-label": label, "aria-valuemin": 0, "aria-valuemax": n - 1 }).forEach(([k, v]) => el.setAttribute(k, v));
  const move = (i, final) => {
    at = Math.max(0, Math.min(n - 1, i));
    el.setAttribute("aria-valuenow", at);
    el.setAttribute("aria-valuetext", text(at));
    show(at, final);
  };
  const index = e => Math.floor((e.clientX - el.getBoundingClientRect().left) / PW * n);
  el.onpointerdown = e => { held = true; move(index(e)); };
  el.onpointermove = e => { if (held || e.pointerType === "mouse") move(index(e)); };
  el.onpointerup = e => { held = false; move(index(e), true); };
  // Not earlier, or the click of the same tap lands on what the tap opened
  el.onclick = () => tap?.(at);
  el.onpointercancel = () => { held = false; hide(); };
  el.onpointerleave = e => { if (e.pointerType === "mouse") { held = false; hide(); } };
  el.onblur = hide;
  el.onkeydown = e => {
    const by = { ArrowLeft: -1, ArrowRight: 1, Home: -n, End: n }[e.key];
    if (by) { e.preventDefault(); move((at ?? n) + by, true); }
    else if (e.key === "Enter" && at != null) open?.(at);
  };
}
function bubble(el, x, head, text) {
  el.querySelector(".bubble")?.remove();
  if (head == null) return;
  const b = node("div", null, "bubble", { "aria-hidden": "true" });
  b.append(node("b", head), text);
  el.append(b);
  b.style.left = Math.max(0, Math.min(el.clientWidth - b.offsetWidth, x - b.offsetWidth / 2)) + "px";
}
// A small column chart with a bubble. items: {parts, label, head, text, above, faint, on}. pick(i) runs on a tap, on is the
// one that is picked, and usual is the height of a dashed line.
function columns(el, items, H, label, pick, usual) {
  const W = el.clientWidth, PW = W - R, T = 18, band = PW / items.length, wide = Math.min(24, band - (band > 8 ? 2 : 1));
  const { y, out: lines } = grid(Math.max(usual ?? 0, ...items.map(i => sum(i.parts.map(p => p[1])))), PW, T, H);
  let out = lines + `<rect class="sel" y="${T}" height="${H}" width="0"/>`;
  // On a narrow screen a label that would touch the next one is left out. The newest one always stays.
  const shown = new Set();
  for (let i = items.length - 1, free = Infinity; i >= 0; i--) {
    const half = (items[i].label?.length ?? 0) * 3.1 + 1;
    if (items[i].label && (i + .5) * band + half <= free) { shown.add(i); free = (i + .5) * band - half; }
  }
  items.forEach((item, i) => {
    const total = sum(item.parts.map(p => p[1])), mid = (i + .5) * band;
    if (item.on) out += `<rect x="${mid - Math.min(band, 44) / 2}" y="${T + H + 3}" width="${Math.min(band, 44)}" height="18" rx="9" fill="var(--well)"/>`;
    out += column(mid - wide / 2, wide, y, item.parts, item.faint);
    if (item.above) out += `<text class="strong" x="${Math.min(mid, PW - 18)}" y="${y(total) - 6}" text-anchor="middle">${item.above}</text>`;
    if (shown.has(i)) out += `<text ${item.on ? 'class="strong"' : ""} x="${mid}" y="${T + H + 16}" text-anchor="${mid < 3 * item.label.length ? "start" : "middle"}" ${mid < 3 * item.label.length ? 'dx="-8"' : ""}>${item.label}</text>`;
  });
  if (usual) out += `<line x1="0" x2="${PW}" y1="${y(usual)}" y2="${y(usual)}" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="6 4"/>`;
  el.innerHTML = svg(W, T + H + 20, label, out);
  // A card that is a link opens its page wherever it is tapped
  if (el.closest("a")) return;
  const sel = el.querySelector(".sel");
  scrub(el, items.length, PW, {
    label, text: i => `${items[i].head}, ${items[i].text}`,
    show: i => { sel.setAttribute("x", i * band); sel.setAttribute("width", band); bubble(el, (i + .5) * band, items[i].head, items[i].text); },
    hide: () => { sel.setAttribute("width", 0); bubble(el); },
    tap: pick, open: pick,
  });
}
function table(id, head, rows) {
  const t = node("table"), tr = node("tr");
  tr.append(...head.map(h => node("th", h, null, { scope: "col" })));
  t.append(tr, ...rows.map(r => { const l = node("tr"); l.append(...r.map(c => node("td", c))); return l; }));
  fill(id, t);
  return t;
}

// ---------- The sheet: what is open in it is in the address, so that back closes it. Each page has its own route(). ----------
let cameFrom = null;
const isOpen = () => document.documentElement.classList.contains("open");
function openSheet(hash, stay) {
  if (!isOpen()) cameFrom = document.activeElement;
  history[stay || isOpen() || wideScreen.matches ? "replaceState" : "pushState"]({ sheet: true }, "", hash);
  route();
}
const forgetSheet = () => history.replaceState(null, "", location.pathname + location.search);
function closeSheet() {
  if (history.state?.sheet) history.back(); else { forgetSheet(); route(); }
}
// On a wide screen the sheet stands beside the charts
function placeSheet() {
  const slot = wideScreen.matches ? $("sheet-slot") : document.body;
  if ($("sheet").parentNode !== slot) slot.append($("sheet"));
}
// back gets the focus if what was tapped is gone
function showSheet(known, back) {
  const root = document.documentElement, sheet = known && !wideScreen.matches, was = isOpen();
  root.classList.toggle("open", sheet);
  $("page").inert = sheet;
  $("sheet").setAttribute("role", sheet ? "dialog" : "region");
  if (sheet) { $("sheet").setAttribute("aria-modal", "true"); if (!was) $("sheet").focus({ preventScroll: true }); } else { $("sheet").removeAttribute("aria-modal"); if (was) (cameFrom?.isConnected ? cameFrom : $(back)).focus({ preventScroll: true }); }
}
let from = null, dragged = false;
$("sheet-close").onclick = () => { if (!dragged) closeSheet(); };
$("sheet-close").onpointerdown = e => { from = e.clientY; dragged = false; e.target.setPointerCapture(e.pointerId); };
$("sheet-close").onpointermove = e => { if (from == null) return; const by = Math.max(0, e.clientY - from); dragged ||= by > 5; $("sheet").style.transition = "none"; $("sheet").style.transform = `translateY(${by}px)`; };
$("sheet-close").onpointerup = e => { const by = e.clientY - from; from = null; $("sheet").style.cssText = ""; if (by > 80) closeSheet(); };
$("shade").onclick = closeSheet;
addEventListener("keydown", e => { if (e.key === "Escape" && isOpen()) closeSheet(); });
addEventListener("popstate", () => route());

// ---------- When to draw again ----------
for (const input of $("cash").elements) {
  input.checked = input.value === (usd ? "usd" : "uyu");
  input.onchange = e => { e.stopPropagation(); usd = (localStorage.cash = e.target.value) === "usd"; drawAll(); };
}
$("cash").hidden = !RATE;
// Going back shows the page as it was left, which can be in the other money
addEventListener("pageshow", e => { if (e.persisted && RATE && usd !== (localStorage.cash === "usd")) location.reload(); });
dark.addEventListener("change", () => drawAll());
let width = innerWidth;
addEventListener("resize", () => { if (innerWidth !== width) { width = innerWidth; drawAll(); } });

// The browser may show an old copy, and the app on a phone stays open for days. So look for a newer page.
async function newest() {
  if (document.visibilityState !== "visible") return;
  const made = await fetch(location.pathname, { method: "HEAD", cache: "no-store" }).then(r => r.ok ? r.headers.get("last-modified") : null, () => null);
  if (made && new Date(made) > new Date(document.lastModified) && sessionStorage.made !== made) { sessionStorage.made = made; location.reload(); }
}
document.addEventListener("visibilitychange", newest);
newest();
