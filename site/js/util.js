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

  /* One tooltip for every [data-tip]. First line is bold. */
  function tooltips() {
    const tip = document.getElementById("tip");
    function show(t, x, y) {
      const [head, ...rest] = t.dataset.tip.split("|");
      tip.innerHTML = "<b>" + esc(head) + "</b>" + rest.map(esc).join("<br>");
      tip.hidden = false;
      const r = tip.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - r.width - 8)) + "px";
      tip.style.top = (y + r.height + 26 > innerHeight ? y - r.height - 12 : y + 16) + "px";
    }
    document.addEventListener("pointermove", (e) => {
      const t = e.target.closest && e.target.closest("[data-tip]");
      if (t) show(t, e.clientX, e.clientY); else tip.hidden = true;
    });
    document.addEventListener("focusin", (e) => {
      const t = e.target.closest("[data-tip]");
      if (t) { const r = t.getBoundingClientRect(); show(t, r.left + 40, r.bottom - 10); } else tip.hidden = true;
    });
    addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });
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

  window.MBB = { reduced, el, esc, onView, showIn, tabs, copy, tooltips, data };
})();
