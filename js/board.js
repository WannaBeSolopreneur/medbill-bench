/* Leaderboard from data/leaderboard.json, with js/leaderboard.fallback.js when fetch is not available. */
(() => {
  const n = (x) => Number(x).toLocaleString('en-US');
  /* groups are ours, every score comes from the data */
  const GROUPS = [
    ['Large cloud models', [['Claude Opus 5.6'], ['GPT-6.3 Astra'], ['Gemini 4 Argon']]],
    ['Small open models', [['Gemma 4 26B A4B'], ['Gemma 3 12B', 'offered the tables, never used them'], ['Ministral 3B', 'phone-sized'], ['Gemma 3 4B', 'phone-sized']]]
  ];
  const bar = (cls, r, label) => r
    ? `<div class="bar ${cls}" title="${label}: score ${r.f1.toFixed(2)}, ${r.fp} false alarms"><span class="rail"><i style="width:${r.f1 * 100}%"></i></span><b>${r.f1.toFixed(2)}</b><span>${r.fp === undefined ? '' : r.fp + (r.fp === 1 ? ' false alarm' : ' false alarms')}</span></div>`
    : `<div class="bar none">${label}: not run</div>`;

  function show(d) {
    const v = d.v3, all = v.models.rows;
    const get = (m, mode) => all.find((r) => r.model === m && r.mode === mode);
    const script = { ...v.naive[v.naive.length - 1] };
    if (script.precision === 1) script.fp = 0; // every warning was right
    let out = '', body = '';
    for (const [title, list] of GROUPS) {
      out += `<h4>${title}</h4>`;
      for (const [m, tag] of list) {
        const a = get(m, 'tools_v3'), b = get(m, 'naked');
        out += `<div class="m"><p class="nm">${m}${tag ? `<small>${tag}</small>` : ''}</p><div class="bars">${bar('tables', a, 'With Medicare tables')}${bar('memory', b, 'Memory only')}</div></div>`;
        for (const [r, l] of [[a, 'With tables'], [b, 'Memory only']]) if (r) body += `<tr><th scope="row">${m}<small>${l}</small></th><td>${r.f1.toFixed(4)}</td><td>${r.tp} of ${r.tp + r.fn}</td><td>${r.fp}</td><td>${r.clean_fp} of ${r.clean_total}</td></tr>`;
      }
    }
    out += `<h4>No AI model</h4><div class="m"><p class="nm">Rules script<small>code only</small></p><div class="bars">${bar('tables', script, 'With Medicare tables')}</div></div>`;
    document.getElementById('rows').innerHTML = out;
    document.getElementById('table').innerHTML = `<table><thead><tr><th scope="col">Model</th><th scope="col">Score (F1)</th><th scope="col">Mistakes found</th><th scope="col">False alarms</th><th scope="col">Clean bills flagged</th></tr></thead><tbody>${body}</tbody></table>`;

    const first = all[0], vals = {
      cases: v.n_cases, clean: v.clean_controls, traps: first.tp + first.fn, types: Object.keys(first.per_type).length,
      ptp: n(d.cms.ncci_ptp), hospitals: n(d.cms.hospitals), nonprofit: n(d.cms.hospitals_nonprofit),
      ministral: get('Ministral 3B', 'tools_v3').f1.toFixed(2), script: script.f1.toFixed(2)
    };
    document.querySelectorAll('[data-n]').forEach((e) => { e.textContent = vals[e.dataset.n]; });
  }
  show(window.MBB_FALLBACK);
  if (location.protocol !== 'file:') fetch('data/leaderboard.json').then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(show).catch((e) => console.info('Using the built-in leaderboard copy:', e));
})();
