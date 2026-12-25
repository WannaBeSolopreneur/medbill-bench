/* The five looping pictures in "Why bills go wrong". CSS does the motion. This file runs a loop only while it is on screen. */
(function () {
  "use strict";
  const { reduced } = window.MBB;

  window.MBB.minis = function () {
    const all = Array.from(document.querySelectorAll("#minis .mini")), toggle = document.getElementById("mini-toggle"), flip = document.getElementById("flip");
    flip.addEventListener("click", () => {
      const over = !flip.classList.contains("over") && !(reduced && !flip.classList.contains("set"));
      flip.classList.add("set");                       // the reader took over, so the automatic peek stops
      flip.classList.toggle("over", over);
      flip.setAttribute("aria-pressed", String(over));
    });
    if (reduced || !("IntersectionObserver" in window)) return;

    let paused = false;
    const seen = new Set();
    const sync = () => all.forEach((m) => m.classList.toggle("run", seen.has(m) && !paused));
    const io = new IntersectionObserver((es) => {
      es.forEach((e) => (e.isIntersecting ? seen.add(e.target) : seen.delete(e.target)));
      sync();
    }, { threshold: 0.35 });
    all.forEach((m) => io.observe(m));
    toggle.hidden = false;
    toggle.addEventListener("click", () => { paused = !paused; toggle.textContent = paused ? "Play animations" : "Pause animations"; sync(); });
  };
})();
