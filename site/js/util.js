/* Shared helpers. Everything hangs off window.MBB so the page also works from file://. */
(function () {
  "use strict";
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function el(html) {
    const t = document.createElement("template");
    t.innerHTML = html.trim();
    return t.content.firstElementChild;
  }
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

  /* Run once when an element scrolls into view. */
  function onView(node, fn, margin) {
    if (reduced || !("IntersectionObserver" in window)) return fn(node);
    const io = new IntersectionObserver((es) => es.forEach((e) => {
      if (e.isIntersecting) { io.disconnect(); fn(node); }
    }), { rootMargin: margin || "0px 0px -12% 0px" });
    io.observe(node);
  }
  const showIn = (node) => onView(node, () => requestAnimationFrame(() => node.classList.add("in")));

  /* Arrow-key tabs. */
  function tabs(list, pick) {
    const all = () => Array.from(list.querySelectorAll('[role="tab"]'));
    function select(b, focus) {
      all().forEach((x) => { x.setAttribute("aria-selected", x === b); x.tabIndex = x === b ? 0 : -1; });
      if (focus) b.focus();
      pick(b);
    }
    list.addEventListener("click", (e) => { const b = e.target.closest('[role="tab"]'); if (b) select(b); });
    list.addEventListener("keydown", (e) => {
      const t = all(), i = t.indexOf(document.activeElement);
      const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: t.length - 1 }[e.key];
      if (to === undefined || i < 0) return;
      e.preventDefault();
      select(t[(to + t.length) % t.length], true);
    });
  }

  async function copy(text, button) {
    const old = button.textContent;
    try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; }
    catch (e) { button.textContent = "Select the text to copy"; }
    setTimeout(() => { button.textContent = old; }, 1800);
  }

  /* One tooltip for chart marks ([data-tip], first line bold) and glossary terms ([data-g], text from the glossary drawer).
     Opens on hover, keyboard focus or tap. Closes on Escape, a tap elsewhere, or scroll. */
  function tooltips() {
    const tip = document.getElementById("tip"), SEL = "[data-tip],[data-g]";
    let now = null, pinned = false, timer = 0, downOn = null;
    document.querySelectorAll("[data-g]").forEach((b) => b.setAttribute("aria-describedby", "g-" + b.dataset.g));

    function show(t, x, y) {
      clearTimeout(timer);
      if (t !== now) {
        let head, rest;
        if (t.dataset.g) {
          const dd = document.getElementById("g-" + t.dataset.g);
          if (!dd) return;
          head = dd.previousElementSibling.textContent; rest = [dd.textContent];
        } else [head, ...rest] = t.dataset.tip.split("|");
        tip.innerHTML = "<b>" + esc(head) + "</b>" + rest.map(esc).join("<br>");
        now = t; pinned = false;
      }
      tip.hidden = false;
      const r = tip.getBoundingClientRect(), b = t.getBoundingClientRect(), term = !!t.dataset.g;
      const left = term ? b.left + b.width / 2 - r.width / 2 : x + 14;
      const top = term ? (b.top - r.height - 8 > 70 ? b.top - r.height - 8 : b.bottom + 8) : (y + r.height + 26 > innerHeight ? y - r.height - 12 : y + 16);
      tip.style.left = Math.max(8, Math.min(left, innerWidth - r.width - 8)) + "px";
      tip.style.top = Math.max(8, top) + "px";
    }
    function hide() { clearTimeout(timer); tip.hidden = true; now = null; pinned = false; }
    const find = (e) => e.target.closest && e.target.closest(SEL);

    document.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse") return;
      const t = find(e);
      if (t) { if (!pinned || t !== now) show(t, e.clientX, e.clientY); }
      else if (now && !pinned) { if (tip.contains(e.target)) clearTimeout(timer); else { clearTimeout(timer); timer = setTimeout(hide, 140); } }
    });
    document.addEventListener("focusin", (e) => {
      const t = find(e);
      if (t && t !== now) { const r = t.getBoundingClientRect(); show(t, r.left + 40, r.bottom - 10); } else if (!t) hide();
    });
    document.addEventListener("focusout", () => { if (!pinned) hide(); });
    document.addEventListener("pointerdown", () => { downOn = pinned ? now : null; }, true);
    document.addEventListener("click", (e) => {
      const t = find(e);
      if (t) { if (downOn === t) hide(); else { show(t, e.clientX, e.clientY); pinned = true; } }
      else if (!tip.contains(e.target)) hide();
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && now) hide(); });
    addEventListener("scroll", hide, { passive: true });
  }

  /* Count a number up or down inside an element. */
  function count(node, from, to, show, ms) {
    cancelAnimationFrame(node._raf || 0);
    if (reduced || from === to) { node.textContent = show(to); return; }
    const t0 = performance.now();
    (function tick(t) {
      const p = Math.min(1, Math.max(0, (t - t0) / (ms || 800))), k = 1 - Math.pow(1 - p, 3);
      node.textContent = show(p < 1 ? from + (to - from) * k : to);
      if (p < 1) node._raf = requestAnimationFrame(tick);
    })(t0);
  }

  /* Fresh JSON when served, the bundled copy on file:// or when the load fails. */
  async function data() {
    if (location.protocol === "file:") return window.MBB_FALLBACK;
    try {
      const r = await fetch("data/leaderboard.json", { cache: "no-cache" });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      return d.v2 && d.v3 && d.dispute && d.cms ? d : window.MBB_FALLBACK;
    } catch (e) { return window.MBB_FALLBACK; }
  }

  window.MBB = { reduced, el, esc, onView, showIn, tabs, copy, tooltips, count, data };
})();
