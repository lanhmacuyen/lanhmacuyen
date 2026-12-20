/* Lãnh Mặc Uyên — Client behaviour & 4-Layer Transitions. Vanilla JS, zero dependencies. */
(function () {
  "use strict";
  var doc = document.documentElement;
  var body = document.body;
  var root = body.getAttribute("data-root") || "./";
  var page = body.getAttribute("data-page") || "";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var supportsVT = typeof document.startViewTransition === "function";

  function get(k, d) { try { var v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function json(k, d) { try { return JSON.parse(get(k, "")) || d; } catch (e) { return d; } }
  function norm(s) { return (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase(); }

  /* ========================================================================
     1. Theme Engine + Layer 2 Circular Ink-Spread Morph Transition
     ======================================================================== */
  var THEMES = ["paper", "night", "light"];
  var THEME_LABEL = { paper: "Giấy cũ", night: "Đêm", light: "Sáng" };
  var THEME_COLOR = { paper: "#DBC39E", night: "#12100E", light: "#F6F3EC" };
  var themeMeta = document.querySelector('meta[name="theme-color"]');

  function applyTheme(t) {
    if (THEMES.indexOf(t) < 0) t = "paper";
    doc.setAttribute("data-theme", t);
    set("lmu:theme:v2", t);
    if (themeMeta) themeMeta.setAttribute("content", THEME_COLOR[t]);
    var b = document.getElementById("theme-btn");
    if (b) {
      var lbl = b.querySelector(".lbl");
      if (lbl) lbl.textContent = THEME_LABEL[t];
    }
    document.querySelectorAll("[data-theme-set]").forEach(function (el) {
      el.setAttribute("aria-pressed", el.getAttribute("data-theme-set") === t ? "true" : "false");
    });
  }

  function switchTheme(nextTheme, triggerEl, evt) {
    var cur = doc.getAttribute("data-theme") || "paper";
    if (nextTheme === cur) return;
    if (!supportsVT || reduceMotion) {
      applyTheme(nextTheme);
      return;
    }
    var x = window.innerWidth / 2;
    var y = 32;
    if (evt && typeof evt.clientX === "number" && (evt.clientX > 0 || evt.clientY > 0)) {
      x = evt.clientX;
      y = evt.clientY;
    } else if (triggerEl && triggerEl.getBoundingClientRect) {
      var r = triggerEl.getBoundingClientRect();
      x = r.left + r.width / 2;
      y = r.top + r.height / 2;
    }
    var endRadius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );
    doc.classList.add("theme-morph");
    var vt;
    try {
      vt = document.startViewTransition(function () { applyTheme(nextTheme); });
    } catch (e) {
      doc.classList.remove("theme-morph");
      applyTheme(nextTheme);
      return;
    }
    vt.ready.then(function () {
      doc.animate(
        {
          clipPath: [
            "circle(0px at " + x + "px " + y + "px)",
            "circle(" + endRadius + "px at " + x + "px " + y + "px)"
          ]
        },
        {
          duration: 540,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          pseudoElement: "::view-transition-new(root)"
        }
      );
    }).catch(function () {});
    vt.finished.finally(function () {
      doc.classList.remove("theme-morph");
    });
  }

  applyTheme(doc.getAttribute("data-theme") || "paper");

  var themeBtn = document.getElementById("theme-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", function (e) {
      var cur = doc.getAttribute("data-theme") || "paper";
      var next = THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length];
      switchTheme(next, themeBtn, e);
    });
  }
  document.querySelectorAll("[data-theme-set]").forEach(function (el) {
    el.addEventListener("click", function (e) {
      switchTheme(el.getAttribute("data-theme-set"), el, e);
    });
  });

  /* ========================================================================
     2. Layer 1 — Book-Cover Shared Element VT & Smooth Fallback Page Leave
     ======================================================================== */
  window.addEventListener("pageshow", function () {
    body.classList.remove("is-leaving");
    document.querySelectorAll(".book .vt-active-cover, .hero-cover .vt-active-cover").forEach(function (el) {
      el.classList.remove("vt-active-cover");
    });
  });

  var supportsMpaVT = !!(window.CSS && CSS.supports && CSS.supports("view-transition-name: test") && "onpagereveal" in window);

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    var href = a.getAttribute("href") || "";
    if (!href || href.charAt(0) === "#" || a.target === "_blank" || a.hasAttribute("download") || a.getAttribute("aria-disabled") === "true") return;
    if (a.origin && a.origin !== location.origin) return;

    /* Tag clicked book cover for smooth shared-element morph into Story page */
    if (!reduceMotion && a.classList.contains("book")) {
      document.querySelectorAll(".vt-active-cover").forEach(function (c) { c.classList.remove("vt-active-cover"); });
      var cov = a.querySelector(".cover");
      if (cov) cov.classList.add("vt-active-cover");
    }

    /* Graceful page-leave fade only for browsers without native MPA View Transitions */
    if (!reduceMotion && !supportsMpaVT && a.href !== location.href) {
      e.preventDefault();
      body.classList.add("is-leaving");
      setTimeout(function () { location.href = a.href; }, 135);
    }
  });

  /* ========================================================================
     3. Layer 3 — Tactile 3D Book-Cover Tilt & Pointer Foil Sheen
     ======================================================================== */
  var canHover = !window.matchMedia || window.matchMedia("(any-hover: hover)").matches;
  if (canHover && !reduceMotion) {
    document.querySelectorAll(".cover[data-tilt]").forEach(function (cov) {
      if (cov.closest(".row-series")) return;
      var target = cov.closest(".book") || cov;
      var raf = 0;
      var lx = 0, ly = 0;

      function renderTilt() {
        raf = 0;
        var rect = cov.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        var px = Math.max(-0.5, Math.min(0.5, (lx - rect.left) / rect.width - 0.5));
        var py = Math.max(-0.5, Math.min(0.5, (ly - rect.top) / rect.height - 0.5));
        cov.style.setProperty("--rx", (-py * 10.5).toFixed(2) + "deg");
        cov.style.setProperty("--ry", (px * 12.5).toFixed(2) + "deg");
        cov.style.setProperty("--mx", ((px + 0.5) * 100).toFixed(1) + "%");
        cov.style.setProperty("--my", ((py + 0.5) * 100).toFixed(1) + "%");
      }

      function onEnter(e) {
        if (e && e.pointerType === "touch") return;
        cov.classList.add("is-tilting");
      }
      function onMove(e) {
        if (e && e.pointerType === "touch") return;
        lx = e.clientX;
        ly = e.clientY;
        if (!raf) raf = requestAnimationFrame(renderTilt);
      }
      function onLeave() {
        if (raf) { cancelAnimationFrame(raf); raf = 0; }
        cov.classList.remove("is-tilting");
        cov.style.setProperty("--rx", "0deg");
        cov.style.setProperty("--ry", "0deg");
      }
      target.addEventListener("pointerenter", onEnter);
      target.addEventListener("mouseenter", onEnter);
      target.addEventListener("pointermove", onMove, { passive: true });
      target.addEventListener("mousemove", onMove, { passive: true });
      target.addEventListener("pointerleave", onLeave);
      target.addEventListener("mouseleave", onLeave);
    });
  }

  /* ========================================================================
     4. Layer 4 — Staggered Scroll-Reveal (Zero-Flash Below-the-Fold Observer)
     ======================================================================== */
  var revealObserver = null;
  if (!reduceMotion && "IntersectionObserver" in window) {
    doc.classList.add("js-motion");
    var revealEls = Array.prototype.slice.call(document.querySelectorAll("[data-reveal]"));
    var vh = window.innerHeight || 900;
    revealObserver = new IntersectionObserver(function (entries) {
      var batch = 0;
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        el.style.setProperty("--d", Math.min(batch * 45, 320) + "ms");
        batch++;
        el.classList.remove("is-pending");
        el.classList.add("is-revealed");
        revealObserver.unobserve(el);
      });
    }, { rootMargin: "0px 0px -28px 0px", threshold: 0.04 });

    revealEls.forEach(function (el) {
      var rect = el.getBoundingClientRect();
      if (rect.top > vh * 0.96) {
        el.classList.add("is-pending");
        revealObserver.observe(el);
      } else {
        el.classList.add("is-revealed");
      }
    });
  }

  /* ---- 18+ gate ---- */
  var gateOk = document.getElementById("gate-ok");
  if (gateOk) {
    gateOk.addEventListener("click", function () { set("lmu:18", "1"); doc.removeAttribute("data-gate"); });
    if (doc.hasAttribute("data-gate")) gateOk.focus();
  }

  /* ---- Search ---- */
  var sBox = document.getElementById("search");
  var sIdx = null;
  function openSearch() {
    if (!sBox) return;
    sBox.hidden = false;
    var q = document.getElementById("q");
    q.focus();
    if (!sIdx) {
      fetch(root + "assets/search.json").then(function (r) { return r.json(); }).then(function (d) {
        d.forEach(function (e) { e._n = norm(e.t + " " + (e.a || "") + " " + (e.s || "")); });
        sIdx = d; runSearch();
      });
    }
  }
  function closeSearch() { if (sBox) sBox.hidden = true; }
  function runSearch() {
    var out = document.getElementById("results");
    var q = norm(document.getElementById("q").value.trim());
    out.innerHTML = "";
    if (!sIdx || !q) return;
    var hits = sIdx.filter(function (e) { return e._n.indexOf(q) > -1; }).slice(0, 12);
    if (!hits.length) { out.innerHTML = '<li class="empty">Không tìm thấy kết quả.</li>'; return; }
    hits.forEach(function (e) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = root + e.u;
      var t = document.createElement("span"); t.className = "t"; t.textContent = e.t;
      var k = document.createElement("span"); k.className = "k"; k.textContent = e.k;
      a.appendChild(t); a.appendChild(k); li.appendChild(a); out.appendChild(li);
    });
  }
  document.querySelectorAll("[data-open-search]").forEach(function (b) { b.addEventListener("click", openSearch); });
  document.querySelectorAll("[data-close-search]").forEach(function (b) { b.addEventListener("click", closeSearch); });
  if (sBox) {
    sBox.addEventListener("click", function (e) { if (e.target === sBox) closeSearch(); });
  }
  var qEl = document.getElementById("q");
  if (qEl) qEl.addEventListener("input", runSearch);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { closeSearch(); closePanel(); }
    var tag = (e.target.tagName || "").toLowerCase();
    if (e.key === "/" && tag !== "input" && tag !== "textarea") { e.preventDefault(); openSearch(); }
  });

  /* ---- Resume links (home hero + story page) ---- */
  var resume = document.querySelector("[data-resume-slug]");
  if (resume) {
    var rs = resume.getAttribute("data-resume-slug");
    var prog = json("lmu:p:" + rs, null);
    if (prog && prog.n) {
      resume.href = root + "truyen/" + rs + "/" + prog.n + "/";
      resume.textContent = "Tiếp tục đọc, chương " + prog.n;
    }
  }
  if (page === "story") {
    var slug = body.getAttribute("data-slug");
    var read = json("lmu:r:" + slug, []);
    document.querySelectorAll("[data-ch]").forEach(function (el) {
      if (read.indexOf(parseInt(el.getAttribute("data-ch"), 10)) > -1) el.classList.add("is-read");
    });
  }

  /* ---- Library filters ---- */
  if (page === "library") {
    var cards = Array.prototype.slice.call(document.querySelectorAll("#shelf .book"));
    var state = { q: "", genre: "", status: "", format: "", series: "", sort: "new" };
    var shelf = document.getElementById("shelf");
    var firstFilterPass = true;
    function applyFilters() {
      var shown = 0;
      cards.forEach(function (c) {
        var ok = true;
        if (state.q && norm(c.getAttribute("data-search")).indexOf(norm(state.q)) < 0) ok = false;
        if (state.genre && ("|" + c.getAttribute("data-genres") + "|").indexOf("|" + state.genre + "|") < 0) ok = false;
        if (state.status && c.getAttribute("data-status") !== state.status) ok = false;
        if (state.format && c.getAttribute("data-format") !== state.format) ok = false;
        if (state.series && c.getAttribute("data-series") !== state.series) ok = false;
        c.hidden = !ok;
        if (ok) {
          shown++;
          if (!firstFilterPass) {
            c.classList.remove("is-pending");
            c.classList.add("is-revealed");
            if (revealObserver) revealObserver.unobserve(c);
          }
        }
      });
      var sorted = cards.slice().sort(function (a, b) {
        if (state.sort === "az") return norm(a.getAttribute("data-title")).localeCompare(norm(b.getAttribute("data-title")));
        if (state.sort === "long") return +b.getAttribute("data-words") - +a.getAttribute("data-words");
        if (state.sort === "old") return a.getAttribute("data-date").localeCompare(b.getAttribute("data-date"));
        return b.getAttribute("data-date").localeCompare(a.getAttribute("data-date"));
      });
      sorted.forEach(function (c) { shelf.appendChild(c); });
      document.getElementById("count").textContent = shown + " tác phẩm";
      document.getElementById("empty").hidden = shown !== 0;
      firstFilterPass = false;
    }
    document.getElementById("f-q").addEventListener("input", function (e) { state.q = e.target.value; applyFilters(); });
    ["status", "format", "series", "sort"].forEach(function (k) {
      document.getElementById("f-" + k).addEventListener("change", function (e) { state[k] = e.target.value; applyFilters(); });
    });
    document.querySelectorAll(".chip").forEach(function (ch) {
      ch.addEventListener("click", function () {
        state.genre = ch.getAttribute("data-genre");
        document.querySelectorAll(".chip").forEach(function (o) { o.setAttribute("aria-pressed", o === ch ? "true" : "false"); });
        applyFilters();
      });
    });
    applyFilters();
  }

  /* ---- Reader ---- */
  var panel = document.getElementById("rpanel");
  var panelBtn = document.getElementById("rset");
  function closePanel() { if (panel && !panel.hidden) { panel.hidden = true; panelBtn.setAttribute("aria-expanded", "false"); } }
  if (page === "chapter") {
    var size = parseInt(get("lmu:rs", "19"), 10);
    function applySize(n) {
      size = Math.max(16, Math.min(26, n));
      doc.style.setProperty("--read-size", size + "px");
      set("lmu:rs", String(size));
      var o = document.getElementById("size-out"); if (o) o.textContent = size;
    }
    function applyFont(f) {
      doc.setAttribute("data-rfont", f === "sans" ? "sans" : "serif");
      set("lmu:rf", f);
      document.querySelectorAll("[data-font-set]").forEach(function (el) {
        el.setAttribute("aria-pressed", el.getAttribute("data-font-set") === f ? "true" : "false");
      });
    }
    applySize(size); applyFont(get("lmu:rf", "serif"));
    document.getElementById("size-up").addEventListener("click", function () { applySize(size + 1); });
    document.getElementById("size-down").addEventListener("click", function () { applySize(size - 1); });
    document.querySelectorAll("[data-font-set]").forEach(function (el) {
      el.addEventListener("click", function () { applyFont(el.getAttribute("data-font-set")); });
    });
    panelBtn.addEventListener("click", function () {
      var open = panel.hidden;
      panel.hidden = !open;
      panelBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (e) {
      if (!panel.hidden && !panel.contains(e.target) && !panelBtn.contains(e.target)) closePanel();
    });

    var slug2 = body.getAttribute("data-slug");
    var n = parseInt(body.getAttribute("data-n"), 10);
    var bar = document.getElementById("progress");
    var rbar = document.getElementById("rbar");
    var lastY = 0, ticking = false, marked = false;
    var saved = json("lmu:p:" + slug2, null);
    if (saved && saved.n === n && saved.pct > 0.02 && saved.pct < 0.97 && !location.hash) {
      var y = saved.pct * (document.documentElement.scrollHeight - window.innerHeight);
      window.scrollTo(0, y);
    }
    function onScroll() {
      var max = document.documentElement.scrollHeight - window.innerHeight;
      var pct = max > 0 ? Math.min(1, window.scrollY / max) : 1;
      bar.style.transform = "scaleX(" + pct + ")";
      var dy = window.scrollY - lastY;
      if (Math.abs(dy) > 6) { rbar.classList.toggle("is-hidden", dy > 0 && window.scrollY > 120); lastY = window.scrollY; }
      set("lmu:p:" + slug2, JSON.stringify({ n: n, pct: Math.round(pct * 1000) / 1000 }));
      set("lmu:last", JSON.stringify({ slug: slug2, n: n, title: body.getAttribute("data-story-title") }));
      if (pct > 0.92 && !marked) {
        marked = true;
        var r = json("lmu:r:" + slug2, []);
        if (r.indexOf(n) < 0) { r.push(n); set("lmu:r:" + slug2, JSON.stringify(r)); }
      }
      ticking = false;
    }
    window.addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
    onScroll();
    document.addEventListener("keydown", function (e) {
      if (e.target.tagName === "INPUT" || e.metaKey || e.ctrlKey || e.altKey) return;
      var link = null;
      if (e.key === "ArrowLeft") link = document.querySelector(".ch-nav .prev:not([aria-disabled])");
      if (e.key === "ArrowRight") link = document.querySelector(".ch-nav .next:not([aria-disabled])");
      if (link) location.href = link.href;
    });
  }
})();
