/* Trap explorer: the bill, the CMS check, the letters. */
(function () {
  "use strict";
  const { el, esc, tabs, copy } = window.MBB;
  const T = window.MBB_TRAPS;

  const bill = (t) => `<section class="col"><h3>What the ${t.bill.by || "hospital"} billed</h3><div class="sheet"><div class="sheet-top">${esc(t.bill.title)}<span>${esc(t.bill.who)}</span></div>
    <ul>${t.bill.lines.map(([c, d, p, bad]) => `<li${bad ? ' class="bad"' : ""}><code>${esc(c)}</code><span>${esc(d)}</span><b>${esc(p)}</b></li>`).join("")}</ul>
    <div class="sheet-due${t.bill.dueBad ? " bad" : ""}"><span>Balance due</span><span>${t.bill.due}</span></div></div><p class="context">${esc(t.context)}</p><p class="fine">Test case ${esc(t.ids)}</p></section>`;

  const caught = (t) => `<section class="col"><h3>What the CMS harness caught</h3><div class="caught-visual">${t.visual}</div>
    ${t.calls.map(([n, a, r]) => `<div class="call"><b>${n}</b><span>${esc(a)}</span>${esc(r)}</div>`).join("")}<p class="fine">${esc(t.fine)}</p></section>`;

  function letters(t) {
    const col = el('<section class="col"><h3>What you send</h3><div class="turn-seg" role="group" aria-label="Which letter"><button type="button" data-t="ask">Dispute</button><button type="button" data-t="reply">They said no</button></div><div class="turn"></div><button type="button" class="copy">Copy this text</button></section>');
    let turn = t.start || "ask";
    function draw() {
      const l = t[turn];
      col.querySelectorAll("[data-t]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.t === turn));
      col.querySelector(".turn").innerHTML = (turn === "reply" ? `<div class="denial"><small>${t.bill.by === "doctor" ? "Billing office" : "Hospital"} reply</small>${esc(t.denial)}</div>` : "") +
        `<div class="letter"><b>${esc(l.subject)}</b>${l.body.map((p) => `<p>${esc(p)}</p>`).join("")}</div>` +
        (turn === "reply" ? `<div class="next"><b>Next step</b> ${esc(t.next)}</div>` : "");
    }
    col.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.t) { turn = b.dataset.t; draw(); } else copy(t[turn].subject + "\n\n" + t[turn].body.join("\n\n"), b);
    });
    draw();
    return col;
  }

  window.MBB.traps = function () {
    const list = document.getElementById("trap-tabs"), stage = document.getElementById("trap-stage");
    list.innerHTML = T.map((t, i) => `<button role="tab" id="trap-${i}" aria-controls="trap-stage" aria-selected="${!i}" tabindex="${i ? -1 : 0}"><b>${t.big}</b><span>${esc(t.tab)}</span></button>`).join("");
    function show(i, move) {
      stage.replaceChildren(el(bill(T[i])), el(caught(T[i])), letters(T[i]));
      stage.setAttribute("aria-labelledby", "trap-" + i);
      stage.classList.remove("swap");
      if (move) { void stage.offsetWidth; stage.classList.add("swap"); }
    }
    tabs(list, (b) => {
      show(Number(b.id.slice(5)), true);
      if (list.scrollWidth > list.clientWidth) list.scrollTo({ left: b.offsetLeft - (list.clientWidth - b.offsetWidth) / 2, behavior: window.MBB.reduced ? "auto" : "smooth" });
    });
    show(0);
  };
})();
