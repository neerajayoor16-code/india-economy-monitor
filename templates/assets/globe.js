/* The globe: seven countries, one needle each. It opens over the page when the reader selects "Globe" (see site.js).
   Numbers: assets/world.json, written by scripts/pages.py from the same data as the table on the world page.
   Land shapes: Natural Earth (free of rights). No country borders are drawn. */
(function () {
  "use strict";
  const { $, $$, el, tween, clamp, still, file, load } = window.IEM, LOOK = [34, -26];   // the view leans away from the country, so that its needle stands out
  let D = null, opened = null;
  const PLACE = { IND: [79, 22], CHN: [104, 35], IDN: [114, -2], VNM: [107, 16], BRA: [-52, -11], USA: [-98, 39], CAN: [-106, 56] }, HOME = window.COUNTRY.code;
  let landCache;
  async function globe(root, o) {
    const canvas = $("canvas", root), g = canvas.getContext("2d"), geo = window.d3;
    if (!landCache) { const t = await (await fetch(file("land-110m.json"))).json(); landCache = window.topojson.feature(t, t.objects.land); }
    const land = landCache, grat = geo.geoGraticule10(), proj = geo.geoOrthographic().clipAngle(90), path = geo.geoPath(proj, g);
    let size = 0, zoom = 1, rot = [-70, -18], vel = 0, held = false, spin = !still.matches, open = false, who = HOME, what = D.world.measures[0], flying = () => {}, grow = 1;
    const cell = (c) => what.cells[c], facing = (p) => geo.geoDistance(p, [-rot[0], -rot[1]]) < Math.PI / 2 - 0.03;
    function draw() {
      const w = canvas.clientWidth, h = canvas.clientHeight, k = Math.min(2, devicePixelRatio || 1); if (!w) return;
      if (canvas.width !== Math.round(w * k) || canvas.height !== Math.round(h * k)) { canvas.width = Math.round(w * k); canvas.height = Math.round(h * k); }
      size = Math.min(w, h) / 2 - 10; g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h);
      proj.scale(size * zoom).translate([w / 2, h / 2]).rotate([rot[0], rot[1]]);
      const fill = (shape, c) => { g.beginPath(); path(shape); g.fillStyle = c; g.fill(); }, line = (shape, c, lw) => { g.beginPath(); path(shape); g.strokeStyle = c; g.lineWidth = lw; g.stroke(); };
      fill({ type: "Sphere" }, o.sea); line(grat, o.grid, 0.6);
      proj.clipAngle(180).rotate([rot[0], rot[1]]); g.globalAlpha = 0.16; line(land, o.ink, 1); g.globalAlpha = 1; proj.clipAngle(90); fill(land, o.land); line(land, o.ink, 1.3);
      line({ type: "Sphere" }, o.ink, 1.2);
      if (who !== HOME) { g.setLineDash([5, 5]); line({ type: "LineString", coordinates: [PLACE[HOME], PLACE[who]] }, o.ink, 1.6); g.setLineDash([]); }
      const used = [];                                                     // a label that would cover another one is left out
      D.world.countries.slice().sort((a, b) => (b.code === who) - (a.code === who)).forEach((c) => {
        const p = PLACE[c.code], on = c.code === who, has = !!cell(c.code);
        if (!facing(p)) return;
        /* a needle stands on the surface: the longer it is, the bigger the number */
        const q = proj(p), t = c.name, v = has ? cell(c.code).t : "No data", m = Math.max(...Object.values(what.cells).map((x) => x.v)), tall = has ? Math.max(cell(c.code).v, 0) / m * grow : 0;
        const tip = [w / 2 + (q[0] - w / 2) * (1.03 + 0.42 * tall), h / 2 + (q[1] - h / 2) * (1.03 + 0.42 * tall)];
        g.strokeStyle = o.ink; g.lineWidth = on ? 2.4 : 1.4; g.beginPath(); g.moveTo(q[0], q[1]); g.lineTo(tip[0], tip[1]); g.stroke(); g.fillStyle = o.ink; g.beginPath(); g.arc(q[0], q[1], 3, 0, 7); g.fill();
        g.font = `600 ${on ? 16 : 14}px ${o.font}`; const wide = Math.max(g.measureText(v).width, g.measureText(t).width) + 20, lx = tip[0] - wide / 2, ly = tip[1] - (tip[1] < h / 2 ? 46 : -4);
        if (used.some((r) => lx < r[0] + r[2] && lx + wide > r[0] && ly < r[1] + 42 && ly + 42 > r[1])) return; used.push([lx, ly, wide]);
        g.fillStyle = on ? o.ink : o.paper; g.fillRect(lx, ly, wide, 42); g.strokeStyle = o.ink; g.lineWidth = 1; g.strokeRect(lx, ly, wide, 42);
        g.textAlign = "center"; g.fillStyle = on ? o.dark : o.ink; g.fillText(v, tip[0], ly + 34); g.font = `500 13px ${o.font}`; g.fillText(t, tip[0], ly + 17);
      });
    }
    function loop() { if (!open) return; if (!held) { if (Math.abs(vel) > 0.02) { rot[0] += vel; vel *= 0.95; } else if (spin) rot[0] += 0.12; } draw(); requestAnimationFrame(loop); }
    function fly(code) {
      flying(); vel = 0; spin = false; tell(); const a = [-rot[0], -rot[1]], look = LOOK, b = [PLACE[code][0] + look[0], PLACE[code][1] + look[1]], f = geo.geoInterpolate(a, b); flying = tween(1100, (p) => { const q = f(p); rot = [-q[0], -q[1] * 0.8]; draw(); });
    }
    const card = $("[data-card]", root), chips = $("[data-measures]", root), who$ = $("[data-countries]", root), pause = $("[data-spin]", root);
    const tell = () => { if (pause) pause.textContent = spin ? "Stop turning" : "Turn the globe"; };
    function text() {
      const c = D.world.countries.find((x) => x.code === who), a = cell(who), i = cell(HOME); card.textContent = "";
      el("h3", {}, card, c.name); el("p", { "class": "big" }, card, a ? a.t : "No data"); el("p", {}, card, a ? `${what.name}, ${a.p}` : `${what.name} is not in the source for ${c.name}`);
      if (a && i && who !== HOME) el("p", {}, card, `${window.COUNTRY.name}: ${i.t}, ${i.p}`);
      if (who !== HOME && window.COUNTRY.sites[who]) el("a", { href: window.COUNTRY.sites[who] }, el("p", {}, card), `Open the dashboard of ${c.name === "United States" ? "the United States" : c.name}`);
      [...chips.children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.k === what.key))); [...who$.children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.k === who)));
    }
    const pick = (code) => { who = code; fly(code); text(); };
    D.world.measures.forEach((m) => { const b = el("button", { type: "button", "class": "chip", "data-k": m.key }, chips, m.name); b.addEventListener("click", () => { what = m; text(); tween(600, (p) => { grow = p; draw(); }); }); });
    D.world.countries.forEach((c) => { const b = el("button", { type: "button", "class": "chip", "data-k": c.code }, who$, c.name); b.addEventListener("click", () => pick(c.code)); });
    let from, moved;
    canvas.addEventListener("pointerdown", (e) => { held = true; moved = 0; flying(); vel = 0; from = [e.clientX, e.clientY, rot[0], rot[1]]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => { if (!held) return; const s = 57.3 / (size * zoom), x = from[2] + (e.clientX - from[0]) * s; vel = clamp(x - rot[0], -6, 6); moved = Math.hypot(e.clientX - from[0], e.clientY - from[1]); rot = [x, clamp(from[3] - (e.clientY - from[1]) * s, -80, 80)]; if (moved > 4) { spin = false; tell(); } });
    const up = (e) => { if (!held) return; held = false; if (still.matches) vel = 0; if (moved < 5) { const r = canvas.getBoundingClientRect(), q = proj.invert([e.clientX - r.left, e.clientY - r.top]); if (q) { const c = Object.keys(PLACE).map((k) => [geo.geoDistance(q, PLACE[k]), k]).sort((a, b) => a[0] - b[0])[0]; if (c[0] < 0.36) pick(c[1]); } } };
    canvas.addEventListener("pointerup", up); canvas.addEventListener("pointercancel", () => { held = false; });
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom = clamp(zoom * (e.deltaY < 0 ? 1.08 : 0.93), 1, 2.6); }, { passive: false });
    canvas.addEventListener("keydown", (e) => { const s = { ArrowLeft: [12, 0], ArrowRight: [-12, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[e.key]; if (!s) return; e.preventDefault(); spin = false; tell(); const a = rot.slice(); tween(250, (p) => { rot = [a[0] + s[0] * p, clamp(a[1] + s[1] * p, -80, 80)]; draw(); }); });
    if (pause) pause.addEventListener("click", () => { spin = !spin; tell(); });
    text(); tell();
    return { show() { if (open) return; open = true; requestAnimationFrame(loop); if (!still.matches) { rot = [-160, -10]; const keep = spin; fly(HOME); spin = keep; tell(); } }, hide() { open = false; } };
  }
  function markup() {
    const d = el("dialog", { id: "globe", tabindex: "-1", "class": "globe-box", "aria-label": window.COUNTRY.world }, document.body), g = el("div", { "class": "globe" }, d);
    el("canvas", { tabindex: "0", "aria-label": "Globe with seven countries. Turn it with the arrow keys, or choose a country from the list." }, g);
    const s = el("div", { "class": "side" }, g), h = el("div", { "class": "head" }, s); el("h2", {}, h, window.COUNTRY.world); el("button", { type: "button", "class": "chip", "data-close": "" }, h, "Close");
    el("div", { "class": "chips", "data-countries": "" }, s); el("div", { "data-card": "", "aria-live": "polite" }, s); el("div", { "class": "chips", "data-measures": "" }, s);
    const b = el("div", { "class": "chips" }, s); el("button", { type: "button", "class": "chip", "data-spin": "" }, b);
    const p = el("p", { "class": "muted" }, s, "The needles stand on the surface: a longer needle means a bigger number. Land shapes: Natural Earth. "); el("a", { href: file("").replace(/assets\/.*$/, (window.COUNTRY.folder ? window.COUNTRY.folder + "/" : "") + "world/") }, p, "All numbers and sources in one table");
    d.addEventListener("click", (e) => { if (e.target === d) d.close(); }); $("[data-close]", d).addEventListener("click", () => d.close()); return d;
  }
  window.IEM.openGlobe = async function (from) {
    const d = $("#globe") || markup(), r = from.getBoundingClientRect(); d.style.setProperty("--ox", r.left + r.width / 2 + "px"); d.style.setProperty("--oy", r.top + r.height / 2 + "px"); d.showModal(); d.focus({ preventScroll: true });
    if (!opened) {
      try {
        await load("d3-array.min.js"); await Promise.all([load("d3-geo.min.js"), load("topojson-client.min.js")]);
        const res = await fetch(file("world.json")); if (!res.ok) throw new Error("world.json: " + res.status); D = { world: await res.json() };
        const css = getComputedStyle(document.documentElement), v = (n) => css.getPropertyValue("--" + n).trim();
        opened = await globe(d, { font: "IBM Plex Sans, Arial", sea: v("paper-2"), ink: v("ink"), land: v("land"), grid: v("grid-2"), paper: v("paper"), dark: v("on-ink") });
        d.addEventListener("close", () => opened.hide());
      } catch (e) { d.close(); throw e; }
    }
    opened.show();
  };
})();
