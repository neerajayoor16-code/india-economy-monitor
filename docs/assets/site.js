/* Loaded first on every page.
   1. The Menu button on phones.  2. Small helpers that the other scripts use.  3. The globe: a click on "Globe" opens it.
   4. Smooth changes: what stays on the page glides to its new place, what is new fades in. Pages are fetched when the pointer
      reaches their link, so that they open at once. Readers who turned motion off get every change without movement.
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
  /* Runs a change of the page smoothly. `stay`: elements that keep existing; they glide from the old place to the new one.
     `come`: gives the elements that appear; they fade in. Only parts on the screen are moved, only with transform and opacity. */
  const EASE = "cubic-bezier(0.22, 1, 0.36, 1)", seen = (r) => r.height > 0 && r.bottom > -200 && r.top < innerHeight + 200;
  function smooth(change, o) {
    o = o || {}; if (still.matches || !document.body.animate) return change();
    const old = (o.stay || []).map((e) => [e, e.getBoundingClientRect()]).filter(([, r]) => r.height > 0); change();
    const now = old.map(([e, a]) => [e, a, e.getBoundingClientRect()]);  // read everything first, then move: no needless layout work
    const fresh = (o.come ? o.come() : []).map((e) => [e, e.getBoundingClientRect()]).filter(([, r]) => seen(r));
    now.forEach(([e, a, b]) => {
      const dx = a.left - b.left, dy = a.top - b.top; if (!b.height || (Math.abs(dx) < 1 && Math.abs(dy) < 1) || !(seen(a) || seen(b))) return;
      const far = Math.abs(dy) > innerHeight * 0.8;                        // a very long way is a fade, not a flight
      e.animate(far ? [{ opacity: 0 }, { opacity: 1 }] : [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: 280, easing: EASE });
    });
    fresh.forEach(([e]) => e.animate([{ opacity: 0, transform: `translate(${o.x || 0}px, ${o.x ? 0 : 10}px)` }, { opacity: 1, transform: "none" }], { duration: 240, easing: EASE }));
  }
  /* the parts of the page below an element: they glide when something above them grows or shrinks */
  const below = (e) => { const out = []; for (let n = e; n && n !== document.body; n = n.parentElement) for (let s = n.nextElementSibling; s; s = s.nextElementSibling) if (!["SCRIPT", "DIALOG"].includes(s.tagName)) out.push(s); return out; };
  /* a page change that the browser gives up (the window was resized, for example) is not an error for the reader */
  ["pagereveal", "pageswap"].forEach((n) => addEventListener(n, (e) => { const v = e.viewTransition; if (v) [v.ready, v.finished, v.updateCallbackDone].forEach((p) => p && p.catch(() => {})); }));
  const waiting = {};
  const load = (name) => waiting[name] = waiting[name] || new Promise((ok, no) => { const s = el("script", { src: file(name) }); s.onload = ok; s.onerror = () => { delete waiting[name]; no(new Error("could not load " + name)); }; document.head.append(s); });
  /* a slider shows how far it is: the line left of the handle is bright */
  const fill = (e) => e.style.setProperty("--done", ((e.value - e.min) / ((e.max - e.min) || 1)) * 100 + "%");
  document.addEventListener("input", (e) => { if (e.target.type === "range") fill(e.target); });
  window.IEM = { $, $$, el, tween, clamp, lerp, still, file, load, fill, smooth, below };

  document.addEventListener("DOMContentLoaded", () => {
    const menu = $("[data-menu-toggle]"), panel = $("#siteMenu");
    if (menu && panel) {
      const main = $("main"), show = (open) => { smooth(() => panel.classList.toggle("open", open), { stay: main ? [...main.children] : [] }); menu.setAttribute("aria-expanded", String(open)); menu.textContent = open ? "Close" : "Menu"; };
      menu.addEventListener("click", () => show(!panel.classList.contains("open")));
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel.classList.contains("open") && !$("dialog[open]")) { show(false); menu.focus(); } });
    }
    /* fetch a page, or the parts of the globe, when the reader is about to need them */
    const ask = new Set(), early = (url) => { if (ask.has(url)) return; ask.add(url); el("link", { rel: "prefetch", href: url }, document.head); };
    const globeParts = () => ["globe.js", "d3-array.min.js", "d3-geo.min.js", "topojson-client.min.js", "world.json", "land-110m.json"].forEach((n) => early(file(n)));
    const near = (e) => { const a = e.target.closest && e.target.closest("a[href], [data-globe]"); if (!a) return; if (a.matches("[data-globe]")) return globeParts(); if (a.origin === location.origin && !a.hasAttribute("download") && a.pathname.endsWith("/") && a.pathname !== location.pathname) early(a.href.split("#")[0]); };
    ["pointerover", "touchstart", "focusin"].forEach((n) => document.addEventListener(n, near, { passive: true }));
    $$("[data-globe]").forEach((a) => a.addEventListener("click", async (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;      // the reader wants a new tab: let the link work
      e.preventDefault();
      try { await load("globe.js"); await window.IEM.openGlobe(a); }
      catch (err) { console.error("The globe did not open:", err); if (a.href) location.href = a.href; }
    }));
  });
})();
