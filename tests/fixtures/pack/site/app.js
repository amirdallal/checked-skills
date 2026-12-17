// The marketplace page's search, filters and copy buttons. The page is complete without this file: every skill is
// in the HTML. This only hides cards that do not match, and shows the controls it drives. No network calls except
// skills.json from this same site, no storage, no cookies.
(function () {
  "use strict";
  var controls = document.querySelector("[data-controls]");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  // A suite frame, or a plain grid, inside a category: hidden with its last matching card, like a category.
  var sections = Array.prototype.slice.call(document.querySelectorAll(".cat"));
  var suites = Array.prototype.slice.call(document.querySelectorAll(".suite-group, .cat > .grid"));
  var input = document.getElementById("q");
  var count = document.getElementById("count");
  var empty = document.querySelector(".empty");
  var catButtons = Array.prototype.slice.call(document.querySelectorAll(".chips .chip"));
  var belowButton = document.querySelector("button[data-below]");
  var state = { q: "", cat: "", below: false };
  var text = {};

  // Search text per card: from skills.json when it loads, else from the card itself.
  cards.forEach(function (c) {
    var frame = c.closest && c.closest(".suite-group");  // a member's card no longer names its suite: its frame does
    text[c.id] = (c.textContent + (frame ? " " + frame.querySelector(".suite-label").textContent : "")).toLowerCase();
  });
  if (window.fetch) {
    fetch("skills.json").then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
      if (!d) return;
      d.skills.forEach(function (s) {
        var id = "skill-" + s.name;
        if (!(id in text)) return;
        text[id] = [s.name, s.purpose, s.category_title, s.suite_title || "", s.plugin, s.needs,
          s.label || "no v3 result", s.never.join(" ")].join(" ").toLowerCase();
      });
      apply();
    }).catch(function () {});
  }

  function matches(c) {
    if (state.cat && c.getAttribute("data-cat") !== state.cat) return false;
    if (state.below && c.getAttribute("data-below") !== "1") return false;
    var words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    // Each word must start a word on the card ("sign" finds sign-off-check, not "design").
    return words.every(function (w) { return (" " + text[c.id]).indexOf(" " + w) >= 0 || startsPart(c.id, w); });
  }

  function startsPart(id, w) {
    var core = w.replace(/[^a-z0-9]+/g, "");
    if (!core) return false;  // punctuation or non-Latin only: the plain " word" check above decides
    return text[id].split(/[^a-z0-9]+/).some(function (p) { return p.indexOf(core) === 0; });
  }

  function apply() {
    var shown = 0;
    cards.forEach(function (c) {
      var ok = matches(c);
      c.hidden = !ok;
      if (ok) shown += 1;
    });
    var filtered = state.q || state.cat || state.below;
    suites.forEach(function (g) { g.hidden = !g.querySelector(".card:not([hidden])"); });
    sections.forEach(function (s) {
      var n = s.querySelectorAll(".card:not([hidden])").length, badge = s.querySelector(".n");
      var total = badge.getAttribute("data-total");
      s.hidden = n === 0;
      badge.textContent = filtered && String(n) !== total ? n + " of " + total : total;
    });
    count.textContent = filtered ? "Showing " + shown + " of " + cards.length + " skills."
      : "Showing all " + cards.length + " skills.";
    empty.hidden = shown > 0;
  }

  function press(button, on) { button.setAttribute("aria-pressed", on ? "true" : "false"); }

  catButtons.forEach(function (b) {
    b.addEventListener("click", function () {
      state.cat = b.getAttribute("data-cat");
      catButtons.forEach(function (x) { press(x, x === b); });
      apply();
      reveal(b);  // a tap does not focus a button in every browser
    });
  });
  belowButton.addEventListener("click", function () {
    state.below = !state.below;
    press(belowButton, state.below);
    apply();
  });
  input.addEventListener("input", function () { state.q = input.value.trim(); apply(); });
  document.querySelector("[data-clear]").addEventListener("click", function () {
    state = { q: "", cat: "", below: false };
    input.value = "";
    catButtons.forEach(function (x) { press(x, x.getAttribute("data-cat") === ""); });
    press(belowButton, false);
    apply();
    input.focus();
  });

  // Copy buttons: the command stays on the page as text either way.
  var copyStatus = document.getElementById("copy-status");
  function copied(button, ok) {
    ok = !!ok;
    button.textContent = ok ? "Copied" : "Select it";
    button.classList.toggle("done", ok);
    copyStatus.textContent = ok ? "Copied: " + button.getAttribute("data-copy")
      : "Could not copy: the command is selected, copy it with your keyboard.";
    setTimeout(function () { button.textContent = "Copy"; button.classList.remove("done"); }, 2000);
  }
  Array.prototype.slice.call(document.querySelectorAll(".copy")).forEach(function (b) {
    b.hidden = false;
    b.addEventListener("click", function () {
      var value = b.getAttribute("data-copy");
      function select() {
        var range = document.createRange(), sel = window.getSelection();
        range.selectNodeContents(b.previousElementSibling);
        sel.removeAllRanges();
        sel.addRange(range);
      }
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(value).then(function () { copied(b, true); },
          function () { select(); copied(b, false); });
      } else {
        select();
        copied(b, document.execCommand && document.execCommand("copy"));
      }
    });
  });

  // On a phone the categories scroll sideways (style.css): fade the side that has more, and keep the focused or
  // pressed button in view. Smooth only when the reader has not asked for reduced motion.
  var row = document.querySelector(".chips");
  var still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function edges() {
    var more = [];
    if (row.scrollLeft > 2) more.push("start");
    if (row.scrollLeft + row.clientWidth < row.scrollWidth - 2) more.push("end");
    row.setAttribute("data-more", more.join(" "));
  }
  row.addEventListener("scroll", edges, { passive: true });
  window.addEventListener("resize", edges);
  function reveal(b) {
    if (row.scrollWidth > row.clientWidth && b.scrollIntoView) {
      b.scrollIntoView({ block: "nearest", inline: "nearest", behavior: still ? "auto" : "smooth" });
    }
  }
  row.addEventListener("focusin", function (ev) { reveal(ev.target); });

  controls.hidden = false;
  // The bar's real height (its chips wrap), for the scroll padding in style.css: nothing focused may sit under it.
  function pad() { document.documentElement.style.setProperty("--controls-h", controls.offsetHeight + "px"); }
  pad();
  if (window.ResizeObserver) { new ResizeObserver(pad).observe(controls); } else { window.addEventListener("resize", pad); }
  // Browsers scroll to a focused element only when it is off screen, so one already on screen can sit under the bar.
  // Bring it into view here, at once and inside the scroll padding; the browser's own focus scroll then has no work.
  // Keyboard focus only: moving the page under a pressed mouse button would lose the click.
  var keyboard = false;
  document.addEventListener("keydown", function (ev) { if (ev.key === "Tab") { keyboard = true; } }, true);
  document.addEventListener("pointerdown", function () { keyboard = false; }, true);
  document.addEventListener("mousedown", function () { keyboard = false; }, true);
  document.addEventListener("focusin", function (ev) {
    var el = ev.target;
    if (!keyboard || !el.scrollIntoView || getComputedStyle(controls).position !== "sticky") { return; }
    var bar = controls.getBoundingClientRect(), stuck = bar.top <= 0 && !controls.contains(el);
    var r = el.getBoundingClientRect(), top = stuck ? bar.bottom : 0;
    if (r.top >= top && r.bottom <= window.innerHeight) { return; }
    try { el.scrollIntoView({ block: "nearest", behavior: "instant" }); } catch (e) { el.scrollIntoView({ block: "nearest" }); }
  });
  edges();
  var start = window.URLSearchParams ? new URLSearchParams(window.location.search).get("q") : null;
  if (start) { input.value = start; state.q = start.trim(); }
  apply();
})();
