/* Leaderboard from data/leaderboard.json, with js/leaderboard.fallback.js when fetch is not available. */
(() => {
  const n = (x) => Number(x).toLocaleString('en-US');
  /* groups are ours, every score comes from the data */
  const GROUPS = [
    ['Large cloud models', [['Claude Opus 5.6'], ['GPT-6.3 Astra'], ['Gemini 4 Argon']]],
    ['Small open models', [['Gemma 4 26B A4B'], ['Gemma 3 12B', 'offered the tables, never used them'], ['Ministral 3B', 'phone-sized'], ['Gemma 3 4B', 'phone-sized']]]
  ];
  const units = (k) => (k === 1 ? ' false alarm' : ' false alarms');
  /* one line of marks: dark for each mistake found, red for each false alarm */
  const run = (r, how) => `<div class="run"><span class="how">${how}</span>${r
    ? `<span class="mk of" aria-hidden="true"><i class="mk" style="--n:${r.tp}"></i></span><span class="mk fa" style="--n:${r.fp}" aria-hidden="true"></span><span class="num"><b>${r.tp}<span class="u"> found, </span></b><b class="bad${r.fp ? '' : ' zero'}" style="--n:${r.fp}">${r.fp}<span class="u">${units(r.fp)}</span></b></span>`
    : '<span class="none">Not run</span>'}</div>`;
  const cells = (r) => (r
    ? `<td>${r.f1.toFixed(2)}</td><td>${r.tp} of ${r.tp + r.fn}</td><td>${r.fp}</td><td>${r.clean_fp} of ${r.clean_total}</td>`
    : '<td class="na">Not run</td>'.repeat(4));

  function show(d) {
    const v = d.v3, all = v.models.rows;
    const get = (m, mode) => all.find((r) => r.model === m && r.mode === mode);
    const script = v.naive[v.naive.length - 1];
    let out = `<p class="cols" aria-hidden="true"><span>Mistakes found</span><span>False alarms</span></p>`, body = '';
    for (const [title, list] of GROUPS) {
      out += `<h3>${title}</h3>`;
      for (const [m, tag] of list) {
        const pair = [[get(m, 'tools_v3'), 'With tables'], [get(m, 'naked'), 'From memory']];
        out += `<div class="m"><p class="nm">${m}${tag ? `<small>${tag}</small>` : ''}</p><div>${pair.map(([r, how]) => run(r, how)).join('')}</div></div>`;
        for (const [r, how] of pair) body += `<tr><th scope="row"><b>${m}</b> <span>${how}</span></th>${cells(r)}</tr>`;
      }
    }
    /* the data holds a score for the rules script but no counts */
    body += `<tr><th scope="row"><b>Rules script</b> <span>Code only, no AI</span></th><td>${script.f1.toFixed(2)}</td>${'<td class="na nr">Not reported</td>'.repeat(3)}</tr>`;
    document.getElementById('rows').innerHTML = out;
    document.getElementById('table').innerHTML = `<table><thead><tr><th scope="col">Model</th><th scope="col">Score (F1)</th><th scope="col">Mistakes found</th><th scope="col">False alarms</th><th scope="col">Clean bills flagged</th></tr></thead><tbody>${body}</tbody></table>`;

    const first = all[0], vals = {
      cases: v.n_cases, clean: v.clean_controls, planted: first.tp + first.fn, types: Object.keys(first.per_type).length,
      ptp: n(d.cms.ncci_ptp), hospitals: n(d.cms.hospitals), nonprofit: n(d.cms.hospitals_nonprofit),
      ministral: get('Ministral 3B', 'tools_v3').f1.toFixed(2), script: script.f1.toFixed(2)
    };
    document.querySelectorAll('[data-n]').forEach((e) => { e.textContent = vals[e.dataset.n]; });
  }
  show(window.MBB_FALLBACK);
  if (location.protocol !== 'file:') fetch('data/leaderboard.json').then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(show).catch((e) => console.info('Using the built-in leaderboard copy:', e));
})();
