/* "How does this affect me?" All sums run in the browser. Each result shows its working. */
(function () {
  "use strict";
  var MONEY = typeof window === "undefined" ? null : window.COUNTRY.money;
  var $ = function (id) { return document.getElementById(id); };
  var rs = function (v) { return MONEY.sign + Math.round(v).toLocaleString(MONEY.locale); };
  var pc = function (v, d) { return (v > 0 ? "+" : v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(d === undefined ? 2 : d) + "%"; };

  /* ---- the sums (also used by the tests in tests/tools) ---- */
  var calc = {
    real: function (nominal, inflation) { return ((1 + nominal / 100) / (1 + inflation / 100) - 1) * 100; },
    /* the interest of one month. Canada's fixed mortgages add interest twice a year (Interest Act), so a month is the sixth root of half a year. */
    month: function (annual, twice) { return twice ? Math.pow(1 + annual / 200, 1 / 6) - 1 : annual / 1200; },
    emi: function (p, annual, months, twice) {
      var r = calc.month(annual, twice);
      return r === 0 ? p / months : p * r * Math.pow(1 + r, months) / (Math.pow(1 + r, months) - 1);
    },
    /* months needed to repay with a fixed payment; Infinity when the payment does not even cover the interest */
    monthsFor: function (p, annual, payment) {
      var r = annual / 1200;
      if (r === 0) return p / payment;
      return payment <= p * r ? Infinity : -Math.log(1 - p * r / payment) / Math.log(1 + r);
    },
    monthlySaving: function (target, annual, months) {
      var r = annual / 1200;
      return months <= 0 ? target : r === 0 ? target / months : target * r / (Math.pow(1 + r, months) - 1);
    },
    /* savings with yearly rising spending; returns months, capped at 60 years */
    lasts: function (savings, spend, annual, inflation) {
      var m = 0, bal = savings;
      while (m < 720) {
        var need = spend * Math.pow(1 + inflation / 100, Math.floor(m / 12));
        bal = bal * (1 + annual / 1200) - need;
        if (bal < 0) return m;
        m++;
      }
      return 720;
    },
    /* what the same basket cost a year ago, category by category */
    basket: function (items) {
      var now = 0, before = 0;
      items.forEach(function (x) { now += x.spend; before += x.spend / (1 + x.rate / 100); });
      return { now: now, before: before, rate: before > 0 ? (now / before - 1) * 100 : NaN };
    }
  };
  if (typeof module !== "undefined") { module.exports = calc; return; }
  window.IEMcalc = calc;

  function read(ids) {
    var out = {}, bad = [];
    Object.keys(ids).forEach(function (k) {
      var e = $(ids[k]), v = parseFloat(e.value), min = e.min === "" ? -99 : parseFloat(e.min), max = e.max === "" ? Infinity : parseFloat(e.max);
      if (!isFinite(v) || v < min || v > max) bad.push(e.parentNode.firstChild.textContent.trim());
      out[k] = v;
    });
    return bad.length ? { error: "Check this number: " + bad.join(", ") + "." } : out;
  }
  function put(id, parts) {
    var box = $(id); box.textContent = "";
    if (typeof parts === "string") { var p = document.createElement("p"); p.textContent = parts; box.appendChild(p); return; }
    var s = document.createElement("strong"); s.className = "big"; s.textContent = parts[0]; box.appendChild(s);
    parts.slice(1).forEach(function (t, i, all) {
      var e = document.createElement("p"); e.textContent = t; if (i === all.length - 1) e.className = "working"; box.appendChild(e);
    });
  }
  function run() {
    var a = read({ s: "sal", h: "hike", i: "salInf" });
    if (a.error) put("outSalaried", a.error); else {
      var real = calc.real(a.h, a.i), after = a.s * (1 + a.h / 100), need = a.s * (1 + a.i / 100);
      put("outSalaried", [pc(real) + " in buying power",
        Math.abs(real) < 0.05 ? "Your raise and prices moved together." : real < 0
          ? "Your salary is now " + rs(after) + ", but you need " + rs(need) + " to buy what " + rs(a.s) + " bought a year ago. You are short by " + rs(need - after) + " a " + MONEY.pay + "."
          : "Your salary is now " + rs(after) + ". You need " + rs(need) + " to buy what " + rs(a.s) + " bought a year ago. You gain " + rs(after - need) + " a " + MONEY.pay + ".",
        "Working: (1 + " + a.h + "%) ÷ (1 + " + a.i + "%) − 1 = " + pc(real) + ". Tax is not included."]);
    }
    if ($("ln")) newRate(); else change();
    others();
  }
  /* a loan whose rate follows the central bank: the reader types a change (India) */
  function change() {
    var l = read({ p: "lp", y: "ly", r: "lr", d: "ld" });
    if (l.error || l.r + l.d < 0) put("outLoan", l.error || "The new rate would be below zero. Check the change."); else {
      var n = l.y * 12, e0 = calc.emi(l.p, l.r, n), e1 = calc.emi(l.p, l.r + l.d, n), keep = calc.monthsFor(l.p, l.r + l.d, e0), diff = e1 - e0;
      put("outLoan", [(diff >= 0 ? "+" : "−") + rs(Math.abs(diff)) + " a month",
        MONEY.emi + " goes from " + rs(e0) + " to " + rs(e1) + ". Over " + l.y + " years that is " + rs(Math.abs(diff) * n) + (diff >= 0 ? " more." : " less."),
        keep === Infinity ? "If the bank kept your payment the same, it would no longer cover the interest."
          : "If the bank keeps your payment the same, you pay for about " + Math.abs(Math.round(keep - n)) + (keep >= n ? " more" : " fewer") + " months instead.",
        "Working: EMI = P × r × (1 + r)^n ÷ ((1 + r)^n − 1), with P = " + rs(l.p) + ", n = " + n + " months, r = " + l.r + "% ÷ 12, then " + (l.r + l.d).toFixed(2) + "% ÷ 12."]);
    }
  }
  /* a fixed mortgage: the reader types the old and the new rate (United States: refinance; Canada: renewal) */
  function newRate() {
    var l = read(Object.assign({ p: "lp", y: "ly", r: "lr", n: "ln" }, $("lc") ? { c: "lc" } : {}));
    if (l.error) { put("outLoan", l.error); return; }
    var n = l.y * 12, e0 = calc.emi(l.p, l.r, n, MONEY.twice), e1 = calc.emi(l.p, l.n, n, MONEY.twice), diff = e1 - e0, more = diff >= 0;
    var last = MONEY.twice ? "Over a five-year term that is " + rs(Math.abs(diff) * 60) + (more ? " more." : " less.")
      : diff < 0 ? "The new loan costs " + rs(l.c) + " in fees. The lower payment earns that back in about " + Math.ceil(l.c / -diff) + " months. If you sell the home before that, you lose money." : "The new loan would cost more every month, and " + rs(l.c) + " in fees on top.";
    put("outLoan", [(more ? "+" : "\u2212") + rs(Math.abs(diff)) + " a month", MONEY.emi + " goes from " + rs(e0) + " to " + rs(e1) + ". " + last,
      "Working: payment = P × r × (1 + r)^n ÷ ((1 + r)^n − 1), with P = " + rs(l.p) + " and n = " + n + " months. " + (MONEY.twice
        ? "In Canada interest is added twice a year, so r = (1 + " + l.n + "% ÷ 2)^(1/6) − 1 = " + (calc.month(l.n, true) * 100).toFixed(4) + "% a month." : "r = " + l.r + "% ÷ 12, then " + l.n + "% ÷ 12.") + " Taxes and insurance are not included."]);
  }
  function others() {
    var c = read({ c: "cc", y: "cy", g: "cg", r: "cr" });
    if (c.error) put("outStudent", c.error); else {
      var later = c.c * Math.pow(1 + c.g / 100, c.y), save = calc.monthlySaving(later, c.r, c.y * 12);
      put("outStudent", [rs(later) + " in " + c.y + " years",
        "That is " + rs(later - c.c) + " more than today." + (c.y > 0 ? " To save it in full, put aside about " + rs(save) + " a month." : ""),
        "Working: " + rs(c.c) + " × (1 + " + c.g + "%)^" + c.y + " = " + rs(later) + ". Savings grow at " + c.r + "% a year, added every month."]);
    }
    var b = read({ s: "bs", c: "bc", w: "bw", p: "bp" });
    if (b.error) put("outBusiness", b.error); else {
      var s1 = b.s * (1 + b.p / 100), c1 = b.c * (1 + b.w / 100), m0 = (b.s - b.c) / b.s * 100, m1 = (s1 - c1) / s1 * 100;
      var same = ((b.s - b.c + c1) / b.s - 1) * 100;
      put("outBusiness", ["Margin " + m0.toFixed(1) + "% to " + m1.toFixed(1) + "%",
        "Monthly profit goes from " + rs(b.s - b.c) + " to " + rs(s1 - c1) + ". To keep the same profit in " + MONEY.name + ", raise prices by " + same.toFixed(1) + "%.",
        "Working: sales " + rs(s1) + " − costs " + rs(c1) + " = " + rs(s1 - c1) + ". This assumes you sell the same quantity after the price rise."]);
    }
    var r = read({ s: "rs", m: "rm", i: "ri", f: "rf" });
    if (r.error) put("outRetiree", r.error); else {
      var mo = calc.lasts(r.s, r.m, r.i, r.f), y = Math.floor(mo / 12), rr = calc.real(r.i, r.f);
      put("outRetiree", [mo >= 720 ? "More than 60 years" : "About " + y + " years" + (mo % 12 ? " and " + (mo % 12) + " months" : ""),
        "After inflation, your savings grow " + pc(rr) + " a year. In 10 years, today's " + rs(r.m) + " of spending becomes " + rs(r.m * Math.pow(1 + r.f / 100, 10)) + " a month.",
        "Working: month by month, add " + r.i + "% ÷ 12 interest, then take out your spending. Spending rises " + r.f + "% once a year. Tax is not included."]);
    }
    var v = read({ a: "ia", r: "ir", y: "iy", f: "if" });
    if (v.error) put("outInvestor", v.error); else {
      var nom = v.a * Math.pow(1 + v.r / 100, v.y), today = nom / Math.pow(1 + v.f / 100, v.y), re = calc.real(v.r, v.f);
      put("outInvestor", [pc(re) + " a year after inflation",
        rs(v.a) + " grows to " + rs(nom) + " in " + v.y + " years. In today's money that is " + rs(today) + ".",
        "Working: (1 + " + v.r + "%) ÷ (1 + " + v.f + "%) − 1 = " + pc(re) + ". Real returns move up and down; this uses the same rate every year. Tax is not included."]);
    }
    var items = [].map.call(document.querySelectorAll("#basket input"), function (e) { return { spend: Math.max(0, parseFloat(e.value) || 0), rate: parseFloat(e.dataset.rate), name: e.closest("tr").querySelector("label").textContent }; });
    var k = calc.basket(items), use = $("useMine");
    use.disabled = !(k.now > 0);
    if (!(k.now > 0)) put("outBasket", "Put in at least one amount."); else {
      var top = items.slice().sort(function (x, z) { return z.spend * z.rate / (100 + z.rate) - x.spend * x.rate / (100 + x.rate); })[0], off = parseFloat(document.body.dataset.cpi || $("salInf").defaultValue);
      put("outBasket", ["Your inflation: " + k.rate.toFixed(2) + "%",
        "The official rate is " + off.toFixed(2) + "%. " + (Math.abs(k.rate - off) < 0.05 ? "Yours is about the same." : "Yours is " + Math.abs(k.rate - off).toFixed(2) + " points " + (k.rate > off ? "higher." : "lower.")) + " The biggest part of your rise is " + top.name.toLowerCase() + ".",
        "Working: you spend " + rs(k.now) + " a month now. A year ago the same things cost " + rs(k.before) + ". " + rs(k.now) + " ÷ " + rs(k.before) + " − 1 = " + k.rate.toFixed(2) + "%."]);
      use.onclick = function () {
        document.querySelectorAll("[data-inflation]").forEach(function (e) { e.value = k.rate.toFixed(2); });
        run(); $("tabs").scrollIntoView({ behavior: "smooth", block: "start" });
      };
    }
  }
  function tab(id) {
    var panels = [].slice.call(document.querySelectorAll("[role=tabpanel]")), to = $("p-" + id); if (!to.hidden && panels.filter(function (p) { return !p.hidden; }).length === 1) return;
    window.IEM.smooth(function () { choose(id); }, { stay: window.IEM.below(panels[panels.length - 1]), come: function () { return [to]; } });
  }
  function choose(id) {
    document.querySelectorAll("[data-tab]").forEach(function (b) {
      var on = b.dataset.tab === id; b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1; $("p-" + b.dataset.tab).hidden = !on;
    });
  }
  var tabs = [].slice.call(document.querySelectorAll("[data-tab]"));
  tabs.forEach(function (b, i) {
    b.addEventListener("click", function () { tab(b.dataset.tab); history.replaceState(null, "", "#" + b.dataset.tab); });
    b.addEventListener("keydown", function (e) {
      var d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!d) return;
      var n = tabs[(i + d + tabs.length) % tabs.length]; tab(n.dataset.tab); n.focus();
    });
  });
  document.addEventListener("input", run);
  tab(tabs.some(function (b) { return "#" + b.dataset.tab === location.hash; }) ? location.hash.slice(1) : tabs[0].dataset.tab);
  run();
})();
