/* Memetics Wiki: theme, search, menus, contents, sortable tables, random page,
   timeline filters and the bibliography search. No build step, no dependencies. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var esc = function (s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  };

  /* ---- theme ---- */
  var mq = window.matchMedia("(prefers-color-scheme: dark)");
  var theme = function () {
    var t = null;
    try { t = localStorage.getItem("mw_theme"); } catch (e) {}
    return t || (mq.matches ? "dark" : "light");
  };
  var themeIcon = function () {
    var dark = theme() === "dark";
    $$(".theme-toggle").forEach(function (b) {
      b.textContent = dark ? "☀" : "☾";
      b.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
    });
  };
  themeIcon();
  $$(".theme-toggle").forEach(function (b) {
    b.addEventListener("click", function () {
      var next = theme() === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try { localStorage.setItem("mw_theme", next); } catch (e) {}
      themeIcon();
    });
  });

  /* ---- search index (lazy) ---- */
  var indexCbs = [], indexState = 0;
  function withIndex(cb) {
    if (indexState === 2) return cb(window.MW_SEARCH || []);
    indexCbs.push(cb);
    if (indexState === 1) return;
    indexState = 1;
    var s = document.createElement("script");
    s.src = "/search-index.js";
    s.onload = function () { indexState = 2; indexCbs.splice(0).forEach(function (f) { f(window.MW_SEARCH || []); }); };
    document.head.appendChild(s);
  }

  /* ---- search overlay ---- */
  var overlay = $("#searchOverlay");
  if (overlay) {
    var input = $("#searchInput"), results = $("#searchResults"), closeBtn = $("#searchClose");
    var HINT = '<div class="search-hint">Search articles, people, books, MADRU originals and portals. Press Enter to open the first result.</div>';
    var open = function () {
      overlay.classList.add("open");
      overlay.setAttribute("aria-hidden", "false");
      results.innerHTML = '<div class="search-hint">Loading the index…</div>';
      withIndex(function () { run(); });
      setTimeout(function () { input.focus(); }, 10);
    };
    var close = function () { overlay.classList.remove("open"); overlay.setAttribute("aria-hidden", "true"); };
    var run = function () {
      var q = input.value.trim().toLowerCase();
      if (!q) { results.innerHTML = HINT; return; }
      var pool = window.MW_SEARCH || [];
      var scored = [];
      for (var i = 0; i < pool.length; i++) {
        var r = pool[i], t = r.t.toLowerCase(), s = -1;
        if (t === q) s = 0;
        else if (t.indexOf(q) === 0) s = 1;
        else if (t.indexOf(" " + q) !== -1) s = 2;
        else if (t.indexOf(q) !== -1) s = 3;
        else if (r.d && r.d.toLowerCase().indexOf(q) !== -1) s = 4;
        if (s >= 0) scored.push([s + (r.w || 0), t.length, r]);
      }
      scored.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
      var hits = scored.slice(0, 30).map(function (x) { return x[2]; });
      if (!hits.length) {
        results.innerHTML = '<div class="search-empty">No pages match “' + esc(q) + '”. ' +
          '<a href="/bibliography/#q=' + encodeURIComponent(q) + '">Search the bibliography</a> instead.</div>';
        return;
      }
      results.innerHTML = hits.map(function (r) {
        return '<a class="search-result" href="' + esc(r.u) + '"><span class="search-result__k">' + esc(r.k) + '</span>' +
          '<div class="search-result__t">' + esc(r.t) + '</div>' + (r.d ? '<div class="search-result__d">' + esc(r.d) + '</div>' : '') + '</a>';
      }).join("");
    };
    $$(".search-toggle").forEach(function (b) { b.addEventListener("click", open); });
    if (closeBtn) closeBtn.addEventListener("click", close);
    overlay.addEventListener("click", function (e) { if (e.target === overlay) close(); });
    input.addEventListener("input", run);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { var a = $(".search-result", results); if (a) location.href = a.getAttribute("href"); }
    });
    document.addEventListener("keydown", function (e) {
      var tag = (document.activeElement && document.activeElement.tagName) || "";
      if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(tag) && !overlay.classList.contains("open")) { e.preventDefault(); open(); }
      else if (e.key === "Escape" && overlay.classList.contains("open")) close();
    });
  }

  /* ---- main menu dropdown ---- */
  var mbtn = $(".wp-menu-btn"), menu = $("#wpMainMenu");
  var closeMenu = function () { if (menu) { menu.classList.remove("open"); mbtn.setAttribute("aria-expanded", "false"); } };
  if (mbtn && menu) {
    mbtn.addEventListener("click", function (e) {
      e.stopPropagation();
      var o = !menu.classList.contains("open");
      menu.classList.toggle("open", o);
      mbtn.setAttribute("aria-expanded", o ? "true" : "false");
    });
    document.addEventListener("click", function (e) { if (!menu.contains(e.target)) closeMenu(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeMenu(); });
  }

  /* ---- Tools menu ---- */
  document.addEventListener("click", function (e) {
    $$(".wp-tools[open]").forEach(function (d) { if (!d.contains(e.target)) d.removeAttribute("open"); });
    var c = e.target.closest("[data-copy]");
    if (c) {
      var label = c.textContent, text = c.getAttribute("data-copy") || location.href.split("#")[0];
      var done = function () { c.textContent = "Copied"; setTimeout(function () { c.textContent = label; }, 1500); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, done); else done();
    }
    if (e.target.closest("[data-print]")) window.print();
  });

  /* ---- contents: highlight the section in view ---- */
  var toc = $(".wp-toc");
  if (toc) {
    var small = window.matchMedia("(max-width: 1000px)");
    if (small.matches) toc.removeAttribute("open");
    var links = $$("a[href^='#']", toc), map = {};
    links.forEach(function (a) { map[a.getAttribute("href").slice(1)] = a; });
    var heads = $$(".wp-body h2[id], .wp-body h3[id]");
    var onScroll = function () {
      var cur = "top";
      for (var i = 0; i < heads.length; i++) { if (heads[i].getBoundingClientRect().top < 120) cur = heads[i].id; else break; }
      links.forEach(function (a) { a.classList.toggle("active", a === map[cur]); });
    };
    if (heads.length) { window.addEventListener("scroll", onScroll, { passive: true }); onScroll(); }
    links.forEach(function (a) { a.addEventListener("click", function () { if (small.matches) toc.removeAttribute("open"); }); });
  }

  /* ---- sortable tables ---- */
  $$("table.sortable").forEach(function (table) {
    var heads = $$("thead th", table);
    heads.forEach(function (th, col) {
      if (!th.classList.contains("sorter")) return;
      th.tabIndex = 0;
      th.setAttribute("role", "button");
      var sort = function () {
        var dir = th.getAttribute("aria-sort") === "descending" ? "ascending" : "descending";
        heads.forEach(function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", dir);
        var body = table.tBodies[0], rows = Array.prototype.slice.call(body.rows);
        var key = function (r) {
          var c = r.cells[col]; if (!c) return "";
          var v = c.getAttribute("data-sort"); if (v === null) v = c.textContent.trim();
          var n = parseFloat(v);
          return isNaN(n) || !/^-?[\d.]+$/.test(v) ? v.toLowerCase() : n;
        };
        rows.sort(function (a, b) {
          var x = key(a), y = key(b);
          var r = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
          return dir === "ascending" ? r : -r;
        });
        rows.forEach(function (r) { body.appendChild(r); });
      };
      th.addEventListener("click", sort);
      th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
    });
  });

  /* ---- random article ---- */
  var goRandom = function (kind) {
    withIndex(function (pool) {
      var pick = pool.filter(function (r) { return kind === "madru" ? r.k === "MADRU original" : r.a; });
      if (!pick.length) pick = pool.filter(function (r) { return r.k === "MADRU original"; });
      if (pick.length) location.replace(pick[Math.floor(Math.random() * pick.length)].u);
    });
  };
  var rnd = $("[data-random]");
  if (rnd) goRandom(rnd.getAttribute("data-random"));

  /* ---- timeline filter ---- */
  var tl = $(".tl-filter");
  if (tl) {
    var items = $$(".timeline li"), groups = $$(".tl-group");
    tl.addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      $$("button", tl).forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      var t = b.getAttribute("data-topic");
      items.forEach(function (li) { li.hidden = t !== "all" && li.getAttribute("data-topic") !== t; });
      groups.forEach(function (g) { g.hidden = !$$("li", g).some(function (li) { return !li.hidden; }); });
    });
  }

  /* ---- bibliography ---- */
  var bib = $("#bib");
  if (bib) {
    var q = $("#bibQ"), area = $("#bibArea"), core = $("#bibCore"), order = $("#bibSort"), out = $("#bibOut"),
        count = $("#bibCount"), more = $("#bibMore"), works = null, shown = 0, list = [];
    var areas = JSON.parse(bib.getAttribute("data-areas"));
    var render = function () {
      var html = list.slice(shown, shown + 100).map(function (w) {
        var t = w[4] ? '<a href="' + esc(w[4]) + '" rel="noopener" target="_blank">' + esc(w[0]) + '</a>' : esc(w[0]);
        return '<li><span class="bib-t">' + t + '</span><div class="bib-meta">' + (w[2] ? esc(w[2]) + '. ' : '') +
          (w[1] || 'n.d.') + (w[3] ? '. <i>' + esc(w[3]) + '</i>' : '') + '. ' + w[6].map(function (a) { return esc(areas[a] || a); }).join(", ") +
          (w[5] ? '. Cited by ' + w[5].toLocaleString("en-GB") : '') + '.</div></li>';
      }).join("");
      out.insertAdjacentHTML("beforeend", html);
      shown = Math.min(shown + 100, list.length);
      more.hidden = shown >= list.length;
    };
    var apply = function () {
      if (!works) return;
      var s = q.value.trim().toLowerCase(), a = area.value, c = core.checked, o = order.value;
      list = works.filter(function (w) {
        return (!c || w[7]) && (!a || (a.charAt(0) === "-" ? w[6].length > 1 || w[6][0] !== a.slice(1) : w[6].indexOf(a) !== -1)) &&
          (!s || (w[0] + " " + w[2] + " " + w[3]).toLowerCase().indexOf(s) !== -1);
      });
      list.sort(o === "cited" ? function (x, y) { return y[5] - x[5]; } :
                o === "old" ? function (x, y) { return (x[1] || 9999) - (y[1] || 9999); } :
                function (x, y) { return (y[1] || 0) - (x[1] || 0) || y[5] - x[5]; });
      count.textContent = list.length.toLocaleString("en-GB") + (list.length === 1 ? " work" : " works");
      out.innerHTML = ""; shown = 0; render();
      try { history.replaceState(null, "", s || (a && a.charAt(0) !== "-") ? "#" + (s ? "q=" + encodeURIComponent(s) : "") + (a && a.charAt(0) !== "-" ? (s ? "&" : "") + "area=" + a : "") : location.pathname); } catch (e) {}
    };
    var h = location.hash.slice(1).split("&").reduce(function (m, kv) { var p = kv.split("="); if (p[0]) m[p[0]] = decodeURIComponent(p[1] || ""); return m; }, {});
    if (h.q) q.value = h.q;
    if (h.area !== undefined) area.value = h.area;
    [q, area, core, order].forEach(function (el) { el.addEventListener(el === q ? "input" : "change", apply); });
    more.addEventListener("click", render);
    count.textContent = "Loading…";
    fetch("/data/bibliography.min.json").then(function (r) { return r.json(); }).then(function (d) { works = d; apply(); });
  }
})();
