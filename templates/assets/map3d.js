/* Numbers by state or province: a 3D model of the country, a colour key, a slider and a ranked list.
   Every state is a solid block that stands as high as its number, from zero. Drag sideways to turn it, drag down until it faces the reader.
   Drawn with WebGL 2, labels on top with canvas 2D. A browser without WebGL 2 gets a flat map and a sentence that says so.
   Maps: MapSVG (CC BY 4.0) for India and Canada, US Census Bureau for the United States. India's map is older than 2019, so
   Ladakh is a round block. Small places are round blocks that stand in a hole of
   their neighbour, so a low one (Delhi) is never swallowed by a high one.  Numbers: window.STATES, written by scripts/pages.py. */
(function () {
  "use strict";
  const { $, el, clamp, lerp, tween, still, file } = window.IEM, D = window.STATES, K = window.IEM.draft.kit;
  /* ---------- the geography of each country, in units of its map file ----------
     codes: names in the file that differ from ours. small: places that also get a circle on the flat map (radius). extra: circles without
     a shape. pins: places that are a round block on the 3D map. cx, cy: the middle. x, y: half the size of the ground. up: height of one point.
     high: the tallest block that must fit. tolerance: 0 when the file is already simplified. */
  const MAPS = {
    IND: { file: "india.svg", view: "-6 -6 624 708", codes: { or: "OD", ct: "CG", ut: "UK", dn: "DD" }, small: { ch: 6, dd: 6, py: 7, ld: 7, dl: 6 }, at: { py: [250, 584], ld: [98, 618] }, extra: [["LA", 212, 62, 15]],
      pins: { CH: [181, 160], DD: [55, 391], PY: [250, 584], LD: [98, 618], LA: [212, 62], DL: [187, 211] }, cx: 306, cy: 352, x: 340, y: 374, reach: 372, up: 15, high: 9.2, tolerance: 0.45 },
    USA: { file: "usa.svg", view: "0 -2 702 446", codes: {}, small: { dc: 6, ri: 5, de: 5 }, at: {}, extra: [], pins: { DC: [596, 193], RI: [655, 134], DE: [618, 186] }, cx: 351, cy: 222, x: 374, y: 264, reach: 392, up: 20, high: 7, tolerance: 0 },
    CAN: { file: "canada.svg", view: "-6 -6 652 560", codes: {}, small: { pe: 7 }, at: {}, extra: [], pins: { PE: [560, 433] }, cx: 320, cy: 274, x: 340, y: 306, reach: 378, up: 30, high: 5, tolerance: 0 },
  };
  const MAP = MAPS[window.COUNTRY.code], CODE = MAP.codes, SMALL = MAP.small, T = D.text, put = (n) => n.toFixed(D.digits);
  const STATES = D.states.filter((s) => s[2] !== null).map((s) => ({ code: s[0], name: s[1], v: s[2] })).sort((a, b) => b.v - a.v), byCode = Object.fromEntries(STATES.map((s, k) => [s.code, Object.assign(s, { rank: k + 1 })]));
  const BINS = [...D.bins, Infinity], BINTEXT = BINS.map((b, k) => (k ? (b === Infinity ? `${BINS[k - 1]}% or more` : `${BINS[k - 1]}% to ${b}%`) : `Below ${b}%`));
  const NATION = D.nation;                                            // the national rate of the same month
  const bin = (v) => BINS.findIndex((b) => v < b);
  async function flat(box, o) {
    const src = new DOMParser().parseFromString(await (await fetch(file(MAP.file))).text(), "image/svg+xml");
    const svg = el("svg", { viewBox: MAP.view, role: "img", "aria-label": `${T.measure} in each ${T.place}, ${D.period}. Highest ${STATES[0].name} ${STATES[0].v}%, lowest ${STATES[STATES.length - 1].name} ${STATES[STATES.length - 1].v}%. The list next to the map has all numbers.` }, box);
    const shapes = {}, add = (code, e) => { e.setAttribute("class", "st"); if (!byCode[code]) { e.style.fill = "transparent"; return; } (shapes[code] = shapes[code] || []).push(e); e.dataset.code = code; };
    const land = el("g", {}, svg), dots = el("g", {}, svg);
    for (const p of src.querySelectorAll("path")) {
      const code = CODE[p.id] || p.id.toUpperCase(), e = el("path", { d: p.getAttribute("d") }, land); add(code, e);
      if (SMALL[p.id]) { const b = e.getBBox(); const c = MAP.at[p.id] || [b.x + b.width / 2, b.y + b.height / 2]; add(code, el("circle", { cx: c[0], cy: c[1], r: SMALL[p.id] }, dots)); }
    }
    MAP.extra.forEach(([code, cx, cy, r]) => add(code, el("circle", { cx, cy, r }, dots)));   // India's map is older than Ladakh's split from Jammu and Kashmir in 2019
    let floor = 0, picked = null;
    const paint = (code) => shapes[code].forEach((e) => { const s = byCode[code], off = s.v < floor; e.style.fill = off ? o.off : o.ramp[bin(s.v)]; e.classList.toggle("is-off", off); });
    const order = STATES.slice().reverse();
    order.forEach((s) => shapes[s.code].forEach((e) => { e.style.fill = o.off; }));
    const api = {
      states: STATES,
      reveal() { order.forEach((s, k) => { if (still.matches) paint(s.code); else setTimeout(() => paint(s.code), 60 + k * 28); }); },
      floor(x) { floor = x; STATES.forEach((s) => paint(s.code)); return STATES.filter((s) => s.v >= x).length; },
      pick(code) {
        if (picked) shapes[picked].forEach((e) => e.classList.remove("is-on")); picked = code;
        shapes[code].forEach((e) => { e.classList.add("is-on"); e.parentNode.appendChild(e); }); if (o.onPick) o.onPick(byCode[code]);
      },
    };
    svg.addEventListener("pointermove", (e) => { const c = e.target.dataset && e.target.dataset.code; if (c && c !== picked && e.pointerType === "mouse") api.pick(c); });
    svg.addEventListener("click", (e) => { const c = e.target.dataset && e.target.dataset.code; if (c) api.pick(c); });
    return api;
  }
  /* The corner points of each state, for designs that build their own model of the map. */
  const PIN = MAP.pins;
  async function corners(tolerance) {
    const src = new DOMParser().parseFromString(await (await fetch(file(MAP.file))).text(), "image/svg+xml"), out = {};
    const far = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) || 1e-9; return Math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-9 ? Math.hypot(p[0] - a[0], p[1] - a[1]) : Math.abs(dy * p[0] - dx * p[1] + b[0] * a[1] - b[1] * a[0]) / l; };
    const thin = (pts) => { if (pts.length < 4) return pts; const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1; const todo = [[0, pts.length - 1]]; while (todo.length) { const [a, b] = todo.pop(); let m = 0, at = -1; for (let i = a + 1; i < b; i++) { const d = far(pts[i], pts[a], pts[b]); if (d > m) { m = d; at = i; } } if (m > tolerance) { keep[at] = 1; todo.push([a, at], [at, b]); } } return pts.filter((_, i) => keep[i]); };
    for (const e of src.querySelectorAll("path")) {
      const code = CODE[e.id] || e.id.toUpperCase(), rings = [], t = e.getAttribute("d").match(/[mMlLzZ]|-?\d*\.?\d+(?:e-?\d+)?/g); let x = 0, y = 0, sx = 0, sy = 0, cmd = "", ring = null;
      for (let i = 0; i < t.length;) {
        if (/[a-z]/i.test(t[i]) && t[i].length === 1) { cmd = t[i++]; if (/z/i.test(cmd)) { if (ring) rings.push(ring); ring = null; x = sx; y = sy; } continue; }
        const nx = +t[i++], ny = +t[i++]; if (/[ml]/.test(cmd)) { x += nx; y += ny; } else { x = nx; y = ny; }
        if (/m/i.test(cmd)) { if (ring) rings.push(ring); ring = [[x, y]]; sx = x; sy = y; cmd = cmd === "m" ? "l" : "L"; } else ring.push([x, y]);
      }
      if (ring) rings.push(ring);
      const area = (r) => Math.abs(r.reduce((s, p, i) => { const q = r[(i + 1) % r.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2; const big = rings.map((r) => [area(r), r]).sort((a, b) => b[0] - a[0]);
      (out[code] = out[code] || []).push(...big.filter(([a], i) => a > 14 || (!i && !PIN[code])).map(([, r]) => { if (!tolerance) return r; const half = Math.floor(r.length / 2); return thin(r.slice(0, half + 1)).concat(thin(r.slice(half)).slice(1)); }));
    }
    for (const code in PIN) { const [cx, cy] = PIN[code]; (out[code] = out[code] || []).push(Array.from({ length: 14 }, (_, i) => [cx + 8 * Math.cos((i / 14) * 2 * Math.PI), cy + 8 * Math.sin((i / 14) * 2 * Math.PI)])); }
    return out;
  }
  const [LEAST, MOST] = D.range;
  /* Fills a States view: map, colour key, slider and ranked list. */
  async function statesView(root, o) {
    const map = await (o.make || flat)($("[data-map]", root), Object.assign({ onPick }, o)), paintKey = o.swatch || ((k) => o.ramp[k]), rows = {}, list = $("[data-list]", root), key = $("[data-key]", root);
    BINTEXT.forEach((t, k) => { const s = el("span", {}, key); el("i", { style: `background:${paintKey(k)}` }, s); s.append(t); });
    const top = STATES[0].v;
    STATES.forEach((s) => {
      const b = el("button", { type: "button", "class": "row" }, el("li", {}, list)); el("span", { "class": "n" }, b, s.name);
      el("i", { "class": "bar", style: `--w:${Math.max(s.v / top, 0) * 100}%;--c:${o.bar || o.ramp[bin(s.v)]}` }, b); el("b", {}, b, put(s.v) + "%");
      b.addEventListener("click", () => map.pick(s.code)); b.addEventListener("focus", () => map.pick(s.code)); rows[s.code] = b;
    });
    function onPick(s) {
      const d = +(s.v - NATION).toFixed(D.digits); $("[data-name]", root).textContent = s.name; $("[data-value]", root).textContent = put(s.v) + "%";
      $("[data-note]", root).textContent = `Rank ${s.rank} of ${STATES.length}, ${!d ? "the same as" : put(Math.abs(d)) + (d > 0 ? " points above" : " points below")} ${T.nation} ${put(NATION)}%. ${T.example ? T.example.replace("{}", Math.round(T.amount * (1 + s.v / 100)).toLocaleString(window.COUNTRY.money.locale)) : ""}`;
      Object.entries(rows).forEach(([c, b]) => b.setAttribute("aria-pressed", String(c === s.code)));
      if (o.also) o.also(s);
      const r = rows[s.code], l = list; if (l.scrollHeight > l.clientHeight) l.scrollTo({ top: r.offsetTop - l.clientHeight / 2, behavior: still.matches ? "auto" : "smooth" });
    }
    const slide = $("[data-floor]", root);
    const floor = () => { const x = +slide.value, n = map.floor(x); slide.style.setProperty("--done", ((x - LEAST) / (MOST - LEAST)) * 100 + "%"); $("[data-count]", root).textContent = x <= LEAST ? `All ${STATES.length}. ${T.hint}` : `${n} of ${STATES.length} at ${x.toFixed(1)}% or more`; STATES.forEach((s) => rows[s.code].classList.toggle("is-off", s.v < x)); };
    slide.min = LEAST; slide.max = MOST; slide.step = 0.1; slide.value = LEAST; slide.addEventListener("input", floor); floor();
    let shown = false;
    return { show() { if (!shown) { shown = true; map.reveal(); map.pick(STATES[0].code); } } };
  }


  /* ---------- the 3D model ---------- */
  const { cx: CX, cy: CY, up: UP, reach: REACH, high: HIGH } = MAP, FAR = 2600, HOLE = 9.4, LOW = 10, FACE = 90, REST = 46, PINS = Object.keys(PIN), PLANE = STATES.length, GROUND = PLANE + 1, TONES = [0.1, 0.24, 0.42, 0.66, 0.96];

  const POSE = `uniform vec4 uTurn; uniform vec4 uFit; uniform vec4 uS[${STATES.length + 2}]; uniform float uUp;
vec4 pose(vec2 m, float z) { vec2 q = vec2(uTurn.x * m.x - uTurn.y * m.y, uTurn.y * m.x + uTurn.x * m.y); float up = q.y * uTurn.z + z * uTurn.w, near = z * uTurn.z - q.y * uTurn.w, v = uFit.z - near, n = uFit.z - 900.0, f = uFit.z + 900.0; return vec4(q.x * uFit.x * uFit.z, up * uFit.y * uFit.z + uFit.w * v, ((f + n) * v - 2.0 * f * n) / (f - n), v); }`;
  const WELL = `uniform vec2 uPin[${PINS.length}]; void well(vec2 m) { for (int i = 0; i < ${PINS.length}; i++) if (distance(m, uPin[i]) < ${HOLE.toFixed(1)}) discard; }`;
  const SOLID = [`#version 300 es
precision highp float; layout(location=0) in vec4 a; layout(location=1) in vec4 b; ${POSE}
out vec2 vMap; out float vH; flat out vec4 vS; flat out vec3 vN; flat out float vPin; flat out float vId;
void main() { int id = int(a.w + 0.5); vS = uS[id]; vId = a.w; vMap = a.xy; vH = a.z * vS.x; vPin = b.w; vN = vec3(uTurn.x * b.x - uTurn.y * b.y, uTurn.y * b.x + uTurn.x * b.y, b.z); gl_Position = pose(a.xy, vH * uUp); }`,
  `#version 300 es
precision highp float; in vec2 vMap; in float vH; flat in vec4 vS; flat in vec3 vN; flat in float vPin; flat in float vId; uniform vec3 uPaper, uInk, uWall; uniform int uPick; ${WELL} out vec4 o;
void main() { if (vPin < 0.5) well(vMap); if (uPick == 1) { o = vec4((vId + 1.0) / 255.0, 0.0, 0.0, 1.0); return; }
  if (vN.z > 0.5) { o = vec4(mix(uPaper, uInk, mix(0.04, vS.y, clamp(vS.z, 0.0, 1.0))), 1.0); return; }
  float lit = clamp(0.5 - 0.5 * vN.x, 0.0, 1.0), w = fwidth(vH), d = abs(fract(vH + 0.5) - 0.5) / max(w, 1e-5), ring = (1.0 - smoothstep(0.35, 1.1, d)) * step(0.5, vH) * (1.0 - smoothstep(0.22, 0.42, w));
  o = vec4(mix(mix(uWall, uInk, 0.03 + 0.2 * lit), uInk, 0.42 * ring), 1.0); }`];
  const LINE = [`#version 300 es
precision highp float; layout(location=0) in vec4 a; layout(location=1) in vec4 b; ${POSE} uniform vec2 uPx; uniform float uWide;
out vec2 vMap; flat out vec4 vS; flat out float vPin;
void main() { int id = int(b.x + 0.5); vS = uS[id]; vPin = b.w; float z = vS.x * uUp; vec4 p = pose(a.xy, z), q = pose(a.zw, z); vec2 s = p.xy / p.w / uPx, t = q.xy / q.w / uPx, d = t - s; float l = max(length(d), 1e-4); d /= l; vMap = b.y < 0.5 ? a.xy : a.zw; vec4 e = b.y < 0.5 ? p : q; float w = uWide * (1.0 + 1.5 * vS.w); vec2 off = vec2(-d.y, d.x) * b.z * w * 0.5 + d * (b.y < 0.5 ? -1.0 : 1.0) * w * 0.35; e.xy += off * uPx * e.w; e.z -= 0.0012 * e.w; gl_Position = e; }`,
  `#version 300 es
precision highp float; in vec2 vMap; flat in vec4 vS; flat in float vPin; uniform vec3 uPaper, uInk; uniform float uAlpha; ${WELL} out vec4 o;
void main() { if (vPin < 0.5) well(vMap); vec3 c = uInk; float k = 0.55 + 0.45 * vS.z; if (uAlpha > 0.0) { o = vec4(c * uAlpha, uAlpha); return; } if (vS.w > 0.5) k = 1.0; else if (vS.y > 0.6 && vS.z > 0.5) { c = uPaper; } else k *= 0.95; o = vec4(c * k, k); }`];

  const area = (r) => r.reduce((s, p, i) => { const q = r[(i + 1) % r.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0) / 2;
  const inside = (r, x, y) => { let yes = false; for (let a = 0, z = r.length - 1; a < r.length; z = a++) if ((r[a][1] > y) !== (r[z][1] > y) && x < ((r[z][0] - r[a][0]) * (y - r[a][1])) / (r[z][1] - r[a][1]) + r[a][0]) yes = !yes; return yes; };
  const toEdge = (r, x, y) => { let m = 1e9; for (let i = 0; i < r.length; i++) { const p = r[i], q = r[(i + 1) % r.length], dx = q[0] - p[0], dy = q[1] - p[1], t = clamp(((x - p[0]) * dx + (y - p[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1); m = Math.min(m, Math.hypot(x - p[0] - t * dx, y - p[1] - t * dy)); } return m; };
  /* the place in a state that is farthest from its border: the label points there */
  const heart = (r) => { const xs = r.map((p) => p[0]), ys = r.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys); let best = [-1, r[0][0], r[0][1]]; for (let i = 1; i < 16; i++) for (let j = 1; j < 16; j++) { const x = lerp(x0, x1, i / 16), y = lerp(y0, y1, j / 16); if (inside(r, x, y)) { const d = toEdge(r, x, y); if (d > best[0]) best = [d, x, y]; } } return [best[1], best[2]]; };

  /* From the corner points to triangles. The map has south at the bottom, the model has north as +y. */
  function build(shapes) {
    const solid = [], rim = [], grid = [], lid = [], hearts = {}, pins = [], land = [];
    const quad = (out, a, b, id, pin) => { const v = [[0, -1], [0, 1], [1, 1], [0, -1], [1, 1], [1, -1]]; v.forEach(([t, s]) => out.push(a[0], a[1], b[0], b[1], id, t, s, pin)); };
    STATES.forEach((s, id) => {
      const mine = shapes[s.code]; if (!mine || !mine.length) throw new Error("The map has no shape for " + s.name);
      mine.forEach((ring, n) => {
        const pin = PINS.includes(s.code) && n === mine.length - 1; let r = ring.map((p) => [p[0] - CX, CY - p[1]]);
        if (pin) { const c = r.reduce((q, p) => [q[0] + p[0] / r.length, q[1] + p[1] / r.length], [0, 0]); pins.push(c); r = Array.from({ length: 36 }, (_, i) => [c[0] + 8 * Math.cos((i / 18) * Math.PI), c[1] + 8 * Math.sin((i / 18) * Math.PI)]); hearts[s.code] = c; }
        r = r.filter((p, i) => { const q = r[(i + 1) % r.length]; return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-3; }); if (r.length < 3) return; if (area(r) < 0) r.reverse(); if (!n && !hearts[s.code]) hearts[s.code] = heart(r); if (!pin) land.push([id, r]);
        window.earcut(r.flat()).forEach((i) => solid.push(r[i][0], r[i][1], 1, id, 0, 0, 1, +pin));
        r.forEach((a, i) => { const b = r[(i + 1) % r.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = (b[1] - a[1]) / l, ny = (a[0] - b[0]) / l; [[a, 0], [b, 0], [b, 1], [a, 0], [b, 1], [a, 1]].forEach(([p, t]) => solid.push(p[0], p[1], t, id, nx, ny, 0, +pin)); quad(rim, a, b, id, +pin); });
      });
    });
    pins.forEach(([x, y]) => { for (let i = 0; i < 48; i++) { const p = [i, i + 1].map((k) => [x + HOLE * Math.cos((k / 24) * Math.PI), y + HOLE * Math.sin((k / 24) * Math.PI)]), m = [(p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2], host = land.find(([, r]) => inside(r, m[0], m[1])); if (!host) continue; const nx = (x - m[0]) / HOLE, ny = (y - m[1]) / HOLE; [[p[0], 0], [p[1], 0], [p[1], 1], [p[0], 0], [p[1], 1], [p[0], 1]].forEach(([q, t]) => solid.push(q[0], q[1], t, host[0], nx, ny, 0, 1)); quad(rim, p[0], p[1], host[0], 1); } });
    const { x: X, y: Y } = MAP, S = 68; for (let t = -Math.floor(X / S) * S; t <= X; t += S) quad(grid, [t, -Y], [t, Y], GROUND, 1); for (let t = -Math.floor(Y / S) * S; t <= Y; t += S) quad(grid, [-X, t], [X, t], GROUND, 1);
    const box = [[-X, -Y], [X, -Y], [X, Y], [-X, Y]]; box.forEach((a, i) => quad(lid, a, box[(i + 1) % 4], PLANE, 1)); const plane = []; [0, 1, 2, 0, 2, 3].forEach((i) => plane.push(box[i][0], box[i][1], 1, PLANE, 0, 0, 1, 1));
    while (pins.length < PINS.length) pins.push([1e6, 1e6]);
    return { solid, rim, grid, lid, plane, hearts, pins, X, Y };
  }

  /* The WebGL part. Returns null when the browser has no WebGL 2, and throws when a program does not compile. */
  function engine(mesh) {
    const cv = document.createElement("canvas"), gl = cv.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true }); if (!gl) return null;
    let solid, line, parts, at, pickBox, lost = false;
    const make = (src) => { const p = gl.createProgram(); src.forEach((s, i) => { const h = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error("3D model: " + gl.getShaderInfoLog(h)); gl.attachShader(p, h); }); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("3D model: " + gl.getProgramInfoLog(p)); const loc = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; loc[n.replace("[0]", "")] = gl.getUniformLocation(p, n); } return { p, loc }; };
    function start() {
      solid = make(SOLID); line = make(LINE); at = {}; const all = []; let n = 0; for (const k of ["solid", "plane", "grid", "rim", "lid"]) { at[k] = [n, mesh[k].length / 8]; n += mesh[k].length / 8; for (const x of mesh[k]) all.push(x); }
      parts = gl.createVertexArray(); gl.bindVertexArray(parts); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(all), gl.STATIC_DRAW); [0, 1].forEach((i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 32, i * 16); });
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); pickBox = null;
    }
    start(); cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); lost = true; }); cv.addEventListener("webglcontextrestored", () => { start(); lost = false; api.onBack(); });
    const set = (g, f) => { gl.useProgram(g.p); const l = g.loc; gl.uniform4f(l.uTurn, Math.cos(f.yaw), Math.sin(f.yaw), Math.sin(f.tilt), Math.cos(f.tilt)); gl.uniform4f(l.uFit, (2 * f.s) / f.w, (2 * f.s) / f.h, FAR, 1 - (2 * f.oy) / f.h); gl.uniform4fv(l.uS, f.states); gl.uniform1f(l.uUp, UP); gl.uniform2fv(l.uPin, mesh.pins.flat()); if (l.uPaper) gl.uniform3fv(l.uPaper, f.paper); gl.uniform3fv(l.uInk, f.ink); if (l.uWall) gl.uniform3fv(l.uWall, f.wall); };
    const draw = (k) => gl.drawArrays(gl.TRIANGLES, at[k][0], at[k][1]);
    const api = {
      cv, onBack() {}, get lost() { return lost; },
      paint(f, k) {
        if (lost) return; const W = Math.round(f.w * k), H = Math.round(f.h * k); if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; } gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.disable(gl.SCISSOR_TEST); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.bindVertexArray(parts);
        const pen = (name, wide, alpha) => { gl.uniform1f(line.loc.uWide, wide); gl.uniform1f(line.loc.uAlpha, alpha); draw(name); };
        gl.enable(gl.BLEND); gl.depthMask(false); set(line, f); gl.uniform2f(line.loc.uPx, 2 / f.w, 2 / f.h); pen("grid", 1, 0.2);
        gl.disable(gl.BLEND); gl.depthMask(true); set(solid, f); gl.uniform1i(solid.loc.uPick, 0); draw("solid");
        gl.enable(gl.BLEND); gl.useProgram(line.p); pen("rim", 1.15, 0);
        if (f.floor > LEAST) { gl.depthMask(false); set(solid, f); gl.uniform3fv(solid.loc.uPaper, f.ink); gl.enable(gl.BLEND); gl.blendColor(0, 0, 0, 0.14); gl.blendFunc(gl.CONSTANT_ALPHA, gl.ONE_MINUS_CONSTANT_ALPHA); draw("plane"); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); set(line, f); gl.uniform2f(line.loc.uPx, 2 / f.w, 2 / f.h); pen("lid", 1.4, 0.95); gl.depthMask(true); }
      },
      /* which state is under the pointer: draws the blocks once more with their number as colour and reads one pixel */
      hit(f, x, y) {
        if (lost) return -1; const W = Math.round(f.w), H = Math.round(f.h); if (!pickBox || pickBox.W !== W || pickBox.H !== H) { if (pickBox) { gl.deleteFramebuffer(pickBox.f); gl.deleteRenderbuffer(pickBox.c); gl.deleteRenderbuffer(pickBox.d); } const b = { W, H, f: gl.createFramebuffer(), c: gl.createRenderbuffer(), d: gl.createRenderbuffer() }; gl.bindFramebuffer(gl.FRAMEBUFFER, b.f); gl.bindRenderbuffer(gl.RENDERBUFFER, b.c); gl.renderbufferStorage(gl.RENDERBUFFER, gl.RGBA8, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, b.c); gl.bindRenderbuffer(gl.RENDERBUFFER, b.d); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, b.d); pickBox = b; }
        const px = Math.round(x), py = Math.round(H - y), out = new Uint8Array(4); gl.bindFramebuffer(gl.FRAMEBUFFER, pickBox.f); gl.viewport(0, 0, W, H); gl.enable(gl.SCISSOR_TEST); gl.scissor(px, py, 1, 1); gl.disable(gl.BLEND); gl.depthMask(true); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.bindVertexArray(parts); set(solid, f); gl.uniform1i(solid.loc.uPick, 1); draw("solid"); gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out); gl.disable(gl.SCISSOR_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, null); return out[0] - 1;
      },
    };
    return api;
  }

  async function model(box, o) {
    const mesh = build(await corners(MAP.tolerance)), gl = engine(mesh);
    if (!gl) { el("p", { "class": "no3d" }, box, "This browser cannot draw in 3D (WebGL 2 is off). Here is the flat map."); return flat(box, o); }
    const stand = el("div", { "class": "stand" }, box), canvas = el("canvas", { tabindex: "0", role: "img", "aria-label": `3D model of ${T.country}. Each ${T.place} stands as high as its ${T.measure.toLowerCase()}. The left and right arrow keys turn it, the down arrow key tilts it until it faces you, the up arrow key lays it down. The list next to it has all numbers.` }, box);
    const lab = el("label", {}, stand, "Tilt"), range = el("input", { type: "range", min: LOW, max: FACE, step: 1, "aria-label": "Tilt of the map in degrees. 90 faces you." }, lab), deg = el("output", {}, lab), face = el("button", { type: "button", "class": "chip" }, stand), turnB = el("button", { type: "button", "class": "chip" }, stand);
    const RAD = Math.PI / 180, st = STATES.map((s, id) => ({ s, id, up: 0, want: 0 })), index = Object.fromEntries(st.map((x) => [x.s.code, x])), data = new Float32Array((STATES.length + 2) * 4);
    let yaw = 0, tilt = still.matches ? REST : FACE, spin = !still.matches, clock = 0, aim = null, on = null, floor = 0, dirty = true, last = 0, grab = null, frame = null, hover = null;
    const say = () => { turnB.textContent = spin ? "Stop turning" : "Turn the model"; const t = Math.round(tilt); range.value = t; range.style.setProperty("--done", ((t - LOW) / (FACE - LOW)) * 100 + "%"); deg.textContent = t + "°"; face.textContent = (aim ? aim.tilt : tilt) > 84 ? "Tilt it back" : "Face the map to me"; };
    const hold = () => { if (spin) spin = false; aim = null; };
    turnB.addEventListener("click", () => { spin = !spin; aim = null; say(); });
    face.addEventListener("click", () => { const flat = (aim ? aim.tilt : tilt) > 84; spin = false; const near = Math.round(yaw / (2 * Math.PI)) * 2 * Math.PI; aim = flat ? { yaw: near - 0.3, tilt: REST } : { yaw: near, tilt: FACE }; say(); });
    range.addEventListener("input", () => { hold(); tilt = +range.value; dirty = true; say(); });

    function view(w, h) {
      const t = tilt * RAD, near = 1 + (REACH * Math.cos(t)) / FAR, s = Math.min((w - 40) / (2 * REACH * near), (h - 72) / ((2 * REACH * Math.sin(t) + HIGH * UP * Math.cos(t)) * near)), P = K.colours();
      st.forEach((q) => { data.set([Math.max(q.s.v, 0) * q.up, TONES[bin(q.s.v)], q.up, on === q.s.code ? 1 : 0], q.id * 4); }); data.set([floor, 0, 1, 0], PLANE * 4); data.set([0, 0, 1, 0], GROUND * 4);
      return { w, h, yaw, tilt: t, s, oy: h / 2 + 8 + (HIGH * UP * Math.cos(t) * s) / 2, floor, states: data, paper: P.paper.map((x) => x / 255), ink: P.ink.map((x) => x / 255), wall: P.wall.map((x) => x / 255) };
    }
    const spot = (f, m, z) => { const c = Math.cos(f.yaw), n = Math.sin(f.yaw), x = c * m[0] - n * m[1], y = n * m[0] + c * m[1], up = y * Math.sin(f.tilt) + z * Math.cos(f.tilt), v = (FAR - z * Math.sin(f.tilt) + y * Math.cos(f.tilt)) / FAR; return [f.w / 2 + (x * f.s) / v, f.oy - (up * f.s) / v]; };
    function draw() {
      const { g, w, h, k } = K.sheet(canvas); if (!w) return; const f = (frame = view(w, h)); gl.paint(f, k); g.drawImage(gl.cv, 0, 0, w, h);
      const n = spot(f, [0, mesh.Y + 20], 0); K.text(g, "N", n[0], n[1] + 5, { mono: 1, align: "center", o: 0.85 });
      if (floor > LEAST) { const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => spot(f, [a * mesh.X, b * mesh.Y], floor * UP)), r = c.sort((a, b) => b[0] - a[0])[0]; K.text(g, floor.toFixed(1) + "%", clamp(r[0] - 8, 60, w - 14), clamp(r[1] - 10, 22, h - 10), { mono: 1, align: "right", clear: 1 }); }
      if (on) { const q = index[on], p = spot(f, mesh.hearts[on], Math.max(q.s.v, 0) * UP * q.up), name = q.s.name, wide = (g.font = `500 14px ${K.SANS}`, Math.max(g.measureText(name).width, 60) + 24), y = Math.max(56, p[1] - 78), x = clamp(p[0] + 44, wide / 2 + 14, w - wide / 2 - 14); K.line(g, p[0], p[1], x, y, 1, 1.4); g.fillStyle = K.white(1); g.strokeStyle = K.tone(0); g.lineWidth = 1.5; g.beginPath(); g.arc(p[0], p[1], 4.5, 0, 7); g.fill(); g.stroke(); g.fillStyle = K.tone(0); g.fillRect(x - wide / 2, y - 44, wide, 44); g.strokeStyle = K.white(1); g.lineWidth = 1.4; g.strokeRect(x - wide / 2, y - 44, wide, 44); K.text(g, name, x, y - 26, { align: "center" }); K.text(g, put(q.s.v) + "%", x, y - 8, { mono: 1, align: "center", size: 15 }); }
    }
    const pick = (code) => { on = code; hover = null; dirty = true; o.onPick(byCode[code]); };
    function loop(now) {
      requestAnimationFrame(loop); const dt = clamp((now - last) / 1000 || 0, 0, 0.05); last = now; if (!canvas.clientWidth) return; let move = false;
      st.forEach((q) => { if (Math.abs(q.want - q.up) > 0.002) { q.up = still.matches ? q.want : q.up + (q.want - q.up) * Math.min(1, dt * 6); move = true; } else if (q.up !== q.want) { q.up = q.want; move = true; } });
      if (aim) { const r = still.matches ? 1 : Math.min(1, dt * 4.5); yaw += (aim.yaw - yaw) * r; tilt += (aim.tilt - tilt) * r; if (Math.abs(aim.tilt - tilt) < 0.15 && Math.abs(aim.yaw - yaw) < 0.004) { yaw = aim.yaw; tilt = aim.tilt; aim = null; } say(); move = true; }
      else if (spin && !grab) { clock += dt; yaw += Math.cos(clock * 0.25) * 0.09 * dt; move = true; }
      if (hover && !grab && frame) { const id = gl.hit(frame, hover[0], hover[1]), c = id >= 0 && id < STATES.length ? st[id].s.code : null; hover = null; if (c && c !== on) pick(c); }
      if (move || dirty) { dirty = false; draw(); }
    }
    say(); requestAnimationFrame(loop); new ResizeObserver(() => { dirty = true; }).observe(canvas); gl.onBack = () => { dirty = true; };
    const where = (e) => { const b = canvas.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    canvas.addEventListener("pointerdown", (e) => { grab = [e.clientX, e.clientY, yaw, tilt, 0]; aim = null; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => { if (!grab) { if (e.pointerType === "mouse") hover = where(e); return; } const dx = e.clientX - grab[0], dy = e.clientY - grab[1]; grab[4] = Math.max(grab[4], Math.hypot(dx, dy)); if (grab[4] <= 4) return; hold(); yaw = grab[2] + dx * 0.008; tilt = clamp(grab[3] + dy * 0.3, LOW, FACE); dirty = true; say(); });
    canvas.addEventListener("pointerup", (e) => { if (grab && grab[4] <= 4 && frame) { const id = gl.hit(frame, ...where(e)); if (id >= 0 && id < STATES.length) pick(st[id].s.code); } grab = null; }); canvas.addEventListener("pointercancel", () => { grab = null; });
    canvas.addEventListener("keydown", (e) => { const s = { ArrowLeft: [-0.18, 0], ArrowRight: [0.18, 0], ArrowDown: [0, 8], ArrowUp: [0, -8] }[e.key]; if (s) { e.preventDefault(); hold(); yaw += s[0]; tilt = clamp(tilt + s[1], LOW, FACE); dirty = true; say(); } });
    return {
      pick, get yaw() { return yaw; }, get tilt() { return tilt; },
      /* it opens as a flat map that faces the reader, then leans back while the states grow */
      reveal() { STATES.slice().reverse().forEach((s, k) => setTimeout(() => { if (s.v >= floor) index[s.code].want = 1; }, still.matches ? 0 : 350 + k * 26)); if (!still.matches) setTimeout(() => { if (!grab) { aim = { yaw: -0.3, tilt: REST }; say(); } }, 350); else yaw = -0.3; },
      floor(x) { floor = x; st.forEach((q) => { q.want = q.s.v >= x ? 1 : 0; }); dirty = true; return st.filter((q) => q.s.v >= x).length; },
    };
  }
  TONES.forEach((t, k) => document.documentElement.style.setProperty(`--top-${k + 1}`, K.tone(t)));
  statesView($("#states"), { make: model, ramp: TONES.map((_, k) => `var(--top-${k + 1})`), bar: "var(--ink)" }).then((v) => v.show());
})();
