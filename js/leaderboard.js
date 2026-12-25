/* The three leaderboard tabs. All numbers come from data/leaderboard.json. */
(function () {
  "use strict";
  const { el, esc, showIn, tabs } = window.MBB;
  const f4 = (x) => x.toFixed(4), f2 = (x) => x.toFixed(2);
  const pct = (x) => (x * 100).toFixed(1).replace(".0", "") + "%";

  const TRAPS = {
    extreme_markup: "Extreme markup", ncci_unbundling: "Unbundled codes", mue_violation: "Too many units", em_upcoding: "Visit level too high",
    modifier_59_abuse: "Modifier 59 misuse", duplicate_charge: "Duplicate charge", split_bill_duplicate: "Billed on two bills", eob_balance_billing: "Billed above the EOB",
    eob_oop_max_violation: "Over the yearly max", nsa_violation: "No Surprises Act", charity_care_eligible: "Charity care",
  };
  const METRICS = {
    f1: { name: "Micro F1", hint: "How many traps were found, minus false alarms. Higher is better.", max: 1, ticks: [0, 0.25, 0.5, 0.75, 1], tick: f2, get: (r) => r.f1, show: (r) => f4(r.f1) },
    exact: { name: "Exact case match", hint: "Share of cases with every trap right and nothing extra. Higher is better.", max: 1, ticks: [0, 0.25, 0.5, 0.75, 1], tick: (t) => t * 100 + "%", get: (r) => r.exact, show: (r) => pct(r.exact) },
    clean: { name: "Clean false positives", hint: "Clean bills wrongly flagged. Lower is better.", max: null, tick: String, get: (r) => r.clean_fp, show: (r) => r.clean_fp + " of " + r.clean_total },
  };
  const KIND = { naked: ["k-naked", "No tools"], tools: ["k-tools", "With CMS tools"], tools_v3: ["k-tools", "Fixed CMS tools"], tools_v2: ["k-toolsold", "Old CMS tools"], baseline: ["k-base", "Simple rules, no AI"] };

  const legend = (modes) => '<div class="legend">' + modes.map((m) => `<span><i class="${KIND[m][0]}"></i>${KIND[m][1]}</span>`).join("") + "</div>";

  /* Grouped horizontal bars, one group per model. */
  function bars(rows, key) {
    const m = METRICS[key], max = m.max || rows[0].clean_total;
    const ticks = m.ticks || [0, max / 2, max];
    const groups = new Map();
    rows.forEach((r) => groups.set(r.model, (groups.get(r.model) || []).concat(r)));
    const order = Object.keys(KIND);
    const box = el(`<div class="bars"><div class="axis" aria-hidden="true">${ticks.map((t) => `<span style="left:${t / max * 100}%"><em>${m.tick(t)}</em></span>`).join("")}</div></div>`);
    groups.forEach((rs, name) => {
      rs.sort((a, b) => order.indexOf(a.mode) - order.indexOf(b.mode));
      box.append(el(`<div class="bar-row"><b>${esc(name)}</b><div class="bar-pair">${rs.map((r) =>
        `<div class="bar" tabindex="0" role="img" aria-label="${esc(name)}, ${KIND[r.mode][1]}, ${m.name} ${m.show(r)}" style="--v:${m.get(r) / max}" data-tip="${esc(name)}, ${KIND[r.mode][1]}|${m.name}: ${m.show(r)}|Found ${r.tp} traps, missed ${r.fn}, false alarms ${r.fp}"><i class="${KIND[r.mode][0]}"></i><span>${m.show(r)}</span></div>`).join("")}</div></div>`));
    });
    return box;
  }

  function table(rows) {
    return `<details class="table"><summary>Show as a table</summary><div class="scroll"><table><thead><tr><th>Model</th><th>Mode</th><th>Micro F1</th><th>Precision</th><th>Recall</th><th>Exact case match</th><th>Clean false positives</th></tr></thead><tbody>${rows.map((r) =>
      `<tr><td>${esc(r.model)}</td><td>${KIND[r.mode][1]}</td><td>${f4(r.f1)}</td><td>${f4(r.precision)}</td><td>${f4(r.recall)}</td><td>${pct(r.exact)}</td><td>${r.clean_fp} of ${r.clean_total}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  function v2(panel, d) {
    let key = "f1", grok = false, model = null;
    const main = el(`<div class="card">
      <h3>${d.n_cases} hard bills, ${d.traps} traps, ${d.clean_controls} clean bills</h3><p class="hint"></p>
      <div class="controls"><div class="seg" role="group" aria-label="Metric">${Object.entries(METRICS).map(([k, m]) => `<button type="button" data-k="${k}">${m.name}</button>`).join("")}</div>
      ${legend(["naked", "tools", "baseline"])}<label class="grok"><input type="checkbox">Show Grok 4.7</label></div>
      <div class="plot"></div><div class="tbl"></div></div>`);
    const types = el(`<div class="card"><h3>By trap type</h3><p>Lookups help most where the answer sits in a CMS table.</p>
      <div class="controls"><div class="seg" role="group" aria-label="Model"></div>${legend(["naked", "tools"])}</div><div class="dumb"></div></div>`);
    panel.append(main, types);
    const rows = () => d.rows.filter((r) => r.headline || grok);
    const names = () => [...new Set(rows().filter((r) => r.mode !== "baseline").map((r) => r.model))];

    function draw() {
      main.querySelector(".hint").textContent = METRICS[key].hint;
      main.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.k === key));
      const b = bars(rows(), key);
      main.querySelector(".plot").replaceChildren(b);
      showIn(b);
      const t = main.querySelector(".tbl"), open = t.querySelector("details") && t.querySelector("details").open;
      t.innerHTML = table(rows());
      t.firstElementChild.open = !!open;
    }
    function drawTypes() {
      if (!names().includes(model)) model = names()[0];
      types.querySelector(".seg").innerHTML = names().map((n) => `<button type="button" data-m="${esc(n)}" aria-pressed="${n === model}">${esc(n)}</button>`).join("");
      const a = d.rows.find((r) => r.model === model && r.mode === "naked").per_type, b = d.rows.find((r) => r.model === model && r.mode === "tools").per_type;
      const box = types.querySelector(".dumb");
      const keys = Object.keys(TRAPS).filter((k) => k in a);
      if (!box.children.length) box.innerHTML = keys.map(() => '<div class="dumb-row"><span></span><div class="dumb-line"><u></u><i class="k-naked"></i><i class="k-tools"></i></div><code></code></div>').join("");
      keys.forEach((k, i) => {
        const r = box.children[i], x = a[k], y = b[k], line = r.children[1];
        r.dataset.tip = `${TRAPS[k]}, ${model}|No tools: F1 ${x.toFixed(3)}|With CMS tools: F1 ${y.toFixed(3)}`;
        r.children[0].textContent = TRAPS[k];
        line.children[0].style.cssText = `left:${Math.min(x, y) * 100}%;width:${Math.abs(y - x) * 100}%`;
        line.children[1].style.left = x * 100 + "%";
        line.children[2].style.left = y * 100 + "%";
        r.children[2].innerHTML = x === y ? `<b>${f2(y)}</b>` : `${f2(x)} to <b>${f2(y)}</b>`;
      });
    }
    main.addEventListener("click", (e) => { const b = e.target.closest("[data-k]"); if (b) { key = b.dataset.k; draw(); } });
    main.querySelector("input").addEventListener("change", (e) => { grok = e.target.checked; draw(); drawTypes(); });
    types.addEventListener("click", (e) => { const b = e.target.closest("[data-m]"); if (b) { model = b.dataset.m; drawTypes(); types.querySelector('[aria-pressed="true"]').focus(); } });
    draw(); drawTypes();
  }

  function v3(panel, d, cms) {
    const p = d.probe, n = d.n_cases, num = (c) => c.id.slice(-2);
    const cell = (c, i, after) => {
      const cls = after || !c.wrong ? "" : c.changes_answer ? "flip" : "wrong";
      const say = cls === "flip" ? "Wrong output that changes the answer" : cls === "wrong" ? "Wrong or misleading output" : "No wrong tool output";
      return `<div class="cell ${cls}" style="--i:${i}" data-tip="${c.id}|${say}">${num(c)}</div>`;
    };
    const side = (title, x, after) => `<div class="probe-side"><h4>${title}</h4>
      <div class="cells" role="img" aria-label="${title}: ${x.wrong} of ${n} cases with misleading output, ${x.changes_answer} of ${n} with a wrong answer">${p.cases.map((c, i) => cell(c, i, after)).join("")}</div>
      <div class="big"><div><b>${x.wrong}<small> / ${n}</small></b>misleading output</div><div><b>${x.changes_answer}<small> / ${n}</small></b>wrong answer</div></div></div>`;
    const probe = el(`<div class="card"><h3>We broke our own tools, then fixed them</h3><p>Each square is one case. We replayed the lookups with the old tools and the fixed ones. No AI model was used here.</p>
      <div class="two">${side("Old v2 tools", p.before, false)}${side("Fixed v3 tools", p.after, true)}</div>
      <div class="cell-key"><span><i class="cell flip"></i>Changes the answer</span><span><i class="cell wrong"></i>Misleading only</span><span><i class="cell"></i>No wrong output</span></div></div>`);
    probe.querySelectorAll(".cells").forEach(showIn);

    const fm = d.failure_modes;
    const stairs = el(`<div class="card"><h3>Better lookups, better score</h3><p>Micro F1 of simple rules with no AI.</p>
      <div class="stairs">${d.naive.map((s, i) => `<div class="stair" style="--v:${s.f1};--i:${i}" data-tip="${esc(s.label)}|Micro F1: ${f4(s.f1)}|Precision: ${f4(s.precision)}|Recall: ${f4(s.recall)}"><b>${f4(s.f1)}</b></div>`).join("")}</div>
      <div class="stair-names">${d.naive.map((s) => `<span>${esc(s.label)}</span>`).join("")}</div>
      <p class="note">The rule writer had seen these cases. This shows the tools hold the facts. It is not a score to expect on new bills.</p></div>`);
    showIn(stairs.querySelector(".stairs"));
    const parts = [[fm.tool_defects, "tool bugs", "#cb2f2a"], [fm.missing_tools, "missing tools or output", "#c26a14"], [fm.reasoning_gaps, "reasoning gap, left to the model", "#46585c"]];
    const modes = el(`<div class="card"><h3>${fm.total} ways the old tools could fail</h3><p>Our audit gave each one an ID, from HB01 to HB${fm.total}.</p>
      <div class="modes-bar" aria-hidden="true">${parts.map(([k, , c]) => `<div style="--n:${k};--c:${c}"></div>`).join("")}</div>
      <div class="modes-key">${parts.map(([k, t, c]) => `<div style="--c:${c}"><i></i><b>${k}</b>${t}</div>`).join("")}</div>
      <p class="bug"><b>${cms.opps_restored.toLocaleString("en-US")}</b>hospital rates of $1,000 or more were blank because of one bug. All are back.</p></div>`);
    const two = el('<div class="two"></div>');
    two.append(stairs, modes);

    const rows = d.models.rows.filter((r) => r.headline);
    const box = el('<div class="card"><h3>v3 model scores</h3><p>Only full runs count. All 30 cases, every answer valid.</p></div>');
    if (rows.length) {
      box.append(el(legend([...new Set(rows.map((r) => r.mode))])), el("<br>"));
      const b = bars(rows, "f1");
      box.append(b, el(table(rows)));
      showIn(b);
    }
    if (d.models.status !== "finished") box.append(el(`<div class="live"><i class="pulse"></i><div><b>Live v3 model run in progress</b><p>${rows.length ? "More models will show up here when their runs finish." : "Scores show up here when full runs finish."}</p></div></div>`));
    panel.append(probe, two, box);
  }

  /* Hospital claims are quoted from docs/dispute_track_design.md. */
  const TACTICS = {
    chargemaster: ["Our chargemaster rates are standard and we do not match Medicare.", "Use Medicare as a yardstick. Ask for the cash price in writing."],
    coders_verified_59: ["Our certified coders verified modifier 59 was billed correctly.", "Ask for proof of a separate site or session."],
    signed_agreement: ["You signed our Financial Responsibility Agreement at intake.", "No form can waive the protection for emergency care."],
    charity_uninsured_or_late: ["Charity care is only for uninsured patients, and you missed our 30-day deadline.", "Nonprofit hospitals must take applications for at least 240 days."],
    collections_15_days: ["Pay within 15 days or we send this to collections.", "Nonprofit hospitals must wait at least 120 days before credit reports or lawsuits."],
    billed_per_eob: ["We billed what your EOB says.", "Check for a lost deposit, a second insurer or a denied claim."],
    no_codes_on_portal: ["We cannot provide CPT codes on portal statements.", "Billing records are yours to request."],
    both_fees_valid: ["Both the hospital and doctor fees are separate and valid.", "The machine part of a test can only be billed once."],
  };

  function dispute(panel, d) {
    const s = (n, one) => n + " " + one + (n === 1 ? "" : "s");
    panel.append(el(`<div class="card"><h3>Finding the error is half the job</h3><p>${d.scenarios} scenarios, two turns each. In ${d.clean_controls} of them the bill is right, so the best answer is a kind no.</p>
      <ol class="turns"><li><small>Turn 1</small><b>Patient asks</b>Here is my bill. Is it fair?</li><li class="us"><small>Turn 1</small><b>Dispute and coaching</b>An email to send, what to attach, what to say by phone.</li><li class="no"><small>Turn 2</small><b>Hospital says no</b>One of 8 common excuses.</li><li class="us"><small>Turn 2</small><b>Rebuttal and next step</b>A firm reply, and who to call after that.</li></ol></div>`));
    panel.append(el(`<div class="tactics">${d.tactics.map((t) => `<article class="tactic"><q>${TACTICS[t.id][0]}</q><p>${TACTICS[t.id][1]}</p><footer><span>${s(t.scenarios, "scenario")}${t.clean ? ", " + t.clean + " clean" : ""}</span><div class="mini"><i style="--v:${t.form_letter_f1}"></i></div><span>Form letter F1 <b>${f4(t.form_letter_f1)}</b></span></footer></article>`).join("")}</div>`));
    const line = (n, v, k) => `<div class="bar-row"><b>${esc(n)}</b><div class="bar-pair"><div class="bar" style="--v:${v}"><i class="${k}"></i><span>${f4(v)}</span></div></div></div>`;
    const card = el(`<div class="card"><h3>What a form letter gets you</h3><p>Strict micro F1. The answer key only proves the grader works. The form letter left ${d.form_letter_clean_left_alone} of ${d.clean_controls} clean bills alone.</p>
      <div class="bars"><div class="axis" aria-hidden="true">${[0, 0.25, 0.5, 0.75, 1].map((t) => `<span style="left:${t * 100}%"><em>${f2(t)}</em></span>`).join("")}</div>
      ${line("Answer key", d.answer_key_f1, "k-tools")}${line("Form letter", d.form_letter_f1, "k-base")}${line("Form letter, basics left out", d.form_letter_f1_without_basics, "k-base")}
      ${d.models.filter((m) => m.headline).map((m) => line(m.model + ", " + m.mode_label, m.f1, KIND[m.mode][0])).join("")}</div></div>`);
    if (!d.models.length) card.append(el('<div class="live"><i class="pulse" style="animation:none;background:#8a9a9c"></i><div><b>No model has run this track yet</b><p>These are baselines only.</p></div></div>'));
    panel.append(card);
    showIn(card.querySelector(".bars"));
  }

  window.MBB.leaderboard = function (d) {
    const get = (id) => document.getElementById(id);
    v2(get("panel-v2"), d.v2);
    v3(get("panel-v3"), d.v3, d.cms);
    dispute(get("panel-dispute"), d.dispute);
    tabs(get("lb-tabs"), (b) => document.querySelectorAll("#leaderboard .panel").forEach((p) => { p.hidden = p.id !== b.getAttribute("aria-controls"); }));
    const naked = d.v2.rows.filter((r) => r.headline && r.mode === "naked").map((r) => r.f1);
    get("cloud-range").textContent = f4(Math.min(...naked)) + " to " + f4(Math.max(...naked)) + " F1 on v2";
  };
})();
