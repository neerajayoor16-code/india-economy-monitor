/* Line charts for the site. No outside library.
   IEM.lineChart(box, { points: [["2026-11-30", 6.17], ...], unit, digits, refs, marks, bands, from, height, label, group, onRead })
     - zone: { lo, hi, label } shades a range of values, for example RBI's band.
     - one series per chart and one vertical scale. Different units go in separate charts, never on two scales.
     - pointer, touch or arrow keys move the line that reads the values; charts with the same group move together.
     - a gap in the data stays a gap: the line breaks, it does not pretend. */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg", groups = {};
  function el(name, attrs, parent) {
    var n = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (parent) parent.appendChild(n);
    return n;
  }
  function day(iso) { return Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) / 86400000; }
  function fmt(v, digits, unit) {
    var s = Number(v).toLocaleString(window.COUNTRY.money.locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).replace("-", "\u2212");
    return unit === "Rs" ? "Rs. " + s : unit === "US$ bn" ? "US$ " + s + " bn" : s + (unit === "%" ? "%" : unit ? " " + unit : "");
  }
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function label(iso, freq) {
    var y = +iso.slice(0, 4), m = +iso.slice(5, 7);
    if (freq === "quarterly") return MON[(m + 9) % 12] + " to " + MON[m - 1] + " " + y;
    if (freq === "daily") return +iso.slice(8, 10) + " " + MON[m - 1] + " " + y;
    return MON[m - 1] + " " + y;
  }
  function ticks(lo, hi, n) {
    var raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    var step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p, out = [], t = Math.floor(lo / step) * step;
    for (; t < hi + step * 0.999; t += step) out.push(+t.toFixed(10));
    return { at: out, digits: Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) };
  }
  /* ---- a chart that is drawn again in the same box moves its line from the old shape to the new one ---- */
  function shape(pts, n) {  // n points at equal steps along a line
    var out = [], j = 0, x0 = pts[0][0], x1 = pts[pts.length - 1][0];
    for (var i = 0; i < n; i++) {
      var x = x0 + (x1 - x0) * i / (n - 1); while (j < pts.length - 2 && pts[j + 1][0] < x) j++;
      var a = pts[j], b = pts[j + 1] || a, t = b[0] === a[0] ? 0 : Math.max(0, Math.min(1, (x - a[0]) / (b[0] - a[0]))); out.push([x, a[1] + (b[1] - a[1]) * t]);
    }
    return out;
  }
  function morph(box, svg, path, dot, to) {
    var from = box._shape, goal = shape(to, 140); if (box._stop) box._stop();
    if (!from) { box._shape = goal; return; }
    var ghost = el("path", { "class": "data-line", "aria-hidden": "true" }, svg), cx = +dot.getAttribute("cx"), cy = +dot.getAttribute("cy"); path.style.visibility = "hidden"; svg.insertBefore(ghost, path);
    var step = function (p) {
      var d = ""; box._shape = goal.map(function (g, i) { var x = from[i][0] + (g[0] - from[i][0]) * p, y = from[i][1] + (g[1] - from[i][1]) * p; d += (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1); return [x, y]; });
      ghost.setAttribute("d", d); var e = box._shape[goal.length - 1]; if (dot.getAttribute("data-free") !== "1") { dot.setAttribute("cx", p < 1 ? e[0] : cx); dot.setAttribute("cy", p < 1 ? e[1] : cy); }
    };
    step(0); var cancel = window.IEM.tween(340, step, function () { ghost.remove(); path.style.visibility = ""; box._stop = null; });
    box._stop = function () { cancel(); ghost.remove(); path.style.visibility = ""; box._stop = null; };
  }
  function drop(box) {  // forget a chart: its size watcher and its place in the group that reads together
    if (box._watch) box._watch.disconnect(); if (box._stop) box._stop();
    Object.keys(groups).forEach(function (g) { groups[g] = groups[g].filter(function (c) { return c !== box._api; }); });
  }
  function lineChart(box, o) {
    drop(box); var again = !!box._shape;
    var pts = o.points.filter(function (p) { return (!o.from || p[0] >= o.from) && (!o.to || p[0] <= o.to); });
    if (pts.length < 2) { box.textContent = "Not enough history for this range."; box._shape = null; return null; }
    var days = pts.map(function (p) { return day(p[0]); }), H = o.height || 220, active = -1, geo = null, svg, cross, dot;
    var gaps = days.slice(1).map(function (d, i) { return d - days[i]; }).sort(function (a, b) { return a - b; });
    var maxGap = Math.max(12, gaps[Math.floor(gaps.length / 2)] * 1.9);
    function draw(moving) {
      var W = Math.max(260, box._w = box._w || box.clientWidth || 600), L = 48, R = 16, T = 12, B = 28;
      var vals = pts.map(function (p) { return p[1]; }).concat((o.refs || []).map(function (r) { return r.value; })).concat(o.zone ? [o.zone.hi, Math.min(o.zone.lo, 0)] : []);
      var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
      if (hi === lo) { hi += 1; lo -= 1; }
      var t = ticks(lo, hi, 4), y0 = t.at[0], y1 = t.at[t.at.length - 1];
      var d0 = o.from ? Math.min(days[0], day(o.from)) : days[0], d1 = o.to ? Math.max(days[days.length - 1], day(o.to)) : days[days.length - 1];
      function X(d) { return L + (W - L - R) * (d - d0) / (d1 - d0 || 1); }
      function Y(v) { return T + (H - T - B) * (1 - (v - y0) / (y1 - y0)); }
      box.textContent = "";
      svg = el("svg", { "class": moving ? "fresh" : "", viewBox: "0 0 " + W + " " + H, height: H, tabindex: 0, role: "img", "aria-label": (o.label || "Line chart") + ", " + label(pts[0][0], o.freq) + " to " + label(pts[pts.length - 1][0], o.freq) + ". Use the left and right arrow keys to read values." }, box);
      if (o.zone) el("rect", { "class": "zone", x: L, width: W - L - R, y: Y(o.zone.hi), height: Y(o.zone.lo) - Y(o.zone.hi) }, svg);
      t.at.forEach(function (v) {
        el("line", { "class": "grid-line", x1: L, x2: W - R, y1: Y(v), y2: Y(v) }, svg);
        el("text", { "class": "axis-text", x: L - 8, y: Y(v) + 4, "text-anchor": "end" }, svg).textContent = fmt(v, t.digits, "");
      });
      var years = (d1 - d0) / 365.25, ya = new Date(d0 * 86400000).getUTCFullYear(), yb = new Date(d1 * 86400000).getUTCFullYear();
      if (years > 2.2) {
        var every = Math.ceil(years / Math.max(2, Math.floor((W - L) / 64)));
        for (var y = Math.ceil(ya / every) * every; y <= yb; y += every) {
          var dx = day(y + "-01-01"); if (dx < d0 || dx > d1) continue;
          if (X(dx) > W - R - 14 || X(dx) < L + 8) continue;
          el("text", { "class": "axis-text", x: X(dx), y: H - 8, "text-anchor": "middle" }, svg).textContent = y;
        }
      } else {
        el("text", { "class": "axis-text", x: L, y: H - 8 }, svg).textContent = label(pts[0][0], o.freq);
        el("text", { "class": "axis-text", x: W - R, y: H - 8, "text-anchor": "end" }, svg).textContent = label(pts[pts.length - 1][0], o.freq);
      }
      (o.bands || []).forEach(function (b) {
        var a = Math.max(d0, day(b.from)), z = Math.min(d1, day(b.to)); if (z <= a) return;
        el("title", {}, el("rect", { "class": "band", x: X(a), width: Math.max(2, X(z) - X(a)), y: T, height: H - T - B }, svg)).textContent = b.label;
      });
      (o.refs || []).forEach(function (r) {
        el("line", { "class": "ref-line", x1: L, x2: W - R, y1: Y(r.value), y2: Y(r.value) }, svg);
      });
      var path = "";
      pts.forEach(function (p, i) { path += (i && days[i] - days[i - 1] <= maxGap ? "L" : "M") + X(days[i]).toFixed(1) + " " + Y(p[1]).toFixed(1); });
      var line = el("path", { "class": "data-line", d: path }, svg);
      // The name of a reference line goes to the corner where the data line is farthest away.
      (o.refs || []).concat(o.zone ? [{ value: o.zone.lo, label: o.zone.label, up: 1 }] : []).forEach(function (r) {
        var w = r.label.length * 6.9, best = null;
        [L + 6, W - R - 6 - w, L + (W - L - R) / 2 - w / 2].forEach(function (x) { (r.up ? [Y(r.value) - 8] : [Y(r.value) - 6, Y(r.value) + 16]).forEach(function (y) {
          if (y < T + 8 || y > H - B - 2) return;
          var room = 999;
          pts.forEach(function (p, i) {
            var px = X(days[i]); if (px < x - 8 || px > x + w + 8) return;
            room = Math.min(room, Math.abs(Y(p[1]) - (y - 4)));
          });
          if (!best || room > best.room) best = { x: x, y: y, room: room };
        }); });
        if (best) el("text", { "class": "ref-text", x: best.x, y: best.y }, svg).textContent = r.label;
      });
      if (pts.length <= 14) pts.forEach(function (p, i) { el("circle", { "class": "data-dot", cx: X(days[i]), cy: Y(p[1]), r: 4 }, svg); });
      (o.marks || []).forEach(function (m) {
        var dm = day(m.date); if (dm < d0 || dm > d1) return;
        el("line", { "class": "mark-line", x1: X(dm), x2: X(dm), y1: T, y2: H - B }, svg);
        var right = X(dm) > W * 0.75;
        el("text", { "class": "ref-text", x: X(dm) + (right ? -6 : 6), y: T + 10, "text-anchor": right ? "end" : "start" }, svg).textContent = m.label;
      });
      cross = el("line", { "class": "cross", y1: T, y2: H - B, visibility: "hidden" }, svg);
      dot = el("circle", { "class": "data-dot", r: 5 }, svg);
      geo = { X: X, Y: Y, W: W };
      show(active);
      var xy = pts.map(function (p, i) { return [X(days[i]), Y(p[1])]; });
      if (moving && path.lastIndexOf("M") === 0) morph(box, svg, line, dot, xy); else { if (box._stop) box._stop(); box._shape = shape(xy, 140); }  // a line with gaps is not morphed: it would cross its gaps
      svg.addEventListener("pointermove", function (e) {
        var r = svg.getBoundingClientRect(), d = d0 + (d1 - d0) * ((e.clientX - r.left) * W / r.width - L) / (W - L - R);
        send(nearest(d));
      });
      svg.addEventListener("pointerleave", function () { send(-1); });
      svg.addEventListener("blur", function () { send(-1); });
      svg.addEventListener("keydown", function (e) {
        var step = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0; if (!step) return;
        e.preventDefault(); var i = active < 0 ? pts.length - 1 : active + step;
        send(Math.max(0, Math.min(pts.length - 1, i)));
      });
    }
    function nearest(d) {
      var best = 0;
      for (var i = 1; i < days.length; i++) if (Math.abs(days[i] - d) < Math.abs(days[best] - d)) best = i;
      return best;
    }
    function show(i) {
      active = i; if (!geo) return;
      var at = i < 0 ? pts.length - 1 : i, x = geo.X(days[at]);
      cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", i < 0 ? "hidden" : "visible");
      if (i >= 0) dot.setAttribute("data-free", "1");   // the reader took over: the moving line leaves the dot alone
      dot.setAttribute("cx", x); dot.setAttribute("cy", geo.Y(pts[at][1]));
      if (o.onRead) o.onRead({ date: pts[at][0], when: label(pts[at][0], o.freq), value: pts[at][1], text: fmt(pts[at][1], o.digits, o.unit), latest: i < 0, extra: pts[at][2] });
    }
    function send(i) {
      show(i);
      if (o.group) (groups[o.group] || []).forEach(function (c) { if (c !== api) c.showDay(i < 0 ? null : days[i]); });
    }
    var api = { showDay: function (d) {
      if (d === null || d < days[0] - maxGap || d > days[days.length - 1] + maxGap) return show(-1);
      show(nearest(d)); } };
    if (o.group) (groups[o.group] = groups[o.group] || []).push(api);
    box._api = api; draw(again);
    if (window.ResizeObserver) {
      box._watch = new ResizeObserver(function (e) { var w = e[0].contentRect.width; if (w && Math.abs(w - box._w) > 1) { box._w = w; draw(false); } });
      box._watch.observe(box);
    }
    return api;
  }
  /* A titled chart with a live reading in its corner. */
  function panel(parent, s, opts) {
    var card = document.createElement("section"); card.className = "card fig";
    var head = document.createElement("div"); head.className = "chart-head";
    var h = document.createElement("h3"); h.textContent = s.name;
    var read = document.createElement("div"); read.className = "chart-read"; read.setAttribute("aria-live", "off");
    var b = document.createElement("b"), t = document.createElement("span");
    read.append(b, " ", t); head.append(h, read);
    var box = document.createElement("div"); box.className = "chart-box";
    card.append(head, box); parent.appendChild(card);
    var base = { points: s.points, unit: s.unit, digits: s.digits, freq: s.freq, label: s.name, refs: s.refs,
      onRead: function (r) { b.textContent = r.text; t.textContent = r.when + (r.latest ? " (latest)" : "") + (r.extra ? ", " + r.extra : ""); } };
    card.update = function (more) { lineChart(box, Object.assign({}, base, more)); };
    card.forget = function () { drop(box); };
    card.update(opts || {});
    return card;
  }
  Object.assign(window.IEM, { lineChart: lineChart, panel: panel, fmt: fmt, periodLabel: label, resetGroup: function (g) { groups[g] = []; } });
})();
