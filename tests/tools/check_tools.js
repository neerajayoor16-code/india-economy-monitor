/* Uses the tools like a reader would, in every country that has a dashboard, and compares the results with the saved
   data and simple sums.
   Run:  node tests/tools/check_tools.js [words in the name of a test] */
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
const ROOT = path.resolve(__dirname, "../.."), DOCS = path.join(ROOT, "docs");
/* K: what differs by country. saved() reads a number from the history files, so no number is typed here. */
const KINDS = {
  IND: { dir: "", data: "data/", factory: "iip", cpi: "CPI Retail Inflation", event: "2020 lockdown", head: /the lockdown stops the machines/i, story: "COVID-19 lockdown, 2020", off: true, goal: 4, pick: "cpi,usd_inr", fifth: "10-year bond yield", since: "Since 2005", example: "GST",
    pay: ["Rs. 52,500", "Rs. 53,000"], place: "Karnataka", floor: 7, digits: 2, worst: "2020-04", others: [[1, "India"], [4, "Vietnam"], [6, "United States"], [7, "Canada"]] },
  USA: { dir: "us/", data: "data/us/", factory: "factory_output", cpi: "Consumer inflation (CPI)", event: "2020 lockdown", head: /the economy stops in one month/i, story: "COVID-19, 2020", goal: 2, pick: "cpi,exports", fifth: "Housing starts growth", since: "Since 1985", example: "price",
    pay: ["$52,500", "$53,000"], place: "California", floor: 4.5, digits: 1, worst: "2020-04", others: [[1, "United States"], [2, "India"], [7, "Canada"]] },
  CAN: { dir: "ca/", data: "data/ca/", factory: "factory_output", cpi: "Consumer inflation (CPI)", event: "2020 lockdown", head: /the economy stops in one month/i, story: "COVID-19, 2020", goal: 2, pick: "cpi,exports", fifth: "Housing starts growth", since: "Since 1985", example: "price",
    pay: ["$52,500", "$53,000"], place: "Ontario", floor: 2.5, digits: 1, worst: "2020-04", others: [[1, "Canada"], [2, "India"], [7, "United States"]] },
};
/* a signal that some card has today, the rarest kind first: a healthy economy can have no warning at all */
const rare = (site) => ["warn", "watch", "good"].find((k) => site.counts[k]);
const load = (K, f) => JSON.parse(fs.readFileSync(path.join(ROOT, K.data, f), "utf8"));
const saved = (K, key, month) => { const r = fs.readFileSync(path.join(ROOT, K.data, "history", key + ".csv"), "utf8").split("\n").find((x) => x.startsWith(month)), v = +r.split(",")[1]; return (v > 0 ? "+" : v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(1) + "%"; };
const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".json": "application/json", ".woff2": "font/woff2" };
const slide = (page, sel, v) => page.locator(sel).first().evaluate((e, x) => { e.value = x; e.dispatchEvent(new Event("input", { bubbles: true })); }, v);
const btn = (page, name) => page.getByRole("button", { name, exact: true }).first();
/* words and label points that the page paints on its canvases */
const watchInk = (page) => page.addInitScript(() => {
  window.__ink = []; const C = CanvasRenderingContext2D.prototype, f = C.fillText, a = C.arc, g = HTMLCanvasElement.prototype.getContext;
  C.fillText = function (s, ...r) { window.__ink.push(String(s)); if (window.__ink.length > 2000) window.__ink.splice(0, 1500); return f.call(this, s, ...r); };
  C.arc = function (x, y, r, ...z) { if (r === 4.5) window.__spot = [x, y]; return a.call(this, x, y, r, ...z); };
  HTMLCanvasElement.prototype.getContext = function (k, ...z) { return window.__flat && k === "webgl2" ? null : g.call(this, k, ...z); };
});
const ink = (page) => page.evaluate(() => window.__ink.slice(-260).join(" "));
const leaned = async (page, d) => { await page.waitForFunction((x) => { const o = document.querySelector(".stand output"); return o && o.textContent === x + "°"; }, d); await page.waitForTimeout(900); };
const server = http.createServer((q, r) => {
  let f = path.join(DOCS, q.url.split("?")[0]); if (!path.extname(f)) f = path.join(f, "index.html");
  fs.readFile(f, (e, b) => { r.writeHead(e ? 404 : 200, { "content-type": TYPES[path.extname(f)] || "text/plain" }); r.end(b || ""); });
});
const tests = {
  async "score: the browser and Python agree, and the slider moves it"(page, base, browser, site, K) {
    await page.goto(base + "score/");
    assert.strictEqual(await page.evaluate(() => window.iemScore), site.score.score);
    const cpi = page.locator("#wi-cpi"); await cpi.evaluate((e, x) => { e.value = x; e.dispatchEvent(new Event("input", { bubbles: true })); }, K.goal);
    const now = Number(await page.locator("#wiScore").textContent()); assert(now > site.score.score, `inflation of ${K.goal}% must raise the score, got ${now}`);
    await page.getByRole("button", { name: "Back to today's numbers" }).click(); await page.waitForTimeout(700);
    assert.strictEqual(Number(await page.locator("#wiScore").textContent()), site.score.score);
  },
  async "time machine: plays by itself, stops, and April 2020 shows the lockdown"(page, base, browser, site, K) {
    await watchInk(page); await page.goto(base + "time-machine/"); const at = async () => +(await page.locator("[data-range]").inputValue());
    await page.waitForTimeout(700); const one = await at(); await page.waitForTimeout(900); assert((await at()) > one, "it must move by itself");
    await btn(page, "Pause").click(); const two = await at(); await page.waitForTimeout(500); assert.strictEqual(await at(), two, "the button must stop it");
    await btn(page, K.event).click(); await page.waitForFunction((m) => location.hash.includes("a=" + m), K.worst);
    const t = await page.locator("main").innerText(); assert(K.head.test(t), "the headline of the event"); for (const k of [K.factory, "exports"]) assert(t.includes(saved(K, k, K.worst)), `${k} of April 2020: ${saved(K, k, K.worst)}`); assert(/Apr 2020: Contraction/.test(t)); assert(t.includes(K.story));
    if (K.off) assert((await ink(page)).includes("Off the sheet"), "the plotter must say that the pen stops at the edge");
    const url = page.url(); await page.goto("about:blank"); await page.goto(url); assert((await page.locator("main").innerText()).includes(K.story), "the address must hold the month, so it can be shared");
    await page.selectOption("#mB", "2009-01"); assert(page.url().includes("b=2009-01")); assert((await page.locator("#table").innerText()).includes("Jan 2009"));
    assert.strictEqual(await page.locator("#table tbody tr").count(), await page.evaluate(() => SERIES.length), "every series has a row, also without a number");
  },
  async "compare: at most four series, and the address keeps the choice"(page, base, browser, site, K) {
    await page.goto(base + "compare/#s=" + K.pick + "&y=10");
    assert.strictEqual(await page.locator(".chart-box svg").count(), 2);
    for (const n of ["GDP growth", "Unemployment rate"]) await page.getByRole("button", { name: n, exact: true }).click();
    assert.strictEqual(await page.locator(".chart-box svg").count(), 4);
    const fifth = page.getByRole("button", { name: K.fifth, exact: true });
    if (await fifth.isEnabled()) await fifth.click();
    assert.strictEqual(await page.locator(".chart-box svg").count(), 4, "a fifth chart must not appear");
  },
  async "compare: moving over one chart reads the same month in all"(page, base, browser, site, K) {
    await page.goto(base + "compare/#s=" + K.pick + "&y=5");
    const box = await page.locator(".chart-box svg").first().boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    const reads = await page.locator(".chart-read").allInnerTexts(); const months = reads.map((r) => (r.match(/[A-Z][a-z]{2} \d{4}/) || [])[0]);
    assert(months[0] && months[0] === months[1], `months differ: ${reads}`); assert(!reads[0].includes("latest"));
  },
  async "calculators: raise, wrong input, and own basket"(page, base, browser, site, K) {
    await page.goto(base + "affects-me/");
    await page.fill("#salInf", "6"); await page.fill("#sal", "50000"); await page.fill("#hike", "5");
    let t = await page.locator("#outSalaried").innerText(); assert(t.includes("−0.94%"), t); assert(K.pay.every((x) => t.includes(x)), t);
    await page.fill("#hike", ""); t = await page.locator("#outSalaried").innerText(); assert(/Check this number/.test(t), "an empty box must say so, not show NaN");
    for (const b of await page.locator("main .chip, [role=tab]").all()) { await b.click(); assert(!/NaN|Infinity|undefined/.test(await page.locator("main").innerText()), await b.innerText()); }
    const requests = []; page.on("request", (r) => requests.push(r.url())); await page.locator("input.spend").first().fill("99999"); assert.deepStrictEqual(requests, [], "typed numbers must not leave the browser");
  },
  async "one look: the same colours for a device in light and in dark mode"(page, base, browser, site, K) {
    const seen = []; for (const colorScheme of ["light", "dark"]) { const c = await browser.newContext({ colorScheme }), p = await c.newPage(); await p.goto(base); seen.push(await p.evaluate(() => getComputedStyle(document.body).backgroundColor)); await c.close(); }
    assert.deepStrictEqual(seen, ["rgb(13, 57, 112)", "rgb(13, 57, 112)"]);
  },
  async "phone menu: closed at first, opens to every page, closes with Escape"(page, base, browser, site, K) {
    for (const p of ["", "world/", "about/"]) {
      await page.setViewportSize({ width: 360, height: 800 }); await page.goto(base + p);
      const btn = page.locator("[data-menu-toggle]"), links = page.locator("#siteMenu nav a");
      assert.strictEqual(await links.first().isVisible(), false); await btn.click();
      assert.strictEqual(await btn.getAttribute("aria-expanded"), "true");
      const boxes = await Promise.all((await links.all()).map((l) => l.boundingBox())); assert.strictEqual(boxes.length, K.dir ? 10 : 9);
      boxes.forEach((b) => assert(b && b.height >= 44 && b.x >= 0 && b.x + b.width <= 360, `link outside the screen or too small on ${p}: ${JSON.stringify(b)}`));
      await page.keyboard.press("Escape"); assert.strictEqual(await links.first().isVisible(), false);
      assert.strictEqual(await btn.evaluate((e) => e === document.activeElement), true);
      await btn.click(); await links.filter({ hasText: "Health score" }).click(); assert(page.url().endsWith("/score/"));
    }
    await page.setViewportSize({ width: 981, height: 800 }); assert.strictEqual(await page.locator("[data-menu-toggle]").isVisible(), false);
    for (const p of ["", "score/"]) { await page.goto(base + p); assert(await page.locator("#siteMenu nav").evaluate((n) => n.scrollWidth <= n.clientWidth), "links must fit on one line when there is no button"); }
    const ctx = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 800 } }), q = await ctx.newPage();
    await q.goto(base); assert(await q.locator("#siteMenu nav a").last().isVisible(), "without JavaScript the links must show"); await ctx.close();
  },
  async "home: filters and search count right"(page, base, browser, site, K) {
    await page.goto(base); const cards = page.locator(".ind-card:visible"); assert.strictEqual(await cards.count(), 16);
    for (const k of ["good", "watch", "warn", "nodata"]) if (site.counts[k]) { await page.locator(`[data-signal-filter=${k}]`).click(); assert.strictEqual(await cards.count(), site.counts[k], k); assert((await page.locator("#resultsCount").innerText()).includes(`Showing ${site.counts[k]} of 16`)); }
    await page.locator("[data-signal-filter=all]").click(); await page.fill("#indicatorSearch", "zzz"); assert.strictEqual(await cards.count(), 0); await btn(page, "Show all 16").click(); assert.strictEqual(await cards.count(), 16);
    await page.fill("#indicatorSearch", K.example); assert((await cards.count()) >= 1); assert((await cards.allInnerTexts()).some((x) => x.toLowerCase().includes(K.example.toLowerCase())));
  },
  async "home: a card opens its explanation, with next, previous, arrow keys and Escape"(page, base, browser, site, K) {
    await page.goto(base); const box = page.locator("#indicatorModal"), title = page.locator("#indTitle"), list = load(K, "indicators.json");
    await page.locator(".ind-card").first().click(); assert.strictEqual(await title.textContent(), list[0].name);
    for (const i of list) { const t = await box.innerText(); for (const k of ["value", "summary", "plainEnglishDefinition", "whyItMatters", "everydayIndianExample", "goodOrBadVerdict", "signalLabel"]) assert(t.includes(i[k]), `${i.name}: ${k} is missing`); assert(await box.getByRole("link", { name: "History chart and source" }).getAttribute("href") === `./indicators/${i.key}/`); await btn(page, "Next").click(); }
    assert.strictEqual(await title.textContent(), list[0].name, "after the last one comes the first"); await page.keyboard.press("ArrowLeft"); assert.strictEqual(await title.textContent(), list[15].name); assert.strictEqual(await page.locator("#indCount").innerText(), "16 of 16");
    await page.keyboard.press("Escape"); assert.strictEqual(await box.evaluate((e) => e.open), false);
    await page.locator(`[data-signal-filter=${rare(site)}]`).click(); await page.locator(".ind-card:visible").first().click(); assert.strictEqual(await page.locator("#indCount").innerText(), `1 of ${site.counts[rare(site)]}`, "with a filter, next stays inside the filter"); await page.keyboard.press("Escape");
    await page.locator(".big-gauge").click(); assert.strictEqual(await title.textContent(), K.cpi);
  },
  async "home: the chart switches, the cycle explains each phase, the text is copied"(page, base, browser, site, K) {
    const c = await browser.newContext({ viewport: { width: 1280, height: 900 }, permissions: ["clipboard-read", "clipboard-write"] }), p = await c.newPage(); await p.goto(base);
    await p.getByRole("button", { name: "OECD leading index", exact: true }).click(); assert(/OECD leading index, [A-Z][a-z]{2} \d{4}/.test(await p.locator(".chart-read").first().innerText())); await btn(p, K.since).click(); assert.strictEqual(await p.locator("#homeChart svg").count(), 1);
    for (const k of ["recovery", "slowdown", "contraction", "expansion"]) { await p.locator(`[data-phase=${k}]`).click(); assert.strictEqual(await p.locator("[data-phase-panel]:visible").getAttribute("data-phase-panel"), k); }
    await btn(p, "Copy WhatsApp summary").click(); await p.waitForSelector("#toast:visible"); assert.strictEqual(await p.evaluate(() => navigator.clipboard.readText()), site.whatsapp); await btn(p, "How to read this").click(); assert(await p.locator("#guideModal").evaluate((e) => e.open)); await c.close();
  },
  async "globe: opens from the menu on any page, turns, and shows the numbers of the table"(page, base, browser, site, K) {
    await page.goto(base + "world/"); const table = await page.locator("main table").first().evaluate((t) => [...t.tBodies[0].rows].map((r) => [...r.cells].map((c) => c.childNodes[0].textContent.trim())));
    await page.goto(base + "score/"); await page.locator("#siteMenu a", { hasText: "Globe" }).click(); const d = page.locator("#globe"), c = d.locator("canvas"); await page.waitForTimeout(1800); assert(page.url().endsWith("/score/"), "it opens over the page");
    const pic = () => c.evaluate((e) => e.toDataURL()), a = await pic(), b = await c.boundingBox(); await page.mouse.move(b.x + 200, b.y + 250); await page.mouse.down(); await page.mouse.move(b.x + 380, b.y + 270, { steps: 6 }); await page.mouse.up(); await page.waitForTimeout(200); assert.notStrictEqual(await pic(), a, "dragging must turn it");
    for (const row of table) { await d.getByRole("button", { name: row[0], exact: true }).click(); for (const [k, n] of K.others) { await d.getByRole("button", { name: n, exact: true }).click(); assert.strictEqual(await d.locator(".big").innerText(), row[k], `${row[0]}, ${n}`); } }
    await page.keyboard.press("Escape"); assert.strictEqual(await d.evaluate((e) => e.open), false);
  },
  async "states: list, map and slider agree; drag down faces the reader"(page, base, browser, site, K) {
    const values = load(K, "extras.json").states.values, all = Object.values(values); await watchInk(page); await page.goto(base + "states/"); await leaned(page, 46);
    assert.strictEqual(await page.locator("#states .row").count(), all.length); assert.deepStrictEqual((await page.locator("#states .row b").allInnerTexts()).map(parseFloat), all.slice().sort((a, b) => b - a));
    await page.locator("#states .row", { hasText: K.place }).first().click(); await page.waitForTimeout(300); { const v = (await page.locator("#states .row", { hasText: K.place }).first().locator("b").innerText()); assert((await ink(page)).includes(`${K.place} ${v}`), "the flag on the model"); }
    const c = page.locator("#states canvas"), deg = async () => parseInt(await page.locator(".stand output").innerText()), pull = async (dx, dy) => { const b = await c.boundingBox(), x = b.x + b.width / 2, y = b.y + b.height / 2; await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + dx, y + dy, { steps: 6 }); await page.mouse.up(); await page.waitForTimeout(120); };
    await pull(0, 200); assert.strictEqual(await deg(), 90); await pull(0, -400); assert.strictEqual(await deg(), 10); await btn(page, "Face the map to me").click(); await leaned(page, 90);
    const rows = page.locator("#states .row"), b = await c.boundingBox(), n = await rows.count(); for (let i = 0; i < n; i += 5) { await rows.nth(i).evaluate((e) => { window.__spot = null; e.click(); }); await page.waitForFunction(() => window.__spot); const name = await rows.nth(i).locator(".n").innerText(), s = await page.evaluate(() => window.__spot); await rows.nth((i + 9) % n).evaluate((e) => e.click()); await page.mouse.move(2, 2); await page.mouse.click(b.x + s[0], b.y + s[1]); assert.strictEqual(await page.locator("[data-name]").innerText(), name, "a click on the map"); }
    await slide(page, "[data-floor]", K.floor); assert((await page.locator("[data-count]").innerText()).startsWith(`${all.filter((v) => v >= K.floor).length} of ${all.length}`));
  },
  async "states: without 3D graphics the page says so and shows a flat map"(page, base, browser, site, K) {
    await watchInk(page); await page.addInitScript(() => { window.__flat = true; }); await page.goto(base + "states/"); await page.waitForSelector("#states .st"); assert((await page.locator("#states").innerText()).includes("cannot draw in 3D"));
  },
  async "nothing moves for readers who turned motion off"(page, base, browser, site, K) {
    const c = await browser.newContext({ reducedMotion: "reduce", viewport: { width: 1280, height: 900 } }); for (const [u, s] of [["states/", "#states canvas"], ["time-machine/", "#plot"]]) { const p = await c.newPage(); await p.goto(base + u); await p.waitForTimeout(1500); const pic = () => p.locator(s).evaluate((e) => e.toDataURL()), a = await pic(); await p.waitForTimeout(500); assert.strictEqual(await pic(), a, u); await p.close(); } await c.close();
  },
  async "fast clicks: nothing is left half-way, and every chart shows what its button says"(page, base, browser, site, K) {
    const calm = () => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && a.effect && a.effect.getTiming().iterations !== Infinity).length), press = (sel) => page.locator(sel).first().evaluate((e) => e.click());
    await page.goto(base); for (let n = 0; n < 4; n++) for (const k of ["good", rare(site), "all", "watch"]) await press(`[data-signal-filter=${k}]`); await press(`[data-signal-filter=${rare(site)}]`);
    for (let n = 0; n < 3; n++) for (const i of [2, 3, 4, 1]) { await press(`#lines button:nth-child(${i})`); await press(`#spans button:nth-child(${(i % 3) + 1})`); } await press("#lines button:nth-child(2)"); await page.waitForTimeout(900);
    assert.strictEqual(await page.locator(".ind-card:visible").count(), site.counts[rare(site)]); assert.strictEqual(await calm(), 0, "every movement must end"); assert.strictEqual(await page.locator("#homeChart .data-line").count(), 1, "no second line may stay"); assert(await page.locator("#homeChart .data-line").evaluate((e) => getComputedStyle(e).visibility === "visible"));
    assert((await page.locator(".chart-read").first().innerText()).includes("GDP growth")); for (const c of await page.locator(".ind-card:visible, .step-head:visible").all()) assert.strictEqual(await c.evaluate((e) => getComputedStyle(e).transform), "none");
    await page.setViewportSize({ width: 1100, height: 900 }); await page.waitForTimeout(300); assert((await page.locator(".chart-read").first().innerText()).includes("GDP growth"), "a new window size must not bring an old line back"); assert.strictEqual(await page.locator("#homeChart .data-line").count(), 1);
    await page.goto(base + "compare/#s=cpi&y=5"); for (let n = 0; n < 3; n++) for (const i of [1, 3, 6]) await press(`#picks button:nth-child(${i})`); for (const y of [2, 0, 10]) await press(`#ranges [data-years="${y}"]`); await page.waitForTimeout(700);
    assert.deepStrictEqual(await page.locator("#charts h3").allInnerTexts(), await page.evaluate(() => state.keys.map((k) => byKey[k].name))); assert.strictEqual(await page.locator("#charts .data-line").count(), await page.locator("#charts .card").count());
    await page.locator("details summary").click(); await page.waitForSelector("#table thead"); const head = await page.locator("#table thead th").allInnerTexts(); assert.deepStrictEqual(head.slice(1), await page.locator("#charts h3").allInnerTexts(), "the table follows the choice"); await press("#picks [aria-pressed=true]"); assert.strictEqual(await page.locator("#table thead th").count(), head.length - 1);
    while (await page.locator("#picks [aria-pressed=true]").count()) await press("#picks [aria-pressed=true]"); assert((await page.locator("#charts").innerText()).includes("Choose at least one")); await press("#picks button:nth-child(2)"); assert.strictEqual(await page.locator("#charts .card").count(), 1); assert.strictEqual(await page.locator("#charts .note").count(), 0);
  },
  async "windows: Next stays under the pointer, and the page is usable at once after closing"(page, base, browser, site, K) {
    await page.goto(base); await page.locator(".ind-card").first().click(); await page.waitForTimeout(400); const y = [], next = btn(page, "Next"); for (let n = 0; n < 16; n++) { y.push(Math.round((await page.locator("#indicatorModal .box-foot").boundingBox()).y)); await next.click(); } assert.strictEqual(new Set(y).size, 1, `the button moved: ${[...new Set(y)]}`);
    await page.locator("#indicatorModal [data-close]").click(); await page.locator("[data-signal-filter=good]").click({ timeout: 1500 }); assert.strictEqual(await page.locator(".ind-card:visible").count(), site.counts.good); await page.waitForTimeout(400); assert.strictEqual(await page.locator("#indicatorModal").isVisible(), false);
  },
  async "phone: the globe opens without a frame through its title"(page, base, browser, site, K) {
    await page.setViewportSize({ width: 393, height: 740 }); await page.goto(base); await page.locator("[data-menu-toggle]").focus(); await page.keyboard.press("Enter"); await page.locator("#siteMenu [data-globe]").focus(); await page.keyboard.press("Enter"); await page.waitForTimeout(1500);
    assert.strictEqual(await page.evaluate(() => document.activeElement.id), "globe", "the window takes the focus, not one of its parts"); assert.strictEqual(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle), "none");
    const c = await page.locator("#globe canvas").boundingBox(), h = await page.locator("#globe h2").boundingBox(); assert(h.y - (c.y + c.height) >= 12, `the title needs space above it: ${h.y - c.y - c.height}`);
  },
  async "country switch: every page leads to the same page of the other country, or to its home page"(page, base, browser, site, K, live) {
    for (const [p, same] of [["", true], ["score/", true], ["states/", true], ["methodology/", true], [`indicators/${K.factory}/`, false]]) {
      await page.goto(base + p); const links = page.locator(".places a"); assert.strictEqual(await links.count(), live.length); assert.strictEqual(await page.locator(".places a[aria-current]").count(), 1);
      for (let n = 0; n < live.length; n++) { const u = new URL(await links.nth(n).getAttribute("href"), page.url()); const want = "/" + live[n].dir + (same || live[n] === K ? p : ""); assert([want, "/" + live[n].dir].includes(u.pathname) && (!same || u.pathname === want), `${p}: ${u.pathname}`); assert.strictEqual((await page.request.get(u.href)).status(), 200); }
    }
    for (const width of [360, 1000, 1440]) { await page.setViewportSize({ width, height: 800 }); await page.goto(base); for (const l of await page.locator(".places a").all()) { const b = await l.boundingBox(); assert(b && b.height >= 44 && b.x >= 0 && b.x + b.width <= width, `${width}: ${JSON.stringify(b)}`); } }
  },
  async "without JavaScript the numbers are still there"(page, base, browser, site, K) {
    const ctx = await browser.newContext({ javaScriptEnabled: false }), p = await ctx.newPage();
    await p.goto(base + "indicators/cpi/"); assert.strictEqual(await p.locator("#historyChart svg").count(), 1);
    await p.goto(base + "score/"); assert((await p.locator("main").innerText()).includes(String(site.score.score)));
    await p.goto(base); assert.strictEqual(await p.locator(".ind-card:visible").count(), 16); await p.locator(".ind-card").first().click(); assert(p.url().includes("/indicators/"), "a card must lead to its page"); await p.goto(base + "states/"); assert.strictEqual(await p.locator("main table tbody tr").count(), Object.keys(load(K, "extras.json").states.values).length); await ctx.close();
  },
};
(async () => {
  await new Promise((ok) => server.listen(0, ok));
  const root = `http://localhost:${server.address().port}/`, browser = await chromium.launch(), live = Object.values(KINDS).filter((K) => fs.existsSync(path.join(DOCS, K.dir, "index.html"))); let failed = 0;
  const only = process.argv[2] ? new RegExp(process.argv[2]) : /./, queue = live.flatMap((K) => Object.entries(tests).map(([n, f]) => [`${K.dir || "in/"} ${n}`, f, K])).filter(([n]) => only.test(n));
  const one = async ([name, fn, K]) => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: "light" }), page = await ctx.newPage(); page.setDefaultTimeout(15000);
    const errors = []; page.on("pageerror", (e) => errors.push(e.message));
    try { await fn(page, root + K.dir, browser, load(K, "site.json"), K, live); assert.deepStrictEqual(errors, []); console.log("ok    ", name); }
    catch (e) { failed++; console.log("FAILED", name, "\n       ", e.message.split("\n").slice(0, 9).join("\n        ")); }
    await ctx.close();
  };
  await Promise.all([1, 2, 3, 4, 5, 6].map(async () => { while (queue.length) await one(queue.shift()); }));
  await browser.close(); server.close(); console.log(failed ? `\n${failed} FAILED` : "\nall passed"); process.exit(failed ? 1 : 0);
})();
