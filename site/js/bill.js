/* The paper bill and the line explainer. Used by the story and by the four-bill switcher.
   Phones get a modal bottom sheet. Wide screens get a card beside the bill, and the page keeps scrolling. */
window.V2Bill = (() => {
  const { cases } = window.V2_DATA;
  const money = (n) => '$' + n.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const wide = matchMedia('(min-width: 900px)');
  const STATUS = {
    normal: ['Looks normal', '<path d="M2.5 8.5l3.6 3.8L13.5 4"/>'],
    odd: ['Looks odd, but supported', '<circle cx="8" cy="8" r="6.2"/><path d="M5.2 8.3l2 2 3.6-4.2"/>'],
    trap: ['Billing trap', '<path d="M8 2.2l6.2 11.3H1.8z"/><path d="M8 6.6v3M8 11.6v.1"/>'],
    wide: ['Part of a bill-wide issue', '<path d="M3.5 1.8h9v12.4h-9zM6 5h4M6 8h4M6 11h4"/>']
  };
  STATUS.gap = ['Worth asking about', '<circle cx="8" cy="8" r="6.2"/><path d="M6 6.4a2 2 0 1 1 2.7 1.9c-.5.2-.7.5-.7 1M8 11.4v.1"/>'];
  /* every tappable row is a green OK or a red Issue, always in words */
  const issue = (l) => l.status.some((s) => s === 'trap' || s === 'gap');
  const tone = (l) => (issue(l) ? 'is-issue' : 'is-ok');
  const badge = (l) => `<span class="badge ${tone(l)}">${issue(l) ? 'Issue' : 'OK'}</span>`;
  const GO = '<svg class="go" viewBox="0 0 8 14" aria-hidden="true"><path d="M1.5 1.5L6.5 7l-5 5.5"/></svg>';

  const nb = (t) => t.replace(/X-rays?|in-network|out-of-network|45 CFR [\d.]+\d/g, '<span class="nb">$&</span>'); // keep these on one line

  const row = (id, key, l) => `<button type="button" class="row ${tone(l)}" data-case="${id}" data-line="${key}" aria-haspopup="dialog"><span class="n">${l.n}</span><span class="d"><span>${l.name}</span><small>${l.code || 'No code on the bill'}</small></span><span class="a">${money(l.amt)}${badge(l)}</span>${GO}</button>`;

  function render(id) {
    const c = cases[id];
    return `<p class="synth">Synthetic sample bill</p>
      <header><b>${c.hospital}</b><span>${c.place} <i>Visit ${c.date}</i></span></header>
      <div class="lines">${c.lines.map((l, i) => row(id, i, l)).join('')}</div>
      <dl class="sums">${c.sums.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
      <button type="button" class="bal ${tone(c.balance)}" data-case="${id}" data-line="balance" aria-haspopup="dialog"><span class="bl">Balance due</span>${badge(c.balance)}<b>${money(c.balance.amt)}</b>${GO}</button>
      ${c.help ? `<button type="button" class="help ${tone(c.help)}" data-case="${id}" data-line="help" aria-haspopup="dialog"><span>Need help paying? Ask about financial assistance and payment plans.</span>${badge(c.help)}${GO}</button>` : ''}
      <p class="foot"><span>Tap any row to see why</span><span>Case ${id}</span></p>`;
  }
  const extra = (id) => { const x = cases[id].extra; return `<p class="synth">Synthetic sample bill</p><header><b>${x.title}</b><span>${x.from}</span></header><div class="lines">${row(id, 'extra', x)}</div>`; };

  /* one dialog, moved to where it is needed */
  const box = document.createElement('dialog');
  box.className = 'sheet'; box.id = 'sheet'; box.setAttribute('aria-labelledby', 'sheetTitle');
  document.body.appendChild(box);
  let from = null, modal = false;

  const X = '<button type="button" class="x" aria-label="Close"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg></button>';
  const docs = {}; // longer texts opened by a [data-doc] button. Each returns { tone, kicker, title, body }
  function fill(btn) {
    if (btn.dataset.doc) {
      const d = docs[btn.dataset.doc]();
      box.dataset.tone = d.tone;
      box.innerHTML = `<div class="sheet-in"><header><div><p>${d.kicker}</p><h3 id="sheetTitle" tabindex="-1">${d.title}</h3></div>${X}</header><div class="parts" tabindex="0" role="group" aria-label="${d.title}">${d.body}</div></div>`;
      return;
    }
    const id = btn.dataset.case, key = btn.dataset.line, c = cases[id];
    const l = c[key] || c.lines[key];
    const where = { balance: 'Total', fixed: 'Total', extra: 'Doctor bill', help: 'Bottom of the bill' }[key] || `Line ${l.n}`;
    box.dataset.tone = tone(l);
    box.innerHTML = `<div class="sheet-in">
      <header><div><p>${[where, l.code, `Case ${id}`].filter(Boolean).join('<i></i>')}</p><h3 id="sheetTitle" tabindex="-1">${l.name}${l.amt === undefined ? '' : ` <b>${money(l.amt)}</b>`}</h3></div>
        ${X}</header>
      <div class="parts" tabindex="0" role="group" aria-label="About this line">
        <section><h4>What this line means</h4><p>${nb(l.mean)}</p></section>
        <section><h4>Status</h4><p class="stats">${badge(l)}${l.status.map((s) => `<span class="stat ${s}"><svg viewBox="0 0 16 16" aria-hidden="true">${STATUS[s][1]}</svg>${STATUS[s][0]}</span>`).join('')}</p></section>
        <section><h4>Why, and the proof</h4><p>${nb(l.why)}</p><p class="proof">${nb(l.proof)}</p>${l.link ? `<a class="more" href="#cases" data-goto="${l.link[0]}"><b>${l.link[1]}</b><span>${l.link[2]}</span></a>` : ''}</section>
        <section class="ask"><h4>What to ask the billing office</h4><p>\u201c${nb(l.ask)}\u201d</p></section>
      </div></div>`;
    if (/^(Nothing to dispute)/.test(l.ask)) box.querySelector('.ask p').textContent = l.ask;
  }
  function open(btn) {
    if (box.open) { const same = from === btn; close(); if (same) return; }
    from = btn; fill(btn); btn.setAttribute('aria-expanded', 'true');
    modal = !wide.matches;
    const host = modal ? document.body : btn.closest('.desk') || btn.closest('.panel').querySelector('.detail');
    if (box.parentNode !== host) host.appendChild(box);
    if (modal) { document.documentElement.classList.add('locked'); box.showModal(); reveal(btn); } else { box.show(); const p = btn.closest('.panel'); if (p) p.classList.add('open'); }
    box.querySelector('h3').focus({ preventScroll: true });
  }
  /* on phones, keep the tapped row in sight just above the sheet */
  function reveal(btn) {
    const over = btn.getBoundingClientRect().bottom + 10 - (innerHeight - box.offsetHeight), desk = btn.closest('.desk');
    if (over <= 0) return;
    if (desk) desk.style.translate = `0 ${-over}px`; else scrollBy(0, over);
  }
  function close() { if (box.open) { box.close(); done(); } }
  function done() { // runs for every way of closing
    if (!from) return;
    const b = from, a = document.activeElement; from = null;
    document.documentElement.classList.remove('locked');
    b.removeAttribute('aria-expanded');
    const desk = b.closest('.desk'); if (desk) desk.style.translate = '';
    const p = b.closest('.panel'); if (p) p.classList.remove('open');
    if (!a || a === document.body || box.contains(a) || a === b) b.focus({ preventScroll: true });
  }
  box.addEventListener('close', () => { if (!box.open) done(); }); // Escape on phones
  box.addEventListener('click', (e) => {
    const go = e.target.closest('[data-goto]');
    if (go) { e.preventDefault(); close(); api.goTo(go.dataset.goto); return; }
    if (e.target === box || e.target.closest('.x')) close();
  });
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-line], [data-doc]');
    if (btn) open(btn);
    else if (box.open && !modal && !box.contains(e.target) && e.target.isConnected) close();
  });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && box.open && !modal) close(); });
  wide.addEventListener('change', close);

  const api = { render, extra, close, money, docs, goTo() {}, openIn: (el) => box.open && el.contains(from) };
  return api;
})();

/* four bills behind four tabs */
(() => {
  const root = document.getElementById('cases'), { cases } = window.V2_DATA;
  const ids = ['MBB3-008', 'MBB3-012', 'MBB3-005', 'MBB3-009'];
  root.querySelector('.tabs').innerHTML = ids.map((id, i) => `<button type="button" role="tab" id="tab-${id}" aria-controls="panel-${id}" data-tab="${id}" aria-selected="${!i}" tabindex="${i ? -1 : 0}"><b>${cases[id].tab[0]}</b><span>${cases[id].tab[1]}</span></button>`).join('');
  root.querySelector('.panels').innerHTML = ids.map((id, i) => {
    const c = cases[id];
    return `<div class="panel" role="tabpanel" id="panel-${id}" aria-labelledby="tab-${id}"${i ? ' hidden' : ''}>
      <div class="about"><div class="sum"><h3>${c.head}</h3><p>${c.text}</p>
        <dl><div><dt>${c.from[0]}</dt><dd>${c.from[1]}</dd></div><div class="to"><dt>${c.to[0]}</dt><dd>${c.to[1]}</dd></div></dl></div><div class="detail"></div></div>
      <div class="papers"><section class="paper flat" aria-label="Sample bill, case ${id}, ${c.patient}">${V2Bill.render(id)}</section>${c.extra ? `<section class="paper flat second" aria-label="Separate doctor bill">${V2Bill.extra(id)}</section>` : ''}</div></div>`;
  }).join('');
  const tabs = [...root.querySelectorAll('[role=tab]')];
  function pick(i, focus) {
    V2Bill.close();
    tabs.forEach((t, n) => {
      t.setAttribute('aria-selected', String(n === i)); t.tabIndex = n === i ? 0 : -1;
      document.getElementById('panel-' + t.dataset.tab).hidden = n !== i;
    });
    if (focus) tabs[i].focus();
  }
  V2Bill.goTo = (id) => { // from a story card to one of these bills
    pick(ids.indexOf(id));
    document.getElementById('tab-' + id).focus({ preventScroll: true });
    root.querySelector('.tabs').scrollIntoView({ block: 'start' });
  };
  tabs.forEach((t, i) => {
    t.addEventListener('click', () => pick(i));
    t.addEventListener('keydown', (e) => {
      const n = { ArrowRight: (i + 1) % 4, ArrowLeft: (i + 3) % 4, ArrowDown: (i + 2) % 4, ArrowUp: (i + 2) % 4, Home: 0, End: 3 }[e.key];
      if (n !== undefined) { e.preventDefault(); pick(n, true); }
    });
  });
})();
