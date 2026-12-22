/* Drafting instruments: the drawing kit, the pen plotter, the strip recorder and the time player.
   Used by the time machine; the 3D map (map3d.js) uses the drawing kit.
   Numbers come from the page. A month without an official number says so; nothing is filled in. */
(function () {
  "use strict";
  const { $, $$, el, tween, clamp, lerp, still } = window.IEM, css = getComputedStyle(document.documentElement), c = (n) => css.getPropertyValue("--" + n).trim();
  const MONO = '"IBM Plex Mono", monospace', SANS = '"IBM Plex Sans", Arial, sans-serif';
  const one = document.createElement("canvas"); one.width = one.height = 1; const og = one.getContext("2d", { willReadFrequently: true });
  const px = (s) => { og.clearRect(0, 0, 1, 1); og.fillStyle = s; og.fillRect(0, 0, 1, 1); return [...og.getImageData(0, 0, 1, 1).data].slice(0, 3); }, tone = (t, from) => `rgb(${(from || P).map((x, i) => Math.round(lerp(x, W[i], t))).join(",")})`, white = (o) => `rgba(${W.join(",")},${o})`;
  let P, P3, W; const read = () => { P = px(c("paper")); P3 = px(c("paper-3")); W = px(c("ink")); }; read();
  function sheet(canvas) { const g = canvas.getContext("2d"), w = canvas.clientWidth, h = canvas.clientHeight, k = Math.min(2, devicePixelRatio || 1); if (canvas.width !== Math.round(w * k) || canvas.height !== Math.round(h * k)) { canvas.width = Math.round(w * k); canvas.height = Math.round(h * k); } g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h); return { g, w, h, k }; }
  const line = (g, a, b, x, y, o, lw) => { g.strokeStyle = white(o); g.lineWidth = lw || 1; g.beginPath(); g.moveTo(a, b); g.lineTo(x, y); g.stroke(); };
  const text = (g, s, x, y, o) => { o = o || {}; g.font = `500 ${o.size || 14}px ${o.mono ? MONO : SANS}`; g.textAlign = o.align || "left"; g.textBaseline = "alphabetic"; const w = g.measureText(s).width; if (o.clear) { g.fillStyle = tone(0); g.fillRect(x - (o.align === "right" ? w : o.align === "center" ? w / 2 : 0) - 4, y - (o.size || 14), w + 8, (o.size || 14) + 5); } g.fillStyle = white(o.o === undefined ? 1 : o.o); g.fillText(s, x, y); };
  /* a dimension string: a line with a 45 degree tick at each end and its value */
  function dim(g, x1, y1, x2, y2, label, side) { line(g, x1, y1, x2, y2, 0.9); [[x1, y1], [x2, y2]].forEach(([x, y]) => line(g, x - 5, y + 5, x + 5, y - 5, 1, 1.4)); if (x1 === x2) text(g, label, x1 + (side || 8), (y1 + y2) / 2 + 5, { mono: 1, clear: 1, align: side < 0 ? "right" : "left" }); else text(g, label, (x1 + x2) / 2, y1 - 9, { mono: 1, clear: 1, align: "center" }); }


  /* ---------- the months: every monthly number since the first year of the country, in one row per series ---------- */
  let D = null, N = 0, STORIES = [];
  function timeline(series, events) {
    const by = Object.fromEntries(series.map((s) => [s.key, s])); by.iip = by.iip || by[window.COUNTRY.output]; for (const k of ["cpi", "gdp", "iip", "exports", "oecd_cli"]) if (!by[k]) throw new Error("the time machine needs the series " + k);
    const months = [], last = by.cpi.points[by.cpi.points.length - 1][0].slice(0, 7); for (let y = window.COUNTRY.first, m = 1; ; m === 12 ? (y++, m = 1) : m++) { const x = `${y}-${String(m).padStart(2, "0")}`; months.push(x); if (x >= last) break; }
    const rows = {}; for (const k in by) { const seen = {}; by[k].points.forEach(([d, v]) => { const y = +d.slice(0, 4), m = +d.slice(5, 7); for (let b = 0; b < (k === "gdp" ? 3 : 1); b++) if (m - b > 0) seen[`${y}-${String(m - b).padStart(2, "0")}`] = v; }); rows[k] = months.map((x) => (seen[x] === undefined ? null : seen[x])); }
    D = { months, series: rows }; N = months.length - 1; STORIES = events.map((e) => Object.assign({}, e, { chip: e.name, i: months.indexOf(e.month) })).filter((e) => e.i >= 0);
    return { months, N, STORIES };
  }
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const month = (i, long) => { const [y, m] = D.months[i].split("-"); return (long ? LONG : MON)[m - 1] + " " + y; };
  const INFO = {
    cpi: [window.COUNTRY.cpi, (v) => v.toFixed(window.COUNTRY.cpiDigits) + "%"], gdp: ["GDP growth", (v) => v.toFixed(1) + "%"], iip: ["Factory output", (v) => sign(v, 1) + "%"],
    exports: ["Goods exports", (v) => sign(v, 1) + "%"], oecd_cli: ["Leading index", (v) => v.toFixed(2)], vehicles: ["Car sales", (v) => sign(v, 1) + "%"],
    rail_freight: ["Railway freight", (v) => sign(v, 1) + "%"], usd_inr: ["Rupees per dollar", (v) => v.toFixed(2)], share_index: ["Share prices (2015 = 100)", (v) => v.toFixed(0)],
    repo_rate: ["RBI repo rate", (v) => v.toFixed(2) + "%"], wpi: ["Wholesale inflation", (v) => v.toFixed(2) + "%"],
  };
  function sign(v, d) { return (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d); }
  /* The saved number of a month. At the last month, the newest number there is, with its own month. */
  function at(key, i) {
    const s = D.series[key]; let j = i;
    if (i >= N) { j = N; while (j > N - 6 && s[j] === null) j--; }
    const v = s[j];
    if (v === null || v === undefined) return null;
    const q = Math.floor((j % 12) / 3) * 3;                               // GDP belongs to a quarter, not to one month
    return { v, i: j, text: INFO[key][1](v).replace("-", "\u2212"), when: key === "gdp" ? `${MON[q]} to ${MON[q + 2]} ${D.months[j].slice(0, 4)}` : month(j) };
  }
  /* A value between two months, only for smooth movement. It is never printed. */
  function flow(key, t) {
    const s = D.series[key], i = Math.floor(t), a = s[i], b = s[Math.min(N, i + 1)];
    if (t >= N - 3 && (a === null || b === null)) { const x = at(key, N); return x ? x.v : null; }
    if (a === null) return null;
    return b === null ? a : lerp(a, b, t - i);
  }
  function phase(i) {
    const s = D.series.oecd_cli, v = s[i], b = i ? s[i - 1] : null;
    if (v === null || b === null) return null;
    return v >= 100 ? (v > b ? "Expansion" : "Slowdown") : (v > b ? "Recovery" : "Contraction");
  }
  /* Rules write the headline from the numbers of the month; the five big events have their own. */
  function headline(i) {
    const st = STORIES.find((s) => i === s.i), p = phase(i), c = D.series.cpi[i], x = (k, w) => { const n = at(k, i); return n ? `${w} ${n.text}${k === "gdp" ? ` (${n.when})` : ""}` : ""; };
    const g = { Expansion: "Growth gains speed", Slowdown: "Growth loses speed", Contraction: "The economy weakens", Recovery: "The economy recovers" }[p] || "The first saved month";
    const h = c === null ? "" : c < 0 ? "prices fall" : ["prices hardly rise", "prices stay calm", "prices warm up", "prices run hot"][window.COUNTRY.heat.findIndex((x) => c < x)] || "prices soar";
    return { head: st ? st.head : g + (h ? ", and " + h : ""), story: st || null, phase: p, text: [x("cpi", window.COUNTRY.cpi), x("gdp", "GDP growth"), x("iip", "Factory output"), x("exports", "Goods exports")].filter(Boolean).join(". ") + "." };
  }

  /* ---------- time player ---------- */
  function player(o) {
    o = Object.assign({ at: N, perSecond: 6 }, o);
    let t = o.at, on = false, last = 0, speed = 1, stop = () => {}; const subs = [];
    const tell = () => subs.forEach((f) => f(t, Math.round(t), on));
    function tick(now) {
      if (!on) return;
      const dt = clamp((now - last) / 1000, 0, 0.1); last = now;
      const slow = STORIES.some((s) => t >= s.i - 0.45 && t < s.i + 0.5);       // stay a moment with each big event
      t += dt * (slow ? 0.35 : o.perSecond * speed);
      if (t >= N) { t = N; on = false; }
      tell(); if (on) requestAnimationFrame(tick);
    }
    const api = {
      on: (f) => { subs.push(f); return api; }, tell,
      get t() { return t; }, get i() { return Math.round(t); }, get playing() { return on; },
      set(x) { stop(); t = clamp(x, 0, N); tell(); },
      go(x) { on = false; stop(); const a = t; stop = tween(900, (p) => { t = lerp(a, clamp(x, 0, N), p); tell(); }); },
      play() { stop(); if (t >= N - 0.5) t = 0; on = true; last = performance.now(); tell(); requestAnimationFrame(tick); },
      pause() { on = false; tell(); }, toggle() { on ? api.pause() : api.play(); }, speed(x) { speed = x; },
    };
    return api;
  }
  /* Play button, slider and event buttons. `box` holds elements marked data-play, data-range, data-month, data-events. */
  function controls(box, p) {
    const play = $("[data-play]", box), range = $("[data-range]", box), label = $("[data-month]", box), ev = $("[data-events]", box);
    range.min = 0; range.max = N; range.step = 1;
    play.addEventListener("click", p.toggle);
    range.addEventListener("input", () => { const to = +range.value; if (p.playing) p.pause(); p.set(to); });
    const marks = STORIES.concat([{ i: N, chip: "Today" }]).map((s) => {
      const b = el("button", { type: "button", "class": "chip" }, ev, s.chip); b.addEventListener("click", () => p.go(s.i)); return [b, s];
    });
    p.on((t, i, on) => {
      range.value = i; range.style.setProperty("--done", (t / N) * 100 + "%"); range.setAttribute("aria-valuetext", month(i, true)); if (label) label.textContent = month(i, true);
      const w = on ? "Pause" : i >= N ? "Play from " + window.COUNTRY.first : "Play"; if (play.textContent !== w) play.textContent = w; play.setAttribute("aria-pressed", String(on));
      marks.forEach(([b, s]) => b.setAttribute("aria-pressed", String(i === s.i)));
    });
  }

  /* ---------- plotter: height above trend against speed, one point a month ---------- */
  function plotter(canvas) {
    const L = D.series.oecd_cli, SP = 0.5, TOP = 3.8, val = (t) => { const i = clamp(Math.floor(t), 0, N - 1); return lerp(L[i], L[i + 1], t - i); }, at = (t) => [val(t) - val(Math.max(0, t - 1)), val(t) - 100]; let now = N;
    function draw(t) {
      now = t === undefined ? now : t; const { g, w, h } = sheet(canvas); if (!w) return; const m = 34, cx = w / 2, cy = h / 2, X = (d) => cx + clamp(d / SP, -1, 1) * (cx - m), Y = (v) => cy - clamp(v / TOP, -1, 1) * (cy - m);
      g.strokeStyle = white(0.1); g.lineWidth = 1; g.beginPath(); for (let d = -SP; d <= SP + 1e-9; d += 0.1) { g.moveTo(X(d), m); g.lineTo(X(d), h - m); } for (let v = -3; v <= 3; v++) { g.moveTo(m, Y(v)); g.lineTo(w - m, Y(v)); } g.stroke();
      line(g, m, cy, w - m, cy, 0.8); line(g, cx, m, cx, h - m, 0.8); const F = { size: w < 420 ? 13 : 15, o: 0.92 }; text(g, "Expansion", w - m - 6, m + 18, { ...F, align: "right" }); text(g, "Slowdown", m + 6, m + 18, F); text(g, "Contraction", m + 6, h - m - 10, F); text(g, "Recovery", w - m - 6, h - m - 10, { ...F, align: "right" }); text(g, "Trend, 100", w - m - 6, cy + 18, { size: 13, o: 0.85, align: "right" });
      const path = (a, b, o, lw) => { g.strokeStyle = white(o); g.lineWidth = lw; g.lineJoin = "round"; g.beginPath(); for (let i = Math.max(1, Math.ceil(a)); i <= b; i++) { const q = at(i); g[i === Math.max(1, Math.ceil(a)) ? "moveTo" : "lineTo"](X(q[0]), Y(q[1])); } const q = at(b); g.lineTo(X(q[0]), Y(q[1])); g.stroke(); };
      path(1, now, 0.26, 1); path(Math.max(1, now - 24), now, 1, 2.4);
      for (let i = Math.ceil(Math.max(1, now - 24)); i <= now; i++) { const q = at(i); g.fillStyle = white(1); g.beginPath(); g.arc(X(q[0]), Y(q[1]), 2.6, 0, 7); g.fill(); if (i % 12 === 0) text(g, D.months[i].slice(0, 4), X(q[0]) + 8, Y(q[1]) - 8, { mono: 1, size: 13, clear: 1 }); }
      const q = at(now), x = X(q[0]), y = Y(q[1]);
      /* the carriage: two rails and a beam that carry the pen */
      g.fillStyle = white(0.14); g.fillRect(x - 7, 8, 14, h - 16); line(g, x - 7, 8, x - 7, h - 8, 0.6); line(g, x + 7, 8, x + 7, h - 8, 0.6); [[x, 14], [x, h - 14]].forEach(([a, b]) => { g.fillStyle = tone(0); g.fillRect(a - 16, b - 7, 32, 14); g.strokeStyle = white(1); g.strokeRect(a - 16, b - 7, 32, 14); }); line(g, 8, 14, w - 8, 14, 0.7); line(g, 8, h - 14, w - 8, h - 14, 0.7);
      g.fillStyle = tone(0); g.fillRect(x - 13, y - 13, 26, 26); g.strokeStyle = white(1); g.lineWidth = 1.6; g.strokeRect(x - 13, y - 13, 26, 26); g.beginPath(); g.arc(x, y, 5, 0, 7); g.fillStyle = white(1); g.fill(); line(g, x - 20, y, x + 20, y, 1); line(g, x, y - 20, x, y + 20, 1);
      const out = Math.abs(q[1]) > TOP || Math.abs(q[0]) > SP, side = x > cx ? -1 : 1; if (Math.abs(y - cy) > 26) dim(g, x + side * 34, y, x + side * 34, cy, sign(q[1], 2), side * 9); if (out) text(g, "Off the sheet: the pen stops at the edge", cx, cy - 12, { align: "center", clear: 1 });
    }
    new ResizeObserver(() => draw()).observe(canvas); return { draw };
  }

  /* ---------- strip recorder: the paper runs to the left under four pens ---------- */
  function recorder(canvas) {
    const CH = [["gdp", "GDP growth"], ["cpi", window.COUNTRY.cpi], ["iip", "Factory output"], ["exports", "Goods exports"]].map((c, k) => [...c, ...window.COUNTRY.strip[k]]), SPAN = 84; let now = N;
    function draw(t) {
      now = t === undefined ? now : t; const { g, w, h } = sheet(canvas); if (!w) return; const right = 96, end = w - right, per = end / SPAN, row = (h - 28) / 4, X = (i) => end - (now - i) * per;
      g.save(); g.beginPath(); g.rect(0, 0, end, h); g.clip(); for (let i = Math.floor(now - SPAN); i <= now + 1; i++) if (i >= 0 && i % 12 === 0) { line(g, X(i), 0, X(i), h - 26, 0.3); if (X(i) < end - 20) text(g, D.months[i].slice(0, 4), X(i), h - 8, { mono: 1, size: 13, align: "center" }); } else if (i % 3 === 0) line(g, X(i), 0, X(i), h - 26, 0.09); g.restore();
      CH.forEach(([k, name, lo, hi, ref], n) => {
        const y0 = n * row, s = D.series[k], Y = (v) => y0 + row - 12 - ((clamp(v, lo, hi) - lo) / (hi - lo)) * (row - 40); line(g, 0, y0 + row, w, y0 + row, 0.5); line(g, 0, Y(ref), end, Y(ref), 0.4); text(g, name, 6, y0 + 20, { clear: 1 }); text(g, String(ref) + "%", 6, Y(ref) - 5, { mono: 1, size: 12, o: 0.85, clear: 1 });
        g.save(); g.beginPath(); g.rect(0, y0, end + 1, row); g.clip(); g.strokeStyle = white(1); g.lineWidth = 1.8; g.lineJoin = "round"; g.beginPath(); let pen = false; for (let i = Math.max(0, Math.floor(now - SPAN) - 1); i <= Math.floor(now); i++) { if (s[i] === null || s[i] === undefined) { pen = false; continue; } g[pen ? "lineTo" : "moveTo"](X(i), Y(s[i])); pen = true; } const v = flow(k, now); if (v !== null && pen) g.lineTo(end, Y(v)); g.stroke(); g.restore();
        if (v !== null) { const y = Y(v); line(g, end, y, end + 18, y, 1, 2); g.fillStyle = tone(0); g.strokeStyle = white(1); g.lineWidth = 1.4; g.beginPath(); g.arc(end, y, 5, 0, 7); g.fill(); g.stroke(); }
        const x = at(k, Math.round(now)); text(g, x ? x.text : "No number", w - 4, y0 + 22, { mono: 1, size: 15, align: "right", clear: 1 });
      });
      line(g, end, 0, end, h - 26, 0.9);
    }
    new ResizeObserver(() => draw()).observe(canvas); return { draw };
  }

  window.IEM.draft = { timeline, at, phase, headline, month, player, controls, plotter, recorder, kit: { sheet, line, text, tone, white, SANS, colours: () => ({ paper: P, wall: P3, ink: W }) } };
})();
