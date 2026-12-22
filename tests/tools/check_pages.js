/* Opens every built page in a real browser and fails loudly on: script errors, missing files, sideways scrolling,
   unreadable text (contrast below 4.5) and empty charts. Checks 1440 px and 390 px. The site has one look, also for readers
   whose device asks for light or dark.
   Run:  node tests/tools/check_pages.js [folder for screenshots] [page ...] */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path");
const DOCS = path.resolve(__dirname, "../../docs"), shots = process.argv[2] || "", only = process.argv.slice(3);
const reviews = (dir) => fs.readdirSync(path.join(DOCS, dir, "reviews")).filter((n) => /^20/.test(n)).map((n) => `reviews/${n}/`);
const SAME = ["", "indicators/", "indicators/cpi/", "indicators/yield_spread/", "compare/", "time-machine/", "score/", "affects-me/", "world/", "states/", "data/", "methodology/", "about/", "reviews/"];
const NEW = ["prices/", "indicators/household_outlook/", "indicators/bank_credit/", "indicators/policy_rate/"];
const PAGES = [["", ["indicators/nifty/"]], ["us/", NEW], ["ca/", NEW]].filter(([dir]) => fs.existsSync(path.join(DOCS, dir, "index.html")))
  .flatMap(([dir, own]) => [...SAME, ...own, ...reviews(dir)].map((p) => dir + p)).filter((p) => !only.length || only.includes(p || "home"));
const TYPES = { ".html": "text/html", ".svg": "image/svg+xml", ".json": "application/json", ".woff2": "font/woff2", ".css": "text/css", ".js": "text/javascript", ".csv": "text/csv", ".xml": "text/xml", ".ics": "text/calendar" };
const server = http.createServer((q, r) => {
  let f = path.join(DOCS, decodeURIComponent(q.url.split("?")[0])); if (f.endsWith("/") || !path.extname(f)) f = path.join(f, "index.html");
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "content-type": TYPES[path.extname(f)] || "text/plain" }); r.end(b || ""); });
});
const contrastCheck = () => {
  const rgb = (c) => { const m = c.match(/[\d.]+/g).map(Number); return { r: m[0], g: m[1], b: m[2], a: m[3] === undefined ? 1 : m[3] }; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const over = (a, b) => ({ r: a.r * a.a + b.r * (1 - a.a), g: a.g * a.a + b.g * (1 - a.a), b: a.b * a.a + b.b * (1 - a.a), a: 1 });
  const bg = (e) => { const stack = []; for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor); if (c.a > 0) { stack.push(c); if (c.a === 1) break; } }
    let out = { r: 255, g: 255, b: 255, a: 1 }; stack.reverse().forEach((c) => { out = over(c, out); }); return out; };
  const bad = [];
  document.querySelectorAll("body *").forEach((e) => {
    if (e.closest("svg, noscript, [aria-hidden=true], [hidden]") || e.disabled) return;
    if (![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) return;
    const st = getComputedStyle(e), box = e.getBoundingClientRect(); if (st.visibility === "hidden" || !box.width || st.opacity === "0") return;
    const b = bg(e), f = over(rgb(st.color), b), a = lum(f), z = lum(b), ratio = (Math.max(a, z) + 0.05) / (Math.min(a, z) + 0.05);
    const big = parseFloat(st.fontSize) >= 24 || (parseFloat(st.fontSize) >= 18.66 && Number(st.fontWeight) >= 600);
    if (ratio < (big ? 3 : 4.5)) bad.push(`${ratio.toFixed(1)} "${e.textContent.trim().slice(0, 40)}" <${e.tagName.toLowerCase()} class="${e.className}">`);
  });
  return [...new Set(bad)].slice(0, 8);
};
(async () => {
  await new Promise((ok) => server.listen(0, ok));
  const base = `http://localhost:${server.address().port}/`, browser = await chromium.launch(), problems = [];
  const jobs = [];
  for (const p of PAGES) for (const width of [1440, 390]) jobs.push({ p, width });
  async function worker() {
    for (let j; (j = jobs.shift());) {
      const tag = `${j.p || "home"} ${j.width}`, ctx = await browser.newContext({ viewport: { width: j.width, height: 900 } });
      const page = await ctx.newPage();
      page.on("console", (m) => { if (m.type() === "error") problems.push(`${tag}: console: ${m.text()}`); });
      page.on("pageerror", (e) => problems.push(`${tag}: script error: ${e.message}`));
      page.on("response", (r) => { if (r.status() >= 400 && !r.url().includes("favicon")) problems.push(`${tag}: ${r.status()} ${r.url()}`); });
      await page.goto(base + j.p, { waitUntil: "load" });
      await page.waitForTimeout(/states\/$/.test(j.p) ? 2600 : 500);
      const wide = await page.evaluate(() => {
        const w = document.documentElement.clientWidth;
        if (document.documentElement.scrollWidth <= w + 1 && document.body.scrollWidth <= w + 1) return [];
        return [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > w + 1 && !e.closest(".table-wrap, .scroll-x, .low, svg")).slice(0, 4).map((e) => `${e.tagName}.${e.className}`);
      });
      if (wide.length) problems.push(`${tag}: wider than the screen: ${wide.join(", ")}`);
      const cut = await page.evaluate(() => [...document.querySelectorAll(".table-wrap")].filter((w) => w.offsetWidth && w.scrollWidth > w.clientWidth + 2).map((w) => `${w.scrollWidth - w.clientWidth}px: ${(w.querySelector("th") || {}).textContent}`));
      if (cut.length && !/(world|compare)\/$/.test(j.p)) problems.push(`${tag}: table cut off by ${cut.join("; ")}`); // 7 countries and 4 series may scroll
      const fonts = await page.evaluate(() => [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family)); if (!fonts.some((f) => /Chakra/.test(f))) problems.push(`${tag}: the heading font did not load`);
      (await page.evaluate(contrastCheck)).forEach((b) => problems.push(`${tag}: low contrast ${b}`));
      const empty = await page.evaluate(() => [...document.querySelectorAll(".chart-box")].filter((b) => !b.querySelector("svg")).length);
      if (empty) problems.push(`${tag}: ${empty} empty chart(s)`);
      if (shots) await page.screenshot({ path: path.join(shots, `${(j.p || "home").replace(/\//g, "_")}${j.width}.png`), fullPage: true });
      await ctx.close();
    }
  }
  const total = jobs.length;
  await Promise.all([1, 2, 3, 4, 5, 6].map(worker));
  await browser.close(); server.close();
  if (problems.length) { console.log(problems.join("\n")); console.log(`\nFAILED: ${problems.length} problem(s) in ${total} page views`); process.exit(1); }
  console.log(`OK: ${total} page views, no problems`);
})();
