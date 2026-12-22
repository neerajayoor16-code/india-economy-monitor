/* Uses the tools like a reader would and compares the results with data/site.json and simple sums.
   Run:  node tests/tools/check_tools.js */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
const ROOT = path.resolve(__dirname, "../.."), DOCS = path.join(ROOT, "docs"), site = JSON.parse(fs.readFileSync(path.join(ROOT, "data/site.json"), "utf8"));
const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript" };
const server = http.createServer((q, r) => {
  let f = path.join(DOCS, q.url.split("?")[0]); if (!path.extname(f)) f = path.join(f, "index.html");
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "content-type": TYPES[path.extname(f)] || "text/plain" }); r.end(b || ""); });
});
const tests = {
  async "score: the browser and Python agree, and the slider moves it"(page, base) {
    await page.goto(base + "score/");
    assert.strictEqual(await page.evaluate(() => window.iemScore), site.score.score);
    const cpi = page.locator("#wi-cpi"); await cpi.evaluate((e) => { e.value = 4; e.dispatchEvent(new Event("input", { bubbles: true })); });
    const now = Number(await page.locator("#wiScore").textContent()); assert(now > site.score.score, `inflation of 4% must raise the score, got ${now}`);
    await page.getByRole("button", { name: "Back to today's numbers" }).click();
    assert.strictEqual(Number(await page.locator("#wiScore").textContent()), site.score.score);
  },
  async "time machine: April 2020 shows the lockdown"(page, base) {
    await page.goto(base + "time-machine/");
    await page.getByRole("button", { name: "2020 lockdown" }).click();
    const t = await page.locator("main").innerText();
    assert(t.includes("-57.3%") || t.includes("−57.3%"), "factory output of April 2020 is -57.3%"); assert(/Contraction/.test(t)); assert(/COVID-19 lockdown, 2020/.test(t));
    assert(page.url().includes("2020-04"), "the address must hold the month, so it can be shared");
    const url = page.url(); await page.goto("about:blank"); await page.goto(url); assert((await page.locator("main").innerText()).includes("COVID-19 lockdown, 2020"));
  },
  async "compare: at most four series, and the address keeps the choice"(page, base) {
    await page.goto(base + "compare/#s=cpi,usd_inr&y=10");
    assert.strictEqual(await page.locator(".chart-box svg").count(), 2);
    for (const n of ["GDP growth", "Unemployment rate"]) await page.getByRole("button", { name: n, exact: true }).click();
    assert.strictEqual(await page.locator(".chart-box svg").count(), 4);
    const fifth = page.getByRole("button", { name: "10-year bond yield", exact: true });
    if (await fifth.isEnabled()) await fifth.click();
    assert.strictEqual(await page.locator(".chart-box svg").count(), 4, "a fifth chart must not appear");
  },
  async "compare: moving over one chart reads the same month in all"(page, base) {
    await page.goto(base + "compare/#s=cpi,usd_inr&y=5");
    const box = await page.locator(".chart-box svg").first().boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    const reads = await page.locator(".chart-read").allInnerTexts(); const months = reads.map((r) => (r.match(/[A-Z][a-z]{2} \d{4}/) || [])[0]);
    assert(months[0] && months[0] === months[1], `months differ: ${reads}`); assert(!reads[0].includes("latest"));
  },
  async "calculators: raise, wrong input, and own basket"(page, base) {
    await page.goto(base + "affects-me/");
    await page.fill("#salInf", "6"); await page.fill("#sal", "50000"); await page.fill("#hike", "5");
    let t = await page.locator("#outSalaried").innerText(); assert(t.includes("-0.94%"), t); assert(t.includes("Rs. 52,500") && t.includes("Rs. 53,000"), t);
    await page.fill("#hike", ""); t = await page.locator("#outSalaried").innerText(); assert(/Check this number/.test(t), "an empty box must say so, not show NaN");
    for (const b of await page.locator(".chip, [role=tab]").all()) { await b.click(); assert(!/NaN|Infinity|undefined/.test(await page.locator("main").innerText()), await b.innerText()); }
    const requests = []; page.on("request", (r) => requests.push(r.url())); await page.locator("input.spend").first().fill("99999"); assert.deepStrictEqual(requests, [], "typed numbers must not leave the browser");
  },
  async "dark mode: the button works, is remembered, and follows to other pages"(page, base) {
    await page.goto(base); await page.locator("[data-theme-toggle]").click();
    assert.strictEqual(await page.evaluate(() => document.documentElement.dataset.theme), "dark");
    await page.goto(base + "world/"); assert.strictEqual(await page.evaluate(() => document.documentElement.dataset.theme), "dark");
  },
  async "phone menu: closed at first, opens to every page, closes with Escape"(page, base, browser) {
    for (const p of ["", "world/", "hi/"]) {
      await page.setViewportSize({ width: 360, height: 800 }); await page.goto(base + p);
      const btn = page.locator("[data-menu-toggle]"), links = page.locator("#siteMenu nav a");
      assert.strictEqual(await links.first().isVisible(), false); await btn.click();
      assert.strictEqual(await btn.getAttribute("aria-expanded"), "true");
      const boxes = await Promise.all((await links.all()).map((l) => l.boundingBox())); assert.strictEqual(boxes.length, 9);
      boxes.forEach((b) => assert(b && b.height >= 44 && b.x >= 0 && b.x + b.width <= 360, `link outside the screen or too small on ${p}: ${JSON.stringify(b)}`));
      await page.locator("[data-theme-toggle]").click();
      await page.keyboard.press("Escape"); assert.strictEqual(await links.first().isVisible(), false);
      assert.strictEqual(await btn.evaluate((e) => e === document.activeElement), true);
      await btn.click(); await links.filter({ hasText: "Health score" }).click(); assert(page.url().endsWith("/score/"));
    }
    await page.setViewportSize({ width: 861, height: 800 }); assert.strictEqual(await page.locator("[data-menu-toggle]").isVisible(), false);
    for (const p of ["", "score/"]) { await page.goto(base + p); assert(await page.locator("#siteMenu nav").evaluate((n) => n.scrollWidth <= n.clientWidth), "links must fit on one line when there is no button"); }
    const ctx = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 800 } }), q = await ctx.newPage();
    await q.goto(base); assert(await q.locator("#siteMenu nav a").last().isVisible(), "without JavaScript the links must show"); await ctx.close();
  },
  async "home: the insufficient-data link filters the cards; every card opens"(page, base) {
    await page.goto(base);
    if (site.counts.nodata) { await page.locator(".hero-note [data-score-filter=nodata]").click(); assert.strictEqual(await page.locator(".ind-card:visible").count(), site.counts.nodata); }
    await page.goto(base); const n = await page.locator(".ind-card").count(); assert.strictEqual(n, 16);
    await page.locator(".ind-card").first().click(); await page.waitForTimeout(300); assert(await page.getByRole("link", { name: "History chart and source" }).isVisible());
  },
  async "states: a tile says its name, also with the keyboard"(page, base) {
    await page.goto(base + "states/"); const tile = page.locator(".tile-map button", { hasText: "KA" }); await tile.focus(); await page.keyboard.press("Enter");
    assert(/Karnataka.*\d\.\d\d%/.test(await page.locator("#tileRead").innerText())); assert.strictEqual(await page.locator(".tile-map button").count(), 36);
  },
  async "without JavaScript the numbers are still there"(page, base, browser) {
    const ctx = await browser.newContext({ javaScriptEnabled: false }), p = await ctx.newPage();
    await p.goto(base + "indicators/cpi/"); assert.strictEqual(await p.locator("#historyChart svg").count(), 1);
    await p.goto(base + "score/"); assert((await p.locator("main").innerText()).includes(String(site.score.score))); await ctx.close();
  },
};
(async () => {
  await new Promise((ok) => server.listen(0, ok));
  const base = `http://localhost:${server.address().port}/`, browser = await chromium.launch(); let failed = 0;
  await Promise.all(Object.entries(tests).map(async ([name, fn]) => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: "light" }), page = await ctx.newPage(); page.setDefaultTimeout(8000);
    const errors = []; page.on("pageerror", (e) => errors.push(e.message));
    try { await fn(page, base, browser); assert.deepStrictEqual(errors, []); console.log("ok    ", name); }
    catch (e) { failed++; console.log("FAILED", name, "\n       ", e.message.split("\n").slice(0, 4).join("\n        ")); }
    await ctx.close();
  }));
  await browser.close(); server.close(); console.log(failed ? `\n${failed} FAILED` : "\nall passed"); process.exit(failed ? 1 : 0);
})();
