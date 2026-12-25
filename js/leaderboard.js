/* The three leaderboard tabs. All numbers come from data/leaderboard.json. */
(function () {
  "use strict";
  const { el, esc, showIn, tabs } = window.MBB;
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
    eob_balance_billing: ["Billed above the EOB", "The bill asks for more than the insurer's statement says you owe."],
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

  const explain = (title, ...paras) => `<div class="explain"><h4>${title}</h4>${paras.map((p) => `<p>${p}</p>`).join("")}</div>`;
  const range = (rows, mode) => { const v = rows.filter((r) => r.headline && r.mode === mode).map((r) => r.f1); return [Math.min(...v), Math.max(...v)]; };
  const BIG = ["Claude Opus 5.6", "GPT-6.3 Astra", "Gemini 4 Argon"], PHONE = ["Ministral 3B", "Gemma 3 4B"];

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
        `<div class="bar" tabindex="0" role="img" aria-label="${esc(name)}, ${KIND[r.mode][1]}, ${m.name} ${m.show(r)}" style="--v:${m.get(r) / max}" data-tip="${esc(name)}, ${KIND[r.mode][1]}|${m.name}: ${m.show(r)}|Found ${r.tp} of ${r.tp + r.fn} planted problems|Raised ${r.fp} false ${r.fp === 1 ? "alarm" : "alarms"} in total"><i class="${KIND[r.mode][0]}"></i><span>${m.show(r)}</span></div>`).join("")}</div></div>`));
    });
    return box;
  }

  function table(rows) {
    return `<details class="table"><summary>Show as a table</summary><div class="scroll"><table><thead><tr><th>Model</th><th>How it worked</th><th>Accuracy grade (F1)</th><th>Flags that were right (precision)</th><th>Problems found (recall)</th><th>Perfect cases</th><th>Clean-bill false alarms</th></tr></thead><tbody>${rows.map((r) =>
      `<tr><td>${esc(r.model)}</td><td>${KIND[r.mode][1]}</td><td>${f4(r.f1)}</td><td>${f4(r.precision)}</td><td>${f4(r.recall)}</td><td>${pct(r.exact)}</td><td>${r.clean_fp} of ${r.clean_total}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  function v2(panel, d) {
    let key = "f1", grok = false, model = null;
    const nk = range(d.rows, "naked"), tl = range(d.rows, "tools");
    const main = el(`<div class="card">
      <h3>${d.n_cases} made-up cases, ${d.traps} planted problems</h3><p>Some cases hide more than one problem. And ${d.clean_controls} of the ${d.n_cases} have none at all, to see whether the AI cries wolf.</p>
      ${explain("What this chart is showing", "Each bar grades one AI model. Orange bars worked from memory alone. Green bars had access to Medicare's official price and rule tables. The gray bar is a short list of fixed rules with no AI, for comparison.",
        `Compare orange with green for the same model. From memory, the big cloud models scored ${f2(nk[0])} to ${f2(nk[1])}. With the tables they reached ${f2(tl[0])} to ${f2(tl[1])}. For a patient, that means fewer missed overcharges and fewer pointless fights.`)}
      <p class="hint"></p>
      <div class="controls"><div class="seg" role="group" aria-label="What to measure">${Object.entries(METRICS).map(([k, m]) => `<button type="button" data-k="${k}">${m.name}</button>`).join("")}</div>
      ${legend(["naked", "tools", "baseline"])}<label class="grok"><input type="checkbox">Add Grok 4.7</label></div>
      <div class="plot"></div><div class="tbl"></div></div>`);
    const types = el(`<div class="card"><h3>Which problems are hard to catch from memory?</h3><p>Pick a model to see its grade for each kind of billing problem.</p>
      ${explain("What this chart is showing", "Each row is one kind of problem. The orange dot is the grade from memory and the green dot is the grade with Medicare's tables, from 0 on the left to 1 on the right. A long line between them means the tables made a big difference. One dot means the grade didn't change.",
        "Extreme markup has the widest gaps. An AI can't tell you a price is five times too high unless it knows the normal price.")}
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
        r.dataset.tip = `${TRAPS[k][0]}, ${model}|From memory: ${x.toFixed(3)} out of 1|With the tables: ${y.toFixed(3)} out of 1`;
        r.children[0].innerHTML = `<b>${TRAPS[k][0]}</b><small>${TRAPS[k][1]}</small>`;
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
    const probe = el(`<div class="card"><h3>Checking our own table lookups</h3><p>A model that trusts a wrong lookup gives bad advice with confidence. We wrote these ${n} cases to find mistakes in how our code reads the tables, so our bugs would not skew the scores above.</p>
      ${explain("What these squares are showing", `Each square is one test case. We ran the same lookups twice, before our fixes on the left and after them on the right. No AI was involved.`,
        `Solid red means the wrong lookup would have changed what the patient was told, such as missing a real overcharge. That happened in ${p.before.changes_answer} of ${n} cases. After the fix it happened in ${p.after.changes_answer}.`)}
      <div class="two">${side("Before the fixes", p.before, false)}${side("After the fixes", p.after, true)}</div>
      <div class="cell-key"><span><i class="cell flip"></i>Wrong, and changes the advice</span><span><i class="cell wrong"></i>Wrong or unclear only</span><span><i class="cell"></i>No wrong lookup</span></div></div>`);
    probe.querySelectorAll(".cells").forEach(showIn);

    /* Plainer names for the three versions in the data. */
    const stage = (label) => ({ "Old tools": "First version", "Fixed lookups": "Lookups fixed", "Fixed lookups and new tools": "Lookups fixed, more added" })[label] || label;
    const fm = d.failure_modes;
    const stairs = el(`<div class="card"><h3>An early reference point, with no AI</h3><p>This rule checker follows a fixed list of rules and looks up each answer. It gives us a rough idea of how much the public government tables can catch alone.</p>
      ${explain("What this chart is showing", `Each bar is one version of the checker, graded from 0 to 1. Taller is better. As we fixed our lookups and added more, the grade rose from ${f2(d.naive[0].f1)} to ${f2(rc.f1)}.`,
        `That last version found ${rc.tp} of the ${traps} planted problems and raised no false alarms. Most of the ones it missed were visits billed at too high a level, which takes judgment to spot.`)}
      <div class="stairs">${d.naive.map((s, i) => `<div class="stair" style="--v:${s.f1};--i:${i}" data-tip="${esc(stage(s.label))}|Accuracy grade: ${f4(s.f1)} out of 1|${pct(s.precision)} of its flags were right|It found ${pct(s.recall)} of the problems"><b>${f4(s.f1)}</b></div>`).join("")}</div>
      <div class="stair-names">${d.naive.map((s) => `<span>${esc(stage(s.label))}</span>`).join("")}</div>
      <p class="note">One caution: the person who wrote the rules had already seen these cases. Expect a lower grade on bills it has never met.</p></div>`);
    showIn(stairs.querySelector(".stairs"));
    const parts = [[fm.tool_defects, "bugs in our code", "#cb2f2a"], [fm.missing_tools, "lookups we hadn't built yet", "#c26a14"], [fm.reasoning_gaps, "judgment call that code can't make", "#46585c"]];
    const modes = el(`<div class="card"><h3>${fm.total} ways a lookup could mislead a model</h3><p>We searched our first version for weak spots before scoring any model on these cases.</p>
      ${explain("What this bar is showing", "The whole bar is every weakness we found, split by cause. Most were plain bugs. The rest were lookups we needed to add, plus one call that needs human-style judgment.")}
      <div class="modes-bar" aria-hidden="true">${parts.map(([k, , c]) => `<div style="--n:${k};--c:${c}"></div>`).join("")}</div>
      <div class="modes-key">${parts.map(([k, t, c]) => `<div style="--c:${c}"><i></i><b>${k}</b>${t}</div>`).join("")}</div>
      <p class="bug"><b>${cms.opps_restored.toLocaleString("en-US")}</b>Medicare hospital prices went missing because of one bug. Any price of $1,000 or more has a comma in it, and our code couldn't read those. Expensive procedures looked as if they had no Medicare price, so big markups went unseen. All of them are back.</p></div>`);
    const two = el('<div class="two"></div>');
    two.append(stairs, modes);

    const rows = d.models.rows.filter((r) => r.headline);
    const best = (name) => Math.max(...rows.filter((r) => r.model === name).map((r) => r.f1));
    const low = (name) => Math.min(...rows.filter((r) => r.model === name).map((r) => r.f1));
    rows.sort((a, b) => best(b.model) - best(a.model) || low(b.model) - low(a.model));
    const box = el(`<div class="card"><h3>Can a small AI do this job yet?</h3><p>We wrote these ${n} cases to be easy to get wrong. They hide ${traps} planted problems, and ${d.clean_controls} of the cases are clean.</p></div>`);
    if (rows.length) {
      const get = (m, mode) => rows.find((r) => r.model === m && r.mode === mode);
      const opus = get("Claude Opus 5.6", "naked"), gpt = get("GPT-6.3 Astra", "naked"), gem = get("Gemini 4 Argon", "naked"), tiny = get("Ministral 3B", "tools_v3");
      if (opus && gpt && gem && tiny) box.append(el(explain("What this chart is showing",
        "The first three models are big ones that run in the cloud. Gemma and Ministral are smaller. The number in their names is their size in billions of learned values, so 3B and 4B are small enough to aim for a phone. The gray bar is an early reference point with no AI. It shows how much the public government tables can catch alone.",
        `With Medicare's tables, all three big models got a perfect 1. From memory they scored ${f2(gem.f1)} to ${f2(opus.f1)}, and told patients to fight ${gpt.clean_fp} to ${gem.clean_fp} of the ${d.clean_controls} clean bills.`,
        `The phone-sized models did poorly even with the tables. Ministral 3B scored ${f2(tiny.f1)} and raised false alarms on ${tiny.clean_fp} of ${tiny.clean_total} clean bills. No phone-sized model we tested can do this job yet.`,
        `Treat the gray bar (${f2(rc.f1)}) with care. The person who wrote its rules had already seen these cases, so expect a lower grade on new bills.`)));
      const seg = el(`<div class="controls"><div class="seg" role="group" aria-label="What to measure">${["f1", "clean"].map((k) => `<button type="button" data-k="${k}">${METRICS[k].name}</button>`).join("")}</div></div>`);
      const hint = el('<p class="hint"></p>'), plot = el('<div class="plot"></div>');
      seg.append(el(legend([...new Set(rows.map((r) => r.mode)), "baseline"].sort((a, b) => Object.keys(KIND).indexOf(a) - Object.keys(KIND).indexOf(b)))));
      const draw = (key) => {
        seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.k === key));
        hint.textContent = METRICS[key].hint;
        const b = bars(key === "clean" && rc.clean_fp === null ? rows : rows.concat(rc), key);
        plot.replaceChildren(b);
        showIn(b);
      };
      seg.addEventListener("click", (e) => { const b = e.target.closest("[data-k]"); if (b) draw(b.dataset.k); });
      box.append(seg, hint, plot, el(table(rows)));
      draw("f1");
      box.append(el(`<p class="note">Gemma 3 4B has no green bar because it has no way to look things up. We ran Gemma 4 26B only with the tables. Every run here finished all ${n} cases.</p>`));
    }
    if (d.models.status !== "finished") box.append(el(`<div class="live"><i class="pulse"></i><div><b>More AI models are being tested now</b><p>${rows.length ? "They will show up here when their runs finish." : "Scores will show up here when the runs finish."}</p></div></div>`));
    panel.append(box, el('<div class="aside"><h3>How we checked the tables</h3><p>The rest of this tab is about our own code. No AI model took part in these checks.</p></div>'), probe, two);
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
    panel.append(el(`<div class="card"><h3>Finding the error is half the job</h3><p>Then you have to get it fixed. Dispute Coach is the part of the benchmark that measures this step. It tests whether an AI can help a patient write the letter, and answer when the hospital refuses.</p>
      ${explain("What these four boxes are showing", `They follow one test from left to right. We run ${d.scenarios} of these exchanges, each built from a different made-up case. In ${d.clean_controls} of them the bill is correct, so the best help is to say kindly that there is nothing to dispute.`)}
      <ol class="turns"><li><small>Round 1</small><b>The patient asks</b>Here is my bill. Is it fair?</li><li class="us"><small>Round 1</small><b>The AI writes a letter</b>It also says what to attach and what to say on the phone.</li><li class="no"><small>Round 2</small><b>The hospital says no</b>It uses one of the 8 excuses below.</li><li class="us"><small>Round 2</small><b>The AI answers back</b>A firm reply, plus who to call if that fails.</li></ol></div>`));
    panel.append(el(`<div class="card"><h3>Eight ways a hospital says no</h3><p>We wrote these replies to sound like common billing office excuses.</p>${explain("What these cards are showing", "The quote is the hospital's excuse. Under it is how a patient can answer. The gray bar grades a basic form letter, the same text sent to everyone, from 0 to 1. A short bar means a generic letter falls flat and the patient needs help that fits their case.")}</div>`));
    panel.append(el(`<div class="tactics">${d.tactics.map((t) => `<article class="tactic"><q>${TACTICS[t.id][0]}</q><p>${TACTICS[t.id][1]}</p><footer><span>${s(t.scenarios, "test")}${t.clean ? ", " + t.clean + " where the hospital is right" : ""}</span><div class="mini"><i style="--v:${t.form_letter_f1}"></i></div><span>Form letter grade <b>${f2(t.form_letter_f1)}</b></span></footer></article>`).join("")}</div>`));
    const line = (n, v, k) => `<div class="bar-row"><b>${esc(n)}</b><div class="bar-pair"><div class="bar" style="--v:${v}"><i class="${k}"></i><span>${f4(v)}</span></div></div></div>`;
    const card = el(`<div class="card"><h3>What a form letter gets you</h3><p>The bar any AI has to beat, graded from 0 to 1 with the same F1 score.</p>
      ${explain("What this chart is showing", "The green bar is our own answer key. It scores 1 because it is the answer key, which only proves the grader works. The gray bars are the form letter. The second one takes away easy points, such as copying the account number correctly.",
        `The form letter also disputed ${d.clean_controls - d.form_letter_clean_left_alone} of the ${d.clean_controls} correct bills, sending patients into fights they would lose.`)}
      <div class="bars"><div class="axis" aria-hidden="true">${[0, 0.25, 0.5, 0.75, 1].map((t) => `<span style="left:${t * 100}%"><em>${f2(t)}</em></span>`).join("")}</div>
      ${line("Answer key", d.answer_key_f1, "k-tools")}${line("Form letter", d.form_letter_f1, "k-base")}${line("Form letter, without the easy points", d.form_letter_f1_without_basics, "k-base")}
      ${d.models.filter((m) => m.headline).map((m) => line(m.model + ", " + m.mode_label, m.f1, KIND[m.mode][0])).join("")}</div></div>`);
    if (!d.models.length) card.append(el('<div class="live"><i class="pulse" style="animation:none;background:#8a9a9c"></i><div><b>No AI model has taken this test yet</b><p>The bars above are reference points for when one does.</p></div></div>'));
    panel.append(card);
    showIn(card.querySelector(".bars"));
  }

  /* One row per step of the job. Counts come from the 30-case test, the only test on this page that small models took. */
  function findings(d) {
    const rows = d.v3.models.rows, of = (names, tools) => rows.filter((r) => names.includes(r.model) && (tools === undefined || (r.mode === "naked") !== tools));
    const groups = [["Big cloud models, from memory", of(BIG, false)], ["Big cloud models, with the tables", of(BIG, true)], ["Phone-sized models, both ways", of(PHONE)]];
    if (groups.some((g) => !g[1].length)) return null;
    const span = (rs, get, show) => { const v = rs.map(get), a = show(Math.min(...v)), b = show(Math.max(...v)); return a === b ? a : a + " to " + b; };
    const traps = rows[0].tp + rows[0].fn, clean = d.v3.clean_controls;
    const steps = [
      ["Spot the real problems", `Planted problems found, out of ${traps}. More is better.`, (rs) => span(rs, (r) => r.tp, String)],
      ["Leave correct bills alone", `Clean bills wrongly disputed, out of ${clean}. Fewer is better.`, (rs) => span(rs, (r) => r.clean_fp, String)],
      ["Check the price", "Grade for extreme markups, from 0 to 1. Higher is better.", (rs) => span(rs, (r) => r.per_type.extreme_markup, f2)],
    ];
    const wide = (h, p) => `<tr><th scope="row"><b>${h}</b></th><td class="say" colspan="3">${p}</td></tr>`;
    return el(`<div class="steps-card card"><h3>Where AI does well, and where it still fails</h3><p>Each row is one step of fighting a bill. The numbers come from our ${d.v3.n_cases} tricky cases.</p>
      <table class="steps"><thead><tr><th scope="col">Step</th>${groups.map((g) => `<th scope="col">${g[0]}</th>`).join("")}</tr></thead><tbody>
      ${wide("Read messy bills", "Every case is a stack of papers that may not agree. Reading has no grade of its own. A misread line shows up below as a missed problem or a false alarm.")}
      ${steps.map(([h, p, get]) => `<tr><th scope="row"><b>${h}</b><small>${p}</small></th>${groups.map((g, i) => `<td class="g${i}" data-group="${g[0]}">${get(g[1])}</td>`).join("")}</tr>`).join("")}
      ${d.dispute.models.length ? wide("Dispute it and answer pushback", "Dispute Coach grades this step. See its tab below.") : wide("Dispute it and answer pushback", `Dispute Coach covers this step with ${d.dispute.scenarios} letter exchanges. No AI model has been graded on it yet.`)}
      </tbody></table></div>`);
  }

  window.MBB.leaderboard = function (d) {
    const get = (id) => document.getElementById(id);
    const found = findings(d);
    if (found) get("findings").replaceChildren(found);
    v2(get("panel-v2"), d.v2);
    v3(get("panel-v3"), d.v3, d.cms);
    dispute(get("panel-dispute"), d.dispute);
    tabs(get("lb-tabs"), (b) => document.querySelectorAll("#leaderboard .panel").forEach((p) => { p.hidden = p.id !== b.getAttribute("aria-controls"); }));
    const big = d.v3.models.rows.filter((r) => r.mode === "naked" && BIG.includes(r.model)).map((r) => r.f1), small = d.v3.models.rows.filter((r) => PHONE.includes(r.model)).map((r) => r.f1);
    if (big.length) get("cloud-range").textContent = f2(Math.min(...big)) + " to " + f2(Math.max(...big)) + " out of 1 on the same test";
    if (small.length) get("phone-score").textContent = "Best phone-sized model so far: " + f2(Math.max(...small)) + " out of 1 on our " + d.v3.n_cases + "-case test";
  };
})();
