(function () {
  "use strict";
  const M = window.MBB;
  M.tooltips();
  M.stories();
  M.minis();
  M.traps();
  M.scanner();
  M.data().then((d) => { M.pipeline(d); M.leaderboard(d); M.method(d.cms); });

  /* Links to the glossary open the drawer first. */
  const openWords = () => { document.getElementById("glossary").open = true; };
  document.querySelectorAll('a[href="#words"]').forEach((a) => a.addEventListener("click", openWords));
  if (location.hash === "#words") openWords();

  document.querySelectorAll(".head, .mission, .quick").forEach((n) => { n.classList.add("reveal"); M.showIn(n); });
  document.getElementById("copy-cmds").addEventListener("click", (e) => M.copy(document.getElementById("cmds").textContent, e.currentTarget));
})();
