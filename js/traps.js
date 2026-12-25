/* Trap explorer: a plain summary, then the bill, the lookup and the letters. */
(function () {
  "use strict";
  const { el, esc, tabs, copy } = window.MBB;
  const T = window.MBB_TRAPS;

  const plain = (t) => `<section class="trap-plain" aria-label="This trap in plain words">${["What was printed", "What the rule says", "The money at stake"].map((h, i) => `<div><h3>${h}</h3><p>${esc(t.plain[i])}</p></div>`).join("")}</section>`;

  const bill = (t) => `<section class="col"><h3>The ${t.bill.by || "hospital"}'s bill, with the problem in red</h3><div class="sheet"><div class="sheet-top">${esc(t.bill.title)}<span>${esc(t.bill.who)}</span></div>
    <ul>${t.bill.lines.map(([c, d, p, bad]) => `<li${bad ? ' class="bad"' : ""}><code>${esc(c)}</code><span>${esc(d)}</span><b>${esc(p)}</b></li>`).join("")}</ul>
    <div class="sheet-due${t.bill.dueBad ? " bad" : ""}"><span>Balance due</span><span>${t.bill.due}</span></div></div><p class="context">${esc(t.context)}</p><p class="fine">Test case ${esc(t.ids)}</p></section>`;

  const caught = (t) => `<section class="col"><h3>What the official tables and rules say</h3><div class="caught-visual">${t.visual}</div>
    ${t.calls.map(([n, a, r]) => `<div class="call"><b>${n}</b><span>${esc(a)}</span>${esc(r)}</div>`).join("")}<p class="fine">${esc(t.fine)}</p></section>`;

  function letters(t) {
    const col = el('<section class="col"><h3>The letter you could send</h3><div class="turn-seg" role="group" aria-label="Which letter"><button type="button" data-t="ask">First letter</button><button type="button" data-t="reply">If they say no</button></div><div class="turn"></div><button type="button" class="copy">Copy the letter</button></section>');
    let turn = t.start || "ask";
    function draw() {
      const l = t[turn], was = col.querySelector("details.letter"), open = was && was.open;
      col.querySelectorAll("[data-t]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.t === turn));
      col.querySelector(".turn").innerHTML = (turn === "reply" ? `<div class="denial"><small>${t.bill.by === "doctor" ? "Billing office" : "Hospital"} reply</small>${esc(t.denial)}</div>` : "") +
        `<p class="plain">${esc(t.say[turn])}</p><details class="letter"${open ? " open" : ""}><summary>${esc(l.subject)}</summary>${l.body.map((p) => `<p>${esc(p)}</p>`).join("")}</details>` +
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
    list.innerHTML = T.map((t, i) => `<button role="tab" id="trap-${i}" aria-controls="trap-stage" aria-selected="${!i}" tabindex="${i ? -1 : 0}"><b>${t.big}</b><span>${esc(t.tab)}</span><small>${esc(t.gist)}</small></button>`).join("");
    function show(i, move) {
      stage.replaceChildren(el(plain(T[i])), el(bill(T[i])), el(caught(T[i])), letters(T[i]));
      stage.setAttribute("aria-labelledby", "trap-" + i);
      stage.classList.remove("swap");
      if (move) { void stage.offsetWidth; stage.classList.add("swap"); }
    }
    tabs(list, (b) => {
      show(Number(b.id.slice(5)), true);
      if (list.scrollWidth > list.clientWidth) list.scrollTo({ left: b.offsetLeft - (list.clientWidth - b.offsetWidth) / 2, behavior: window.MBB.reduced ? "auto" : "smooth" });
    });
    show(0);
    document.addEventListener("click", (e) => { const a = e.target.closest("a[data-trap]"); if (a) list.children[a.dataset.trap].click(); });
  };
})();
