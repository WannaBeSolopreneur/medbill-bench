/* Method story. Wide screens: visuals move into one sticky stage. Small screens: each visual stays under its text. */
(function () {
  "use strict";
  const { reduced, onView } = window.MBB;

  window.MBB.method = function (cms) {
    const story = document.getElementById("story"), stage = document.getElementById("story-stage");
    const steps = Array.from(story.querySelectorAll(".step")), visuals = steps.map((s) => s.querySelector(".step-visual"));
    const wide = window.matchMedia("(min-width: 901px)");

    function go(i) {
      steps.forEach((s, k) => s.classList.toggle("now", k === i));
      visuals.forEach((v, k) => { v.classList.toggle("now", k === i); v.classList.toggle("past", k < i); });
    }
    function layout() {
      const on = wide.matches && !reduced;
      story.classList.toggle("sticky", on);
      visuals.forEach((v, k) => { (on ? stage : steps[k]).append(v); v.classList.toggle("inline", !on); });
    }
    function track() {
      if (!story.classList.contains("sticky")) return;
      const mid = innerHeight / 2;
      let best = 0, gap = Infinity;
      steps.forEach((s, k) => { const r = s.getBoundingClientRect(), g = Math.abs((r.top + r.bottom) / 2 - mid); if (g < gap) { gap = g; best = k; } });
      go(best);
    }
    layout(); go(0); track();
    wide.addEventListener("change", () => { layout(); track(); });
    addEventListener("scroll", track, { passive: true });

    story.querySelectorAll("[data-count]").forEach((n) => {
      const to = cms[n.dataset.count];
      n.textContent = to.toLocaleString("en-US");
      if (reduced) return;
      onView(n, () => {
        const t0 = performance.now();
        (function tick(t) {
          const p = Math.min(1, Math.max(0, (t - t0) / 1300));
          n.textContent = Math.round(to * (1 - Math.pow(1 - p, 4))).toLocaleString("en-US");
          if (p < 1) requestAnimationFrame(tick);
        })(t0);
      });
    });
  };
})();
