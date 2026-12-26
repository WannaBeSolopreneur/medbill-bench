/* Leaderboard from data/leaderboard.json, with js/leaderboard.fallback.js when fetch is not available.
   The chart shows one from-memory run per model. */
(() => {
  const n = (x) => Number(x).toLocaleString('en-US');
  /* groups are ours, every score comes from the data */
  const GROUPS = [
    ['Large cloud models', [['Claude Opus 5.6'], ['GPT-6.3 Astra'], ['Gemini 4 Argon']]],
    ['Small open models', [['Gemma 3 12B'], ['Ministral 3B', 'phone-sized'], ['Gemma 3 4B', 'phone-sized']]]
  ];
  const units = (k) => (k === 1 ? ' false alarm' : ' false alarms');
  /* one line of marks: dark for each mistake found, red for each false alarm */
  const run = (r) => `<div class="run">${r
    ? `<span class="mk of" aria-hidden="true"><i class="mk" style="--n:${r.tp}"></i></span><span class="mk fa" style="--n:${r.fp}" aria-hidden="true"></span><span class="num"><b>${r.tp}<span class="u"> found, </span></b><b class="bad${r.fp ? '' : ' zero'}" style="--n:${r.fp}">${r.fp}<span class="u">${units(r.fp)}</span></b></span>`
    : '<span class="none">Not run</span>'}</div>`;

  function show(d) {
    const v = d.v3, all = v.models.rows;
    const get = (m, mode) => all.find((r) => r.model === m && r.mode === mode);
    let out = `<p class="cols" aria-hidden="true"><span>Mistakes found</span><span>False alarms</span></p>`;
    for (const [title, list] of GROUPS) {
      out += `<h3>${title}</h3>`;
      for (const [m, tag] of list) {
        out += `<div class="m"><p class="nm">${m}${tag ? `<small>${tag}</small>` : ''}</p><div>${run(get(m, 'naked'))}</div></div>`;
      }
    }
    const rows = document.getElementById('rows');
    if (rows) rows.innerHTML = out;

    const first = all[0], vals = {
      cases: v.n_cases, clean: v.clean_controls, planted: first.tp + first.fn, types: Object.keys(first.per_type).length,
      ptp: n(d.cms.ncci_ptp), hospitals: n(d.cms.hospitals), nonprofit: n(d.cms.hospitals_nonprofit)
    };
    document.querySelectorAll('[data-n]').forEach((e) => { if (e.dataset.n in vals) e.textContent = vals[e.dataset.n]; });
  }
  show(window.MBB_FALLBACK);
  if (location.protocol !== 'file:') fetch('data/leaderboard.json').then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then(show).catch((e) => console.info('Using the built-in leaderboard copy:', e));

  const btn = document.getElementById('copyPrompt');
  const pre = document.getElementById('agentPrompt');
  const status = document.getElementById('copyStatus');
  if (btn && pre) {
    const text = () => pre.textContent;
    const done = (ok) => {
      btn.textContent = ok ? 'Copied' : 'Copy failed';
      if (status) status.textContent = ok ? 'Prompt copied.' : 'Copy failed. Select the prompt and copy it yourself.';
      clearTimeout(btn._t);
      btn._t = setTimeout(() => { btn.textContent = 'Copy prompt'; if (status) status.textContent = ''; }, 2000);
    };
    const fallback = () => {
      const ta = document.createElement('textarea');
      ta.value = text();
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      ta.remove();
      done(ok);
    };
    btn.addEventListener('click', () => {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text()).then(() => done(true)).catch(fallback);
      } else fallback();
    });
  }
})();
