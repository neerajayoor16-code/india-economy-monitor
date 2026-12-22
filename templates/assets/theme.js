/* Light or dark. First visit: follow the device. After a click: remember the reader's choice in this browser only. */
(function () {
  var root = document.documentElement, KEY = "iem-theme", saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) { /* private window: follow the device */ }
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function current() { return saved === "light" || saved === "dark" ? saved : media && media.matches ? "dark" : "light"; }
  function apply() {
    root.setAttribute("data-theme", current());
    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) btn.textContent = current() === "dark" ? "Light mode" : "Dark mode";
    document.dispatchEvent(new Event("iem-theme"));
  }
  apply();
  if (media && media.addEventListener) media.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", function () {
    apply();
    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) btn.addEventListener("click", function () {
      saved = current() === "dark" ? "light" : "dark";
      try { localStorage.setItem(KEY, saved); } catch (e) { /* works until the page closes */ }
      apply();
    });
  });
})();
