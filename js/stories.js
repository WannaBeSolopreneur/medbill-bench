/* Story viewer: seven tabs, four beats each. The beats are plain HTML in index.html, so they still read top to bottom without this file. */
(function () {
  "use strict";
  const { tabs, el, count, reduced } = window.MBB;
  const NAMES = ["The visit", "The bill", "The catch", "The impact"], HOLD = [3600, 4600, 5600, 5200];
  const usd = (x) => x.toLocaleString("en-US", { style: "currency", currency: "USD" });

  window.MBB.stories = function () {
    const list = document.getElementById("tale-tabs"), box = document.getElementById("tales");
    const tales = Array.from(box.querySelectorAll(".tale"));
    let now = 0, step = 1, playing = false, timer = 0;

    const steps = el(`<ol class="steps-nav" aria-label="Four steps of this story">${NAMES.map((n, i) => `<li><button type="button" data-step="${i + 1}"><i>${i + 1}</i>${n}</button></li>`).join("")}</ol>`);
    const ctl = el('<div class="tale-ctl"><button type="button" class="btn btn-main" data-act="play"></button><button type="button" class="btn" data-act="next"></button><span aria-live="polite"></span></div>');
    const [play, next, said] = ctl.children;

    tales.forEach((t, i) => {
      const b = document.createElement("button"), id = "tab-" + t.id;
      b.type = "button"; b.id = id; b.textContent = t.dataset.tab;
      b.setAttribute("role", "tab"); b.setAttribute("aria-controls", t.id); b.setAttribute("aria-selected", String(!i));
      b.tabIndex = i ? -1 : 0;
      list.append(b);
      t.setAttribute("role", "tabpanel"); t.setAttribute("aria-labelledby", id); t.tabIndex = 0;
      t.classList.add("staged");
    });

    function go(s) {
      const t = tales[now];
      step = s;
      t.dataset.step = s;
      /* Beat 3 keeps the bill on screen beside the rule. */
      t.querySelectorAll(".beat").forEach((b, i) => { b.hidden = !(i + 1 === s || (s === 3 && i === 1)); });
      steps.querySelectorAll("button").forEach((b, i) => {
        if (i + 1 === s) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
        b.parentNode.classList.toggle("done", i + 1 < s);
      });
      next.textContent = s < 4 ? "Next step" : "Next story";
      said.textContent = `Step ${s} of 4`;
      const n = s === 4 && t.querySelector("[data-from]");
      if (n) count(n, Number(n.dataset.from), Number(n.dataset.to), usd, 1400);
      clearTimeout(timer);
      if (playing) timer = setTimeout(() => (step < 4 ? go(step + 1) : setPlay(false)), HOLD[s - 1]);
    }
    function setPlay(on) {
      playing = on;
      clearTimeout(timer);
      play.textContent = on ? "Pause" : step === 4 ? "Play again" : "Play";
      if (on) go(step === 4 ? 1 : step);
    }
    function show(i) {
      now = i;
      const t = tales[i];
      tales.forEach((x, k) => { x.hidden = k !== i; });
      t.querySelector("header").after(steps);
      t.append(ctl);
      step = 1;
      setPlay(false);
      go(1);
      const b = list.children[i];
      if (list.scrollWidth > list.clientWidth) list.scrollTo({ left: b.offsetLeft - (list.clientWidth - b.offsetWidth) / 2, behavior: reduced ? "auto" : "smooth" });
    }

    tabs(list, (b) => show(Array.from(list.children).indexOf(b)));
    steps.addEventListener("click", (e) => { const b = e.target.closest("[data-step]"); if (b) { setPlay(false); go(Number(b.dataset.step)); play.textContent = step === 4 ? "Play again" : "Play"; } });
    play.addEventListener("click", () => setPlay(!playing));
    next.addEventListener("click", () => {
      if (step < 4) { setPlay(false); go(step + 1); play.textContent = step === 4 ? "Play again" : "Play"; }
      else { list.children[(now + 1) % tales.length].click(); next.focus({ preventScroll: true }); }
    });
    /* Stop the replay when the reader scrolls away. */
    if ("IntersectionObserver" in window) new IntersectionObserver((es) => { if (playing && !es[es.length - 1].isIntersecting) setPlay(false); }).observe(box);

    /* Links such as #tale-knee, from the trap cards or a shared address, open the right tab first. */
    function open(hash) {
      const i = tales.findIndex((t) => "#" + t.id === hash);
      if (i < 0) return false;
      list.children[i].click();
      list.scrollIntoView({ behavior: reduced ? "auto" : "smooth" });
      tales[i].focus({ preventScroll: true });
      return true;
    }
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#tale-"]');
      if (a && !e.metaKey && !e.ctrlKey && open(a.hash)) { e.preventDefault(); if (location.hash !== a.hash) history.pushState(null, "", a.hash); }
    });
    addEventListener("popstate", () => open(location.hash));
    list.hidden = false;
    show(0);
    open(location.hash);
  };
})();
