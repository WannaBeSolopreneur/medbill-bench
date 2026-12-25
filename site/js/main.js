(function () {
  "use strict";
  const M = window.MBB;
  M.tooltips();
  M.stories();
  M.traps();
  M.scanner();
  M.data().then((d) => { M.leaderboard(d); M.method(d.cms); });

  document.querySelectorAll(".head, .mission, .quick").forEach((n) => { n.classList.add("reveal"); M.showIn(n); });
  document.getElementById("copy-cmds").addEventListener("click", (e) => M.copy(document.getElementById("cmds").textContent, e.currentTarget));
})();
