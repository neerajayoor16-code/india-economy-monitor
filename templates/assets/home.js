/* The dashboard: the chart, the filters, the window that explains an indicator, the guide, the cycle and the WhatsApp text.
   All numbers are already in the page. Without JavaScript a card leads to the page of its indicator. */
(function () {
  "use strict";
  const { $, $$, el, smooth, below, still } = window.IEM, H = window.HOME, all = H.indicators;

  /* ---------- how many days until a release: worked out from today's date on every visit ---------- */
  const date = (t) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t || ""); if (!m) return null; const d = new Date(+m[1], m[2] - 1, +m[3]); return d.getMonth() === m[2] - 1 ? d : null; };
  window.updateCountdowns = function (now) {
    const base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return $$("[data-countdown]").map((b) => {
      const s = date(b.dataset.start), e = date(b.dataset.end); if (!s || !e || e < s) { console.error("A release has a bad date:", b.dataset.start, b.dataset.end); b.textContent = "Date error"; b.className = "badge badge-warn"; return "ERROR"; }
      const a = Math.round((s - base) / 864e5), z = Math.round((e - base) / 864e5), t = z < 0 ? "Done" : a <= 0 ? "Today" : a === 1 ? "Tomorrow" : `In ${a} days`;
      b.textContent = t; b.className = "badge " + (t === "Today" || t === "Tomorrow" ? "badge-warn" : "badge-plain"); return t;
    });
  };
  window.updateCountdowns(new Date());

  /* ---------- the chart ---------- */
  const series = Object.fromEntries(H.chart.map((s) => [s.key, s])), now = { key: H.chart[0].key, years: 5 };
  function chart() {
    const s = series[now.key], last = s.points[s.points.length - 1][0], from = now.years ? `${+last.slice(0, 4) - now.years}${last.slice(4)}` : s.points[0][0];
    window.IEM.lineChart($("#homeChart"), { points: s.points, unit: s.unit, digits: s.digits, freq: s.freq, label: s.name, height: innerWidth > 992 ? 580 : 280, from, refs: s.key === "cpi" ? [] : s.refs, zone: s.key === "cpi" ? { lo: 2, hi: 6, label: "RBI's band, 2% to 6%" } : null,
      onRead: (r) => { $("#readValue").textContent = r.text; $("#readWhen").textContent = `${s.name}, ${r.when}`; } });
    $$("#lines button").forEach((b) => b.setAttribute("aria-pressed", String(b.value === now.key))); $$("#spans button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.years === now.years)));
  }
  H.chart.forEach((s) => el("button", { type: "button", "class": "chip", value: s.key }, $("#lines"), s.name).addEventListener("click", () => { now.key = s.key; chart(); }));
  $$("#spans button").forEach((b) => b.addEventListener("click", () => { now.years = +b.dataset.years; chart(); })); chart();

  /* ---------- filters ---------- */
  const cards = $$("[data-open-card]"), groups = $$(".step-group"), want = { step: "all", signal: "all", text: "" }; let shown = all.map((i) => i.id);
  function filter() {
    const q = want.text.trim().toLowerCase();
    shown = all.filter((i) => (want.step === "all" || i.step === want.step) && (want.signal === "all" || i.signal === want.signal)
      && (!q || [i.name, i.value, i.period, i.summary, i.officialSource, i.signalLabel, i.plainEnglishDefinition].join(" ").toLowerCase().includes(q))).map((i) => i.id);
    const was = cards.filter((c) => !c.hidden), last = groups[groups.length - 1];
    smooth(() => { cards.forEach((c) => { c.hidden = !shown.includes(+c.dataset.openCard); }); groups.forEach((g) => { g.hidden = !$$("[data-open-card]", g).some((c) => !c.hidden); }); $("#nothing").hidden = shown.length > 0; },
      { stay: [...was, ...$$(".step-head"), ...below(last)], come: () => cards.filter((c) => !c.hidden && !was.includes(c)) });
    $("#resultsCount").textContent = `Showing ${shown.length} of ${all.length} indicators`;
    $$("[data-step-filter]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.stepFilter === want.step))); $$("[data-signal-filter]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.signalFilter === want.signal)));
  }
  $$("[data-step-filter]").forEach((b) => b.addEventListener("click", () => { want.step = b.dataset.stepFilter; filter(); })); $$("[data-signal-filter]").forEach((b) => b.addEventListener("click", () => { want.signal = b.dataset.signalFilter; filter(); }));
  const search = $("#indicatorSearch"); search.addEventListener("input", () => { want.text = search.value; filter(); });
  $("#btnReset").addEventListener("click", () => { want.step = want.signal = "all"; want.text = search.value = ""; filter(); });

  /* ---------- the window that explains an indicator ---------- */
  const box = $("#indicatorModal"), body = $("#indBody"); let list = [], at = 0;
  function part(title, text, cls) { const d = el("div", { "class": "box-part" + (cls ? " " + cls : "") }, body); el("h3", {}, d, title); el("p", {}, d, text); }
  function show() {
    const i = all.find((x) => x.id === list[at]); $("#indStep").textContent = i.stepLabel; $("#indTitle").textContent = i.name; $("#indCount").textContent = `${at + 1} of ${list.length}`; body.textContent = "";
    const r = el("div", { "class": "box-read" }, body), v = el("div", {}, r); el("div", { "class": "value" }, v, i.value); el("p", { "class": "muted", style: "margin-top:8px;" }, v, `${i.period}. Source: ${i.officialSource}`); el("span", { "class": "badge badge-" + i.signal }, r, i.signalLabel);
    if (i.stale) el("p", { "class": "note" }, body, `This number is ${i.stale}. The site keeps the last official value until a new one passes its checks.`);
    part("Latest update", i.summary); part("What is it?", i.plainEnglishDefinition); part("What it tells us about the economy", i.whyItMatters); part("Everyday Indian example", i.everydayIndianExample); part("Is it good or bad today?", i.goodOrBadVerdict, "verdict");
    el("a", { href: `${H.root}indicators/${i.key}/` }, el("p", {}, body), "History chart and source"); body.scrollTop = 0;
  }
  function open(id, every) { list = every || !shown.includes(id) ? all.map((i) => i.id) : shown.slice(); at = Math.max(0, list.indexOf(id)); show(); box.showModal(); box.focus({ preventScroll: true }); }
  const step = (d) => { at = (at + d + list.length) % list.length; smooth(show, { come: () => [body.parentNode.querySelector("#indTitle"), ...body.children], x: d * 18 }); };
  $$("[data-open-indicator]").forEach((b) => b.addEventListener("click", () => open(+b.dataset.openIndicator, true)));
  $$("[data-open-card]").forEach((a) => a.addEventListener("click", (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); open(+a.dataset.openCard, false); }));
  $("#btnPrev").addEventListener("click", () => step(-1)); $("#btnNext").addEventListener("click", () => step(1));
  box.addEventListener("keydown", (e) => { if (e.key === "ArrowRight") step(1); if (e.key === "ArrowLeft") step(-1); });
  /* phones: swipe left or right for the next one, pull the head down to close */
  let from = null; body.addEventListener("touchstart", (e) => { from = e.touches.length === 1 ? [e.touches[0].clientX, e.touches[0].clientY] : null; }, { passive: true });
  body.addEventListener("touchend", (e) => { if (!from) return; const t = e.changedTouches[0], dx = t.clientX - from[0], dy = t.clientY - from[1]; from = null; if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.25) step(dx < 0 ? 1 : -1); });
  $$("dialog.sheet-box").forEach((d) => {
    $("[data-close]", d).addEventListener("click", () => d.close()); d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    let y = null; const head = $("[data-drag]", d); head.addEventListener("touchstart", (e) => { y = e.target.closest("button") ? null : e.touches[0].clientY; }, { passive: true }); head.addEventListener("touchend", (e) => { if (y !== null && e.changedTouches[0].clientY - y > 60) d.close(); y = null; });
  });
  $("#btnOpenGuide").addEventListener("click", () => { const g = $("#guideModal"); g.showModal(); g.focus({ preventScroll: true }); });

  /* ---------- the cycle ---------- */
  $$("[data-phase]").forEach((b) => b.addEventListener("click", () => { const panels = $$("[data-phase-panel]"), to = panels.find((p) => p.dataset.phasePanel === b.dataset.phase); if (!to.hidden) return; $$("[data-phase]").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); smooth(() => panels.forEach((p) => { p.hidden = p !== to; }), { stay: below(panels[panels.length - 1]), come: () => [to] }); }));

  /* ---------- WhatsApp text ---------- */
  let timer; const say = (t) => { const x = $("#toast"); x.textContent = t; x.hidden = false; clearTimeout(timer); timer = setTimeout(() => { x.hidden = true; }, 3200); };
  $("#btnCopyWhatsapp").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(H.whatsapp); say("Copied. Paste it into WhatsApp."); return; } catch (e) { /* old browser or no permission: try the older way */ }
    const t = el("textarea", { readonly: "", style: "position:fixed;top:-999px;" }, document.body); t.value = H.whatsapp; t.select(); const ok = document.execCommand("copy"); t.remove(); say(ok ? "Copied. Paste it into WhatsApp." : "Your browser does not allow copying here.");
  });
})();
