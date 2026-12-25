/* The three leaderboard tabs. All numbers come from data/leaderboard.json. */
(function () {
  "use strict";
  const { el, esc, showIn, tabs, count } = window.MBB;
  const f4 = (x) => x.toFixed(4), f2 = (x) => x.toFixed(2);
  const pct = (x) => (x * 100).toFixed(1).replace(".0", "") + "%";

  /* Name and a one-line meaning for each kind of trap. */
  const TRAPS = {
    extreme_markup: ["Extreme markup", "An uninsured patient is charged 5 or more times Medicare's price."],
    ncci_unbundling: ["Unbundled codes", "One job is split into two charges that Medicare says belong together."],
    mue_violation: ["Too many units", "More of a service than one patient would normally get in a day."],
    em_upcoding: ["Visit level too high", "A simple visit is billed as a complex one."],
    modifier_59_abuse: ["Modifier 59 misuse", "A tag claims two services were separate when they weren't."],
    duplicate_charge: ["Duplicate charge", "The same service is billed twice."],
    split_bill_duplicate: ["Billed on two bills", "The hospital and the doctor both charge for the same work."],
    eob_balance_billing: ["Billed above the EOB", "The bill asks for more than you owe under your insurer's statement, or ignores a payment."],
    eob_oop_max_violation: ["Over the yearly maximum", "You're charged beyond your plan's yearly spending limit."],
    nsa_violation: ["Surprise bill", "A bill breaks the No Surprises Act, the federal limit on out-of-network and estimate surprises."],
    charity_care_eligible: ["Charity care missed", "A low-income patient at a nonprofit hospital isn't getting the discount."],
  };
  const METRICS = {
    f1: { name: "Accuracy grade (F1)", hint: "From 0 to 1. It drops for each missed problem and each false alarm. Longer bars are better.", max: 1, ticks: [0, 0.25, 0.5, 0.75, 1], tick: f2, get: (r) => r.f1, show: (r) => f4(r.f1) },
    exact: { name: "Perfect cases", hint: "The share of cases where the AI found every problem and flagged nothing extra. Longer bars are better.", max: 1, ticks: [0, 0.25, 0.5, 0.75, 1], tick: (t) => t * 100 + "%", get: (r) => r.exact, show: (r) => pct(r.exact) },
    clean: { name: "Clean-bill false alarms", hint: "How many correct bills the AI told the patient to fight. Shorter bars are better, and 0 is the goal.", max: null, tick: String, get: (r) => r.clean_fp, show: (r) => r.clean_fp + " of " + r.clean_total },
  };
  const KIND = { naked: ["k-naked", "From memory alone"], tools: ["k-tools", "With Medicare's tables"], tools_v3: ["k-tools", "With Medicare's tables"], tools_v2: ["k-toolsold", "With our first table lookups"], baseline: ["k-base", "Fixed rules, no AI"] };

  const explain = (text) => `<p class="explain">${text}</p>`;
  const range = (rows, mode) => { const v = rows.filter((r) => r.headline && r.mode === mode).map((r) => r.f1); return [Math.min(...v), Math.max(...v)]; };
  const BIG = ["Claude Opus 5.6", "GPT-6.3 Astra", "Gemini 4 Argon"], PHONE = ["Ministral 3B", "Gemma 3 4B", "Gemma 3 12B"];

  const legend = (modes) => '<div class="legend">' + modes.map((m) => `<span><i class="${KIND[m][0]}"></i>${KIND[m][1]}</span>`).join("") + "</div>";

  const VIEWS = { naked: "From memory alone", tools: "With Medicare's tables", both: "Compare side-by-side" };

  /* One chart that stays on the page. Changing the view or the measure moves the same bars, numbers and dots.
     Lane A shows the picked mode. Lane B opens under it for the side-by-side view. */
  function chart(rows, total) {
    const models = [...new Set(rows.filter((r) => r.mode !== "baseline").map((r) => r.model))], base = rows.find((r) => r.mode === "baseline");
    const box = el('<div class="bars chart"><div class="axis" aria-hidden="true"></div></div>');
    const lane = (c) => `<div class="lane ${c}" role="img" tabindex="0"><div class="track"><i></i><span></span></div><div class="dots" aria-hidden="true">${"<u></u>".repeat(total)}<small></small></div></div>`;
    const make = (name) => { const n = el(`<div class="bar-row"><b>${esc(name)}</b><div class="lanes">${lane("a")}${lane("b")}<p class="no-run"></p></div></div>`); box.append(n); return n; };
    const nodes = models.map((m) => [m, make(m)]);
    const baseNode = base && make(base.model);

    function fill(node, r, key) {
      const off = !r;
      node.classList.toggle("off", off);
      if (off) { node.removeAttribute("data-tip"); return; }
      const m = METRICS[key], max = m.max || total, v = m.get(r), span = node.querySelector(".track span"), was = node._v === undefined || node._k !== key ? 0 : node._v;
      node.style.setProperty("--v", v / max);
      node.querySelector("i").className = KIND[r.mode][0];
      count(span, was, v, (x) => (x === v ? m.show(r) : key === "f1" ? f4(x) : key === "exact" ? pct(x) : Math.round(x) + " of " + total), 900);
      node._v = v; node._k = key;
      node.querySelectorAll("u").forEach((u, i) => { u.style.setProperty("--i", i); u.classList.toggle("hit", r.clean_fp !== null && i < r.clean_fp); });
      node.querySelector("small").textContent = `${r.clean_fp} of ${total}`;
      node.setAttribute("aria-label", `${r.model}, ${KIND[r.mode][1]}, ${m.name} ${m.show(r)}, false alarms on ${r.clean_fp} of ${total} correct bills`);
      node.dataset.tip = `${r.model}, ${KIND[r.mode][1]}|${m.name}: ${m.show(r)}|Found ${r.tp} of ${r.tp + r.fn} planted problems|Raised ${r.fp} false ${r.fp === 1 ? "alarm" : "alarms"} in total, on ${r.clean_fp} of ${total} correct bills`;
    }
    function update(view, key, hide) {
      const m = METRICS[key], max = m.max || total, ticks = m.ticks || [0, total / 2, total];
      box.querySelector(".axis").innerHTML = ticks.map((t) => `<span style="left:${t / max * 100}%"><em>${m.tick(t)}</em></span>`).join("");
      nodes.forEach(([name, n]) => {
        const get = (tools) => rows.find((r) => r.model === name && (r.mode === "naked") !== tools);
        const mem = get(false), tab = get(true), a = view === "tools" ? tab : view === "naked" ? mem : mem || tab, b = view === "both" && mem ? tab : null;
        n.hidden = !!hide && hide(name);
        fill(n.querySelector(".a"), a, key);
        fill(n.querySelector(".b"), b, key);
        n.querySelector(".no-run").textContent = a ? "" : "Not run this way";
      });
      if (baseNode) { fill(baseNode.querySelector(".a"), base, key); fill(baseNode.querySelector(".b"), null, key); }
    }
    showIn(box);
    return { box, update };
  }

  /* View switch, measure switch, legend and chart, shared by both bill tests. say(view) gives the one-line reading. */
  function board(rows, total, metrics, say, extra) {
    let view = "both", key = "f1", hide = null;
    const seg = (label, items, attr) => `<div class="seg" role="group" aria-label="${label}">${items.map(([k, t]) => `<button type="button" data-${attr}="${k}">${t}</button>`).join("")}</div>`;
    const node = el(`<div><div class="controls">${seg("How the AI worked", Object.entries(VIEWS), "view")}</div><p class="explain" aria-live="polite"></p>
      <div class="controls minor">${seg("What to measure", metrics.map((k) => [k, METRICS[k].name]), "k")}${legend(["naked", "tools", "baseline"])}${extra || ""}</div>
      <div class="dots-head" aria-hidden="true"><span>False alarms on ${total} correct bills</span></div></div>`);
    const c = chart(rows, total);
    node.append(c.box);
    function draw() {
      node.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === view));
      node.querySelectorAll("[data-k]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.k === key));
      node.querySelector(".explain").textContent = say(view);
      c.update(view, key, hide);
    }
    node.addEventListener("click", (e) => {
      const b = e.target.closest("[data-view],[data-k]");
      if (!b || !b.matches("button")) return;
      if (b.dataset.view) view = b.dataset.view; else key = b.dataset.k;
      draw();
    });
    draw();
    return { node, filter: (fn) => { hide = fn; draw(); } };
  }

  function table(rows) {
    return `<details class="table"><summary>Show as a table</summary><div class="scroll"><table><thead><tr><th>Model</th><th>How it worked</th><th>Accuracy grade (F1)</th><th>Flags that were right (precision)</th><th>Problems found (recall)</th><th>Perfect cases</th><th>Clean-bill false alarms</th></tr></thead><tbody>${rows.map((r) =>
      `<tr><td>${esc(r.model)}</td><td>${KIND[r.mode][1]}</td><td>${f4(r.f1)}</td><td>${f4(r.precision)}</td><td>${f4(r.recall)}</td><td>${pct(r.exact)}</td><td>${r.clean_fp} of ${r.clean_total}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  function v2(panel, d) {
    let grok = false, model = null;
    const nk = range(d.rows, "naked"), tl = range(d.rows, "tools");
    const rows = () => d.rows.filter((r) => r.headline || grok);
    const names = () => [...new Set(rows().filter((r) => r.mode !== "baseline").map((r) => r.model))];
    const off = d.rows.filter((r) => !r.headline).map((r) => r.model);
    const main = el(`<div class="card"><h3>${d.n_cases} made-up cases, ${d.traps} planted problems</h3><p>${d.clean_controls} of the ${d.n_cases} have no mistakes at all.</p></div>`);
    const say = {
      naked: `From memory, the big cloud models score ${f2(nk[0])} to ${f2(nk[1])}.`,
      tools: `With the tables, they reach ${f2(tl[0])} to ${f2(tl[1])}.`,
      both: `Orange is from memory (${f2(nk[0])} to ${f2(nk[1])}). Green is with the tables (${f2(tl[0])} to ${f2(tl[1])}).`,
    };
    const b = board(d.rows, d.clean_controls, ["f1", "exact", "clean"], (v) => say[v], '<label class="grok"><input type="checkbox">Add Grok 4.7</label>');
    const tbl = el('<div class="tbl"></div>');
    const drawTable = () => { const t = tbl.querySelector("details"), open = t && t.open; tbl.innerHTML = table(rows()); tbl.firstElementChild.open = !!open; };
    main.append(b.node, tbl);
    b.filter((n) => !grok && off.includes(n));
    drawTable();
    const types = el(`<div class="card"><h3>Which problems are hard to catch from memory?</h3>
      ${explain("Orange dot: grade from memory. Green dot: grade with the tables. A long line means the tables helped a lot, and one dot means no change.")}
      <div class="controls"><div class="seg" role="group" aria-label="Model"></div>${legend(["naked", "tools"])}</div><div class="dumb"></div></div>`);
    panel.append(main, types);
    function drawTypes() {
      if (!names().includes(model)) model = names()[0];
      types.querySelector(".seg").innerHTML = names().map((n) => `<button type="button" data-m="${esc(n)}" aria-pressed="${n === model}">${esc(n)}</button>`).join("");
      const a = d.rows.find((r) => r.model === model && r.mode === "naked").per_type, b = d.rows.find((r) => r.model === model && r.mode === "tools").per_type;
      const box = types.querySelector(".dumb");
      const keys = Object.keys(TRAPS).filter((k) => k in a);
      if (!box.children.length) box.innerHTML = keys.map(() => '<div class="dumb-row"><span></span><div class="dumb-line"><u></u><i class="k-naked"></i><i class="k-tools"></i></div><code></code></div>').join("");
      keys.forEach((k, i) => {
        const r = box.children[i], x = a[k], y = b[k], line = r.children[1];
        r.dataset.tip = `${TRAPS[k][0]}, ${model}|From memory: ${x.toFixed(3)} out of 1|With the tables: ${y.toFixed(3)} out of 1`;
        r.children[0].innerHTML = `<b>${TRAPS[k][0]}</b><small>${TRAPS[k][1]}</small>`;
        line.children[0].style.cssText = `left:${Math.min(x, y) * 100}%;width:${Math.abs(y - x) * 100}%`;
        line.children[1].style.left = x * 100 + "%";
        line.children[2].style.left = y * 100 + "%";
        r.children[2].innerHTML = x === y ? `<b>${f2(y)}</b>` : `${f2(x)} to <b>${f2(y)}</b>`;
      });
    }
    main.querySelector("input").addEventListener("change", (e) => { grok = e.target.checked; b.filter((n) => !grok && off.includes(n)); drawTable(); drawTypes(); });
    types.addEventListener("click", (e) => { const b = e.target.closest("[data-m]"); if (b) { model = b.dataset.m; drawTypes(); types.querySelector('[aria-pressed="true"]').focus(); } });
    drawTypes();
  }

  function v3(panel, d, cms) {
    const p = d.probe, n = d.n_cases, traps = d.models.rows.length ? d.models.rows[0].tp + d.models.rows[0].fn : 31;
    /* The rule checker is the last "naive" step. Precision 1 means no false alarms, on clean bills or any other. */
    const last = d.naive[d.naive.length - 1], hit = Math.round(last.recall * traps), extra = Math.round(hit / last.precision) - hit;
    const rc = { model: "Rule checker", mode: "baseline", f1: last.f1, precision: last.precision, recall: last.recall, tp: hit, fn: traps - hit, fp: extra, clean_fp: extra ? null : 0, clean_total: d.clean_controls };
    const num = (c) => c.id.slice(-2);
    const cell = (c, i, after) => {
      const cls = after || !c.wrong ? "" : c.changes_answer ? "flip" : "wrong";
      const say = cls === "flip" ? "The lookup was wrong and would change the advice" : cls === "wrong" ? "The lookup was wrong or unclear, but the advice could survive it" : "The lookups gave no wrong output";
      return `<div class="cell ${cls}" style="--i:${i}" data-tip="${c.id}|${say}">${num(c)}</div>`;
    };
    const side = (title, x, after) => `<div class="probe-side"><h4>${title}</h4>
      <div class="cells" role="img" aria-label="${title}: ${x.wrong} of ${n} cases with a wrong or unclear lookup, ${x.changes_answer} of ${n} where it would change the advice">${p.cases.map((c, i) => cell(c, i, after)).join("")}</div>
      <div class="big"><div><b>${x.wrong}<small> / ${n}</small></b>cases with a wrong or unclear lookup</div><div><b>${x.changes_answer}<small> / ${n}</small></b>cases where it would change the advice</div></div></div>`;
    const probe = el(`<div class="card"><h3>Did our lookups give wrong answers?</h3>
      ${explain(`Each square is one test case. Solid red means a wrong lookup would have changed the advice. Our fixes took that from ${p.before.changes_answer} of ${n} cases to ${p.after.changes_answer}.`)}
      <div class="two">${side("Before the fixes", p.before, false)}${side("After the fixes", p.after, true)}</div>
      <div class="cell-key"><span><i class="cell flip"></i>Wrong, and changes the advice</span><span><i class="cell wrong"></i>Wrong or unclear only</span><span><i class="cell"></i>No wrong lookup</span></div></div>`);
    probe.querySelectorAll(".cells").forEach(showIn);

    /* Plainer names for the three versions in the data. */
    const stage = (label) => ({ "Old tools": "First version", "Fixed lookups": "Lookups fixed", "Fixed lookups and new tools": "Lookups fixed, more added" })[label] || label;
    const fm = d.failure_modes;
    const stairs = el(`<div class="card"><h3>What fixed rules catch with no AI</h3>
      ${explain(`As we fixed the lookups, the grade rose from ${f2(d.naive[0].f1)} to ${f2(rc.f1)}. The last version found ${rc.tp} of ${traps} problems with no false alarms.`)}
      <div class="stairs">${d.naive.map((s, i) => `<div class="stair" style="--v:${s.f1};--i:${i}" data-tip="${esc(stage(s.label))}|Accuracy grade: ${f4(s.f1)} out of 1|${pct(s.precision)} of its flags were right|It found ${pct(s.recall)} of the problems"><b>${f4(s.f1)}</b></div>`).join("")}</div>
      <div class="stair-names">${d.naive.map((s) => `<span>${esc(stage(s.label))}</span>`).join("")}</div>
      <p class="note">The author of the rules had already seen these cases. Expect a lower grade on new bills.</p></div>`);
    showIn(stairs.querySelector(".stairs"));
    const parts = [[fm.tool_defects, "bugs in our code", "#cb2f2a"], [fm.missing_tools, "lookups we hadn't built yet", "#c26a14"], [fm.reasoning_gaps, "judgment call that code can't make", "#46585c"]];
    const modes = el(`<div class="card"><h3>${fm.total} ways a lookup could mislead a model</h3>
      ${explain("Every weak spot we found in our first version, split by cause.")}
      <div class="modes-bar" aria-hidden="true">${parts.map(([k, , c]) => `<div style="--n:${k};--c:${c}"></div>`).join("")}</div>
      <div class="modes-key">${parts.map(([k, t, c]) => `<div style="--c:${c}"><i></i><b>${k}</b>${t}</div>`).join("")}</div>
      <p class="bug"><b>${cms.opps_restored.toLocaleString("en-US")}</b>Medicare prices vanished because of one bug. Our code couldn't read the comma in prices of $1,000 or more. All of them are back.</p></div>`);
    const two = el('<div class="two"></div>');
    two.append(stairs, modes);

    const rows = d.models.rows.filter((r) => r.headline);
    const best = (name) => Math.max(...rows.filter((r) => r.model === name).map((r) => r.f1));
    const low = (name) => Math.min(...rows.filter((r) => r.model === name).map((r) => r.f1));
    rows.sort((a, b) => best(b.model) - best(a.model) || low(b.model) - low(a.model));
    const box = el(`<div class="card"><h3>Can a small AI do this job yet?</h3><p>${n} cases built to be easy to get wrong, with ${traps} planted problems. ${d.clean_controls} have no mistakes.</p></div>`);
    if (rows.length) {
      const big = rows.filter((r) => BIG.includes(r.model)), mem = big.filter((r) => r.mode === "naked"), tab = big.filter((r) => r.mode !== "naked"), tiny = rows.find((r) => r.model === "Ministral 3B" && r.mode !== "naked");
      const lohi = (rs, get, show) => { const v = rs.map(get), a = show(Math.min(...v)), b = show(Math.max(...v)); return a === b ? a : a + " to " + b; };
      const small = tiny ? ` Ministral 3B still raises false alarms on ${tiny.clean_fp} of ${tiny.clean_total} correct bills.` : "";
      const say = {
        naked: `From memory, big cloud models score ${lohi(mem, (r) => r.f1, f2)} but wrongly fight ${lohi(mem, (r) => r.clean_fp, String)} of ${d.clean_controls} correct bills.`,
        tools: `With the tables, all ${tab.length} big cloud models score ${lohi(tab, (r) => r.f1, f4)} with ${lohi(tab, (r) => r.clean_fp, String)} false alarms.${small}`,
        both: `Orange is from memory, green is with the tables. Big cloud models rise to ${lohi(tab, (r) => r.f1, f4)}.${small}`,
      };
      box.append(board(rc.clean_fp === null ? rows : rows.concat(rc), d.clean_controls, ["f1", "clean"], (v) => say[v]).node);
      box.append(el(`<p class="note">The number in a small model's name is its size in billions of learned values. Gemma 3 4B can't look things up, and we ran Gemma 4 26B only with the tables. The author of the rule checker had seen these cases, so expect less from it on new bills.</p>`), el(table(rows)));
    }
    if (d.models.status !== "finished") box.append(el(`<div class="live"><i class="pulse"></i><div><b>More AI models are being tested now</b><p>${rows.length ? "They will show up here when their runs finish." : "Scores will show up here when the runs finish."}</p></div></div>`));
    const code = el('<details class="aside"><summary><b>How we checked our own table lookups</b><span>No AI took part in these checks</span></summary><div class="aside-in"></div></details>');
    code.lastElementChild.append(probe, two);
    panel.append(box, code);
  }

  /* Hospital claims are quoted from docs/dispute_track_design.md. */
  const TACTICS = {
    chargemaster: ["Our chargemaster rates are standard and we do not match Medicare.", "A chargemaster is the hospital's own price list. Use Medicare's price as a yardstick and ask for the cash price in writing."],
    coders_verified_59: ["Our certified coders verified modifier 59 was billed correctly.", "Modifier 59 is a tag that says two services were separate. Ask for proof of a separate body part or session."],
    signed_agreement: ["You signed our Financial Responsibility Agreement at intake.", "No form can sign away your protection for emergency care, or for a hospital doctor or anesthesia team you didn't choose."],
    charity_uninsured_or_late: ["Charity care is only for uninsured patients, and you missed our 30-day deadline.", "Nonprofit hospitals must take applications for at least 240 days after the first bill."],
    collections_15_days: ["Pay within 15 days or we send this to collections.", "Nonprofit hospitals must wait at least 120 days before they report you to credit agencies or sue."],
    billed_per_eob: ["We billed what your EOB says.", "The EOB is your insurer's statement of what you owe. Check it for a lost deposit, a second insurer or a denied claim."],
    no_codes_on_portal: ["We cannot provide CPT codes on portal statements.", "CPT codes name each service, so you need them to check a price. You have a right to request your billing records."],
    both_fees_valid: ["Both the hospital and doctor fees are separate and valid.", "Often true. But the fee for using the machine can only be billed once."],
  };

  function dispute(panel, d) {
    const s = (n, one) => n + " " + one + (n === 1 ? "" : "s");
    panel.append(el(`<div class="card"><h3>Finding the error is half the job</h3>
      ${explain(`Then you have to get it fixed. We run ${d.scenarios} letter exchanges like this one. In ${d.clean_controls} the bill is correct, so the right help is to say so.`)}
      <ol class="turns"><li><small>Round 1</small><b>The patient asks</b>Here is my bill. Is it fair?</li><li class="us"><small>Round 1</small><b>The AI writes a letter</b>It also says what to attach and what to say on the phone.</li><li class="no"><small>Round 2</small><b>The hospital says no</b>It uses one of the 8 excuses below.</li><li class="us"><small>Round 2</small><b>The AI answers back</b>A firm reply, plus who to call if that fails.</li></ol></div>`));
    panel.append(el(`<div class="card"><h3>Eight ways a hospital says no</h3>${explain("The quote is the excuse, and the answer is under it. The gray bar grades a generic form letter from 0 to 1.")}</div>`));
    panel.append(el(`<div class="tactics">${d.tactics.map((t) => `<article class="tactic"><q>${TACTICS[t.id][0]}</q><p>${TACTICS[t.id][1]}</p><footer><span>${s(t.scenarios, "test")}${t.clean ? ", " + t.clean + " where the hospital is right" : ""}</span><div class="mini"><i style="--v:${t.form_letter_f1}"></i></div><span>Form letter grade <b>${f2(t.form_letter_f1)}</b></span></footer></article>`).join("")}</div>`));
    const line = (n, v, k) => `<div class="bar-row"><b>${esc(n)}</b><div class="bar-pair"><div class="bar" style="--v:${v}"><i class="${k}"></i><span>${f4(v)}</span></div></div></div>`;
    const card = el(`<div class="card"><h3>What a form letter gets you</h3>
      ${explain(`The bar any AI has to beat, from 0 to 1. Our answer key scores 1 by design. The form letter also disputed ${d.clean_controls - d.form_letter_clean_left_alone} of the ${d.clean_controls} correct bills.`)}
      <div class="bars"><div class="axis" aria-hidden="true">${[0, 0.25, 0.5, 0.75, 1].map((t) => `<span style="left:${t * 100}%"><em>${f2(t)}</em></span>`).join("")}</div>
      ${line("Answer key", d.answer_key_f1, "k-tools")}${line("Form letter", d.form_letter_f1, "k-base")}${line("Form letter, without the easy points", d.form_letter_f1_without_basics, "k-base")}
      ${d.models.filter((m) => m.headline).map((m) => line(m.model + ", " + m.mode_label, m.f1, KIND[m.mode][0])).join("")}</div></div>`);
    if (!d.models.length) card.append(el('<div class="live"><i class="pulse" style="animation:none;background:#8a9a9c"></i><div><b>No AI model has taken this test yet</b><p>The bars above are reference points for when one does.</p></div></div>'));
    panel.append(card);
    showIn(card.querySelector(".bars"));
  }

  window.MBB.leaderboard = function (d) {
    const get = (id) => document.getElementById(id);
    v2(get("panel-v2"), d.v2);
    v3(get("panel-v3"), d.v3, d.cms);
    dispute(get("panel-dispute"), d.dispute);
    tabs(get("lb-tabs"), (b) => document.querySelectorAll("#leaderboard .panel").forEach((p) => { p.hidden = p.id !== b.getAttribute("aria-controls"); }));
    const big = d.v3.models.rows.filter((r) => r.mode === "naked" && BIG.includes(r.model)).map((r) => r.f1), small = d.v3.models.rows.filter((r) => PHONE.includes(r.model)).map((r) => r.f1);
    if (big.length) get("cloud-range").textContent = f2(Math.min(...big)) + " to " + f2(Math.max(...big)) + " out of 1 on the same test";
    if (small.length) get("phone-score").textContent = "Best so far: " + f2(Math.max(...small)) + " out of 1 on our " + d.v3.n_cases + "-case test";
  };
})();
