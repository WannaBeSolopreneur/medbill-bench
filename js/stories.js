/* Story viewer. The stories are plain HTML in index.html, so they still read top to bottom without this file. */
(function () {
  "use strict";
  const { tabs } = window.MBB;

  window.MBB.stories = function () {
    const list = document.getElementById("tale-tabs"), nav = document.getElementById("tale-nav"), count = document.getElementById("tale-count");
    const tales = Array.from(document.querySelectorAll("#tales .tale"));
    let now = 0;
    tales.forEach((t, i) => {
      const b = document.createElement("button"), id = "tab-" + t.id;
      b.type = "button"; b.id = id; b.textContent = t.dataset.tab;
      b.setAttribute("role", "tab"); b.setAttribute("aria-controls", t.id); b.setAttribute("aria-selected", String(!i));
      b.tabIndex = i ? -1 : 0;
      list.append(b);
      t.setAttribute("role", "tabpanel"); t.setAttribute("aria-labelledby", id); t.tabIndex = 0; t.hidden = !!i;
    });
    function show(i) {
      now = i;
      tales.forEach((t, k) => { t.hidden = k !== i; t.classList.toggle("swap", k === i); });
      count.textContent = "Story " + (i + 1) + " of " + tales.length;
      const b = list.children[i];
      if (list.scrollWidth > list.clientWidth) list.scrollTo({ left: b.offsetLeft - (list.clientWidth - b.offsetWidth) / 2, behavior: window.MBB.reduced ? "auto" : "smooth" });
    }
    tabs(list, (b) => show(Array.from(list.children).indexOf(b)));
    nav.addEventListener("click", (e) => {
      const b = e.target.closest("[data-go]");
      if (!b) return;
      list.children[(now + Number(b.dataset.go) + tales.length) % tales.length].click();
      const top = document.getElementById("tales").getBoundingClientRect().top;
      if (top < 72) scrollBy({ top: top - 150, behavior: window.MBB.reduced ? "auto" : "smooth" });
    });
    /* Links such as #tale-knee, from the trap cards or a shared address, open the right tab first. */
    function open(hash) {
      const i = tales.findIndex((t) => "#" + t.id === hash);
      if (i < 0) return false;
      list.children[i].click();
      (list.offsetParent ? list : tales[i]).scrollIntoView({ behavior: window.MBB.reduced ? "auto" : "smooth" });
      tales[i].focus({ preventScroll: true });
      return true;
    }
    document.addEventListener("click", (e) => {
      const a = e.target.closest('a[href^="#tale-"]');
      if (a && !e.metaKey && !e.ctrlKey && open(a.hash)) { e.preventDefault(); if (location.hash !== a.hash) history.pushState(null, "", a.hash); }
    });
    addEventListener("popstate", () => open(location.hash));
    list.hidden = nav.hidden = false;
    count.textContent = "Story 1 of " + tales.length;
    open(location.hash);
  };
})();
