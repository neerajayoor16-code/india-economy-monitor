/* Loaded first on every page.
   1. The Menu button on phones.  2. Small helpers that the other scripts use.  3. The globe: a click on "Globe" opens it.
   Without JavaScript all links stay visible and "Globe" leads to a page with the same numbers in a table. */
(function () {
  "use strict";
  const root = document.documentElement, me = document.currentScript.src, base = me.replace(/[^/]*$/, ""), version = me.includes("?") ? me.slice(me.indexOf("?")) : "";
  root.classList.add("js");                                               // lets the style hide the phone menu only when the button works
  const still = matchMedia("(prefers-reduced-motion: reduce)"), clamp = (x, a, b) => Math.max(a, Math.min(b, x)), lerp = (a, b, t) => a + (b - a) * t, ease = (t) => 1 - Math.pow(1 - t, 3);
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => [...(r || document).querySelectorAll(s)], file = (name) => base + name + version;
  function el(tag, attrs, parent, text) {
    const svg = ["svg", "g", "path", "circle", "line", "text", "rect"].includes(tag), e = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
    for (const k in attrs || {}) if (attrs[k] !== null && attrs[k] !== undefined) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function tween(ms, step, done) {
    if (still.matches || ms <= 0) { step(1); if (done) done(); return () => {}; }
    let id, t0; const run = (now) => { t0 = t0 || now; const p = Math.min(1, (now - t0) / ms); step(ease(p)); if (p < 1) id = requestAnimationFrame(run); else if (done) done(); };
    id = requestAnimationFrame(run); return () => cancelAnimationFrame(id);
  }
  const waiting = {};
  const load = (name) => waiting[name] = waiting[name] || new Promise((ok, no) => { const s = el("script", { src: file(name) }); s.onload = ok; s.onerror = () => { delete waiting[name]; no(new Error("could not load " + name)); }; document.head.append(s); });
  /* a slider shows how far it is: the line left of the handle is bright */
  const fill = (e) => e.style.setProperty("--done", ((e.value - e.min) / ((e.max - e.min) || 1)) * 100 + "%");
  document.addEventListener("input", (e) => { if (e.target.type === "range") fill(e.target); });
  window.IEM = { $, $$, el, tween, clamp, lerp, still, file, load, fill };

  document.addEventListener("DOMContentLoaded", () => {
    const menu = $("[data-menu-toggle]"), panel = $("#siteMenu");
    if (menu && panel) {
      const show = (open) => { panel.classList.toggle("open", open); menu.setAttribute("aria-expanded", String(open)); menu.textContent = open ? "Close" : "Menu"; };
      menu.addEventListener("click", () => show(!panel.classList.contains("open")));
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel.classList.contains("open") && !$("dialog[open]")) { show(false); menu.focus(); } });
    }
    $$("[data-globe]").forEach((a) => a.addEventListener("click", async (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;      // the reader wants a new tab: let the link work
      e.preventDefault();
      try { await load("globe.js"); await window.IEM.openGlobe(a); }
      catch (err) { console.error("The globe did not open:", err); if (a.href) location.href = a.href; }
    }));
  });
})();
