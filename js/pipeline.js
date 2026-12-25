/* The four-step job. Every status and score is worked out from data/leaderboard.json, using the 30-case test. */
(function () {
  "use strict";
  const { el, reduced, onView, tabs } = window.MBB;
  const f2 = (x) => x.toFixed(2);
  const CLOUD = ["Claude Opus 5.6", "GPT-6.3 Astra", "Gemini 4 Argon"], PHONE = ["Ministral 3B", "Gemma 3 4B", "Gemma 3 12B"];
  const GREEN = 0.95, AMBER = 0.8;                     // our cut-offs, printed in the caption
  const WORD = { green: "Works", amber: "Partly works", red: "Fails", none: "Not scored yet" };
  const ICON = {
    read: '<path d="M6 3h9l4 4v14H6zM9 10h7M9 14h7M9 18h4"/>',
    spot: '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21M8 10.500l2 2 3.500-4"/>',
    table: '<path d="M4 4h16v16H4zM4 9h16M4 14.500h16M10 9v11"/>',
    talk: '<path d="M3 4h13v9H9l-4 3.500V13H3zM19 9h2v8h-2v3l-3.500-3H11"/>',
  };

  const span = (v, show) => { const a = show(Math.min(...v)), b = show(Math.max(...v)); return a === b ? a : a + " to " + b; };
  const none = (say) => ({ s: "none", big: "", say });

  /* The weakest run in the group sets the color. */
  function scored(rows, say) {
    if (!rows.length) return none("No finished run to grade.");
    const f = rows.map((r) => r.f1), a = rows.map((r) => r.clean_fp), low = Math.min(...f);
    const s = low >= GREEN && !Math.max(...a) ? "green" : low >= AMBER ? "amber" : "red";
    return { s, big: span(f, f2), say, alarms: `${span(a, String)} of ${rows[0].clean_total} correct bills disputed` };
  }

  window.MBB.pipeline = function (d) {
    const box = document.getElementById("pipeline"), v3 = d.v3, rows = v3.models.rows;
    const of = (names, tools) => rows.filter((r) => names.includes(r.model) && (r.mode !== "naked") === tools);
    const last = v3.naive[v3.naive.length - 1], wrong = v3.probe.after.wrong, n = v3.n_cases;
    const read = none("Reading has no grade of its own.");
    const talk = (names) => {
      const m = d.dispute.models.filter((r) => names.includes(r.model));
      if (!m.length) return none("No AI has taken the letter test.");
      const f = m.map((r) => r.f1), low = Math.min(...f);
      return { s: low >= GREEN ? "green" : low >= AMBER ? "amber" : "red", big: span(f, f2), say: "Letter grade" };
    };
    const ruleAlarms = last.precision === 1 ? `0 of ${v3.clean_controls} correct bills disputed` : "";
    const groups = [
      { name: "Frontier cloud AI", note: "The biggest models: Claude, GPT and Gemini. They run in the cloud.", steps: [read, scored(of(CLOUD, false), "Grade from memory"), scored(of(CLOUD, true), "Grade with the tables"), talk(CLOUD)] },
      { name: "Phone-sized AI (3B to 12B)", note: "Ministral 3B, Gemma 3 4B and Gemma 3 12B. Gemma 3 4B can't look things up, so step 3 covers the other two.", steps: [read, scored(of(PHONE, false), "Grade from memory"), scored(of(PHONE, true), "Grade with the tables"), talk(PHONE)] },
      { name: "Medicare rules only", note: "A fixed list of rules with no AI. Its author had seen these cases, so expect less on new bills.", steps: [
        none("Reading has no grade of its own."),
        { s: last.f1 >= GREEN && last.precision === 1 ? "green" : last.f1 >= AMBER ? "amber" : "red", big: f2(last.f1), say: "Grade with fixed rules", alarms: ruleAlarms },
        { s: wrong ? "amber" : "green", big: `${n - wrong} of ${n}`, say: "Cases with every lookup right", alarms: "" },
        none("Rules can't write a letter."),
      ] },
    ];
    const STEPS = [["read", "Read messy bill"], ["spot", "Spot traps, no false alarms"], ["table", "Check Medicare tables"], ["talk", "Answer hospital pushback"]];

    const node = el(`<div class="pipe-card card"><div class="pipe-tabs" role="tablist" aria-label="Kind of AI">${groups.map((g, i) => `<button type="button" role="tab" id="pipe-${i}" aria-controls="pipe-panel" aria-selected="${!i}" tabindex="${i ? -1 : 0}">${g.name}</button>`).join("")}</div>
      <div role="tabpanel" id="pipe-panel" aria-labelledby="pipe-0"><p class="pipe-note"></p>
      <ol class="pipeline">${STEPS.map(([k, t], i) => `<li style="--i:${i}"><div class="node"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${ICON[k]}</svg></div><h3><span>${i + 1}.</span> ${t}</h3><em></em><b></b><p></p><small></small></li>`).join("")}</ol></div>
      <p class="pipe-key"><span><i class="green"></i>Green: grade of ${GREEN} or more and no correct bill disputed</span><span><i class="amber"></i>Amber: ${AMBER.toFixed(2)} or more, but not green</span><span><i class="red"></i>Red: below ${AMBER.toFixed(2)}</span><span><i class="none"></i>Gray: not scored yet</span></p></div>`);
    const items = Array.from(node.querySelectorAll(".pipeline li")), line = node.querySelector(".pipeline");
    let ready = false;

    function draw(i) {
      const g = groups[i];
      node.querySelector(".pipe-note").textContent = g.note;
      node.querySelector("#pipe-panel").setAttribute("aria-labelledby", "pipe-" + i);
      items.forEach((li, k) => {
        const x = g.steps[k];
        li.className = x.s;
        li.querySelector("em").textContent = WORD[x.s];
        li.querySelector("b").textContent = x.big;
        li.querySelector("p").textContent = x.say;
        li.querySelector("small").textContent = x.alarms || "";
      });
      if (ready && !reduced) { line.classList.remove("go"); void line.offsetWidth; line.classList.add("go"); }
    }
    tabs(node.querySelector('[role="tablist"]'), (b) => draw(Number(b.id.slice(5))));
    draw(0);
    box.replaceChildren(node);
    onView(line, () => { ready = true; if (!reduced) line.classList.add("go"); });
  };
})();
