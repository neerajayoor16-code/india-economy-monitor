/* 1. Light or dark. First visit: follow the device. After a click: remember the reader's choice in this browser only.
   2. The Menu button on phones. */
(function () {
  document.documentElement.classList.add("js");  /* lets the style hide the phone menu only when the button works */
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
    /* Phone menu */
    var menu = document.querySelector("[data-menu-toggle]"), panel = document.getElementById("siteMenu");
    if (!menu || !panel) return;
    function show(open) {
      panel.classList.toggle("open", open);
      menu.setAttribute("aria-expanded", String(open));
      menu.textContent = open ? "Close" : "Menu";
    }
    menu.addEventListener("click", function () { show(!panel.classList.contains("open")); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && panel.classList.contains("open")) { show(false); menu.focus(); }
    });
  });
})();
