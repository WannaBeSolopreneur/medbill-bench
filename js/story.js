/* Scroll story. The page scrolls normally. T is a continuous timeline read from the scroll position:
   0 is the hero, beat n runs from n to n + 1. Everything on the stage is a function of T. */
(() => {
  const D = window.V2_DATA, $ = (id) => document.getElementById(id);
  const stage = $('stage'), flow = $('flow'), beats = [...document.querySelectorAll('.beat')];
  const cards = beats.map((b) => b.querySelector('.card'));
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), wide = matchMedia('(min-width: 900px)');
  const clamp = (x) => Math.min(1, Math.max(0, x));
  const ease = (x) => x * x * (3 - 2 * x);
  const ramp = (t, a, b) => ease(clamp((t - a) / (b - a)));
  const mix = (a, b, k) => a + (b - a) * k;
  const money = V2Bill.money;

  /* build the bill, then add the parts only the story uses */
  const ID = 'MBB3-022', bill = $('bill'), due = D.cases[ID].balance.amt;
  bill.innerHTML = V2Bill.render(ID);
  const lines = bill.querySelector('.lines'), rows = [...lines.querySelectorAll('.row')], bal = bill.querySelector('.bal');
  rows.forEach((r) => r.querySelector('small').insertAdjacentHTML('afterend', '<em>False alarm</em>'));
  const xray = rows[D.cases[ID].lines.findIndex((l) => l.status.includes('gap'))];
  xray.querySelector('.d').insertAdjacentHTML('beforeend', '<i class="tag" id="codeTag">Ask for the code</i>');
  bill.querySelector('header').insertAdjacentHTML('beforeend', '<i class="tag" id="hint">Select any row</i>');
  bal.querySelector('.bl').innerHTML = '<span>Balance due</span><i class="tag" id="sawTag">What the AI saw</i>';
  /* beat 6 strikes the billed amount and shows the right one beside it */
  bal.querySelector('b').outerHTML = `<b class="cut">${money(due)}</b><b class="fix" id="fixed">${money(D.corrected)}</b>`;
  const total = bal.querySelector('.cut'), fixed = $('fixed');
  const badges = [...rows, bal, bill.querySelector('.help')].map((r) => r.querySelector('.badge'));

  /* page one shows totals only. This cover lies over the rows and the sums until the itemized bill arrives */
  lines.insertAdjacentHTML('beforebegin', `<div class="cover" id="cover"><p class="t">Billing summary</p><p class="w">Emergency visit, ${D.cases[ID].date}</p><dl><div><dt>Hospital charges</dt><dd>$1,998.61</dd></div><div><dt>Insurer paid</dt><dd>-$582.36</dd></div></dl></div>`);
  const cover = $('cover');

  /* parts of the bill that open and close. Rows never do, because they must stay tappable. */
  const wrap = (el) => { const f = document.createElement('div'); f.className = 'fold'; el.replaceWith(f); f.appendChild(el); return f; };
  const folds = { sums: wrap(bill.querySelector('.sums')), help: wrap(bill.querySelector('.help')) }, foldH = {};
  const MODELS = [['opus', 'Claude Opus 5.6', 'with lookup tools'], ['ministral', 'Ministral 3B', 'with lookup tools'], ['gemma', 'Gemma 3 12B', 'from memory']];
  bal.insertAdjacentHTML('afterend', `
    <div class="fold" id="overFold"><p class="after"><span>Billed above the share</span><b class="tag red">$1,066.83</b></p></div>
    <div class="fold" id="modelFold"><div class="models">
      <div class="pick" role="group" aria-label="Choose a model to see its saved result on this bill">${MODELS.map(([k, name, setup]) => {
        const m = D.models[k], ok = m.state === 'ok';
        return `<button type="button" data-model="${k}"><b>${name}</b><span>${setup}</span><strong>${ok ? 'Caught' : 'Missed'}</strong><span>said Avery owes</span><b class="owed${ok ? ' is-ok' : ''}">${m.owed}</b></button>`;
      }).join('')}</div>
      <button type="button" class="detail-btn" data-doc="model" aria-haspopup="dialog"><span id="mMore"></span><svg class="go" viewBox="0 0 8 14" aria-hidden="true"><path d="M1.5 1.5L6.5 7l-5 5.5"/></svg></button>
    </div></div>`);
  folds.over = $('overFold'); folds.models = $('modelFold');
  function setFold(name, k) { // k: 0 closed, 1 open
    const f = folds[name];
    /* the room opens first, then the content fades in, and the other way round on closing. So no line is ever cut in half */
    const room = Math.min(1, k / 0.55), seen = clamp((k - 0.55) / 0.45);
    f.style.height = k >= 1 ? '' : room * foldH[name] + 'px';
    f.style.opacity = seen;
    f.style.visibility = seen < 0.02 ? 'hidden' : '';
    return room * foldH[name];
  }
  /* last beat: four small bills, dealt from one stack */
  const fan = $('fan');
  fan.querySelector('.hand').innerHTML = ['MBB3-008', 'MBB3-012', 'MBB3-005', 'MBB3-009'].map((id) => { const c = D.cases[id];
    return `<button type="button" class="mini" data-goto="${id}"><i>Synthetic sample bill</i><b>${c.tab[0]}</b><span>${c.tab[1]}</span><em><span>Balance</span>${money(c.balance.amt)}</em></button>`; }).join('');
  const minis = [...fan.querySelectorAll('.mini')];
  fan.addEventListener('click', (e) => { const b = e.target.closest('[data-goto]'); if (b) V2Bill.goTo(b.dataset.goto); });
  const ticks = [...$('visit').querySelectorAll('.got .tick')];

  /* one line per beat: the headings of the beats, repeated on the strip above the paper on phones */
  const strip = $('strip');
  strip.querySelector('.says').innerHTML = cards.map((c) => `<p>${c.querySelector('h2').innerHTML}</p>`).join('');
  const says = [...strip.querySelectorAll('.says p')];
  strip.querySelector('.dots').innerHTML = '<i></i>'.repeat(beats.length);
  const dots = [...strip.querySelectorAll('.dots i')];
  cards.forEach((c, i) => { c.querySelector('.dots').innerHTML = beats.map((_, n) => `<i${n === i ? ' class="on"' : ''}></i>`).join(''); });

  /* longer texts that open in the same sheet as the bill rows */
  V2Bill.docs.script = () => ({
    tone: 'is-ok', kicker: 'By phone or in writing', title: 'Dispute script',
    body: `<section><h4>What to say</h4><blockquote>\u201cI dispute the balance for my emergency visit on October 11, 2026. Under the No Surprises Act, my in-network share is $349.42. You billed $1,416.25. Please correct the balance. Hold the account while my plan corrects the claim.\u201d</blockquote></section>
      <section><h4>What to do</h4><ol class="todo">
        <li><b>Call your insurer.</b> Ask it to reprocess the claim as emergency care at your <span class="nb">in-network</span> share.</li>
        <li><b>Appeal in writing if it refuses.</b> The statement allows 180 days.</li>
        <li><b>Send the hospital a written dispute.</b> Ask for an account hold and a corrected bill.</li>
        <li><b>If either refuses,</b> call the CMS No Surprises Help Desk at <a href="tel:+18009853059">1-800-985-3059</a>.</li>
      </ol></section>
      <section><h4>If you signed a form</h4><p>Signing a form at the ER desk does not waive this protection for emergency care.</p></section>`
  });
  V2Bill.docs.model = () => {
    const m = D.models[model], [, name, setup] = MODELS.find((x) => x[0] === model);
    return { tone: m.state === 'ok' ? 'is-ok' : 'is-issue', kicker: `Saved result, ${setup}`, title: name,
      body: `<section><dl class="facts"><div><dt>Mistake found</dt><dd>${m.found}</dd></div><div><dt>False alarms</dt><dd>${m.alarms}</dd></div><div><dt>Said Avery owes</dt><dd>${m.owed}</dd></div></dl></section>
        <section><h4>What it did</h4><p>${m.text}</p>${m.note ? `<p class="proof">${m.note}</p>` : ''}</section>
        <section><h4>All models on this bill</h4><p>This bill has one scored mistake. All three large models caught it, with or without tools. The two small models shown here missed it.</p></section>` };
  };

  /* model selector */
  let model = 'opus';
  const buttons = [...document.querySelectorAll('[data-model]')];
  function setModel(k) {
    if (!D.models[k]) return;
    model = k;
    buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.model === k)));
    $('mMore').textContent = `See the details for ${MODELS.find((x) => x[0] === k)[1]}`;
    mode = ''; wake();
  }
  buttons.forEach((b) => b.addEventListener('click', () => setModel(b.dataset.model)));
  window.__v2SetModel = setModel;

  /* which set of marks the bill carries. Only touches the page when it changes. */
  let mode = '';
  function setMode(next) {
    if (next === mode) return;
    mode = next;
    const m = next.startsWith('ai') ? D.models[model] : null;
    rows.forEach((r, i) => r.classList.toggle('flag', !!m && m.flags.includes(i)));
    bal.classList.toggle('miss', !!m && m.state === 'miss');
    bal.classList.toggle('saw', !!m);
  }

  /* camera keyframes. Between plateaus the values are eased. A repeated time is a hard cut, hidden by the dip to dark.
     beat: which desk camera to use at home after the ER (0 room, 1 reading the bill, 2 phone, 3 looking up), fractions blend two of them.
     Before the fall, during it and in the ER scene3d.js has its own cameras, so there only the framing counts.
     span: metres across the stage, ax and ay: where the target sits on the stage (ay in small-viewport heights).
     On phones the paper stands on the bottom edge and the scene gets the space above it. There, fit is the metres
     seen from the top of the screen to the strip, and at is where the target sits in that space (0 top, 1 strip). */
  const K = (beat, span, ax, ay, o) => ({ beat, span, ax, ay, cool: 0, f0: 0.34, f1: 0.82, ...o });
  const F = (beat, fit, at, o) => ({ beat, fit, at, cool: 0, ...o });
  const P = (fit, at) => F(0, fit, at, { max: 6 }); // the porch reaches further to the sides than the rooms
  const hero = { f0: 0.74, f1: 1 };
  const small = [
    [0, K(0, 0.8, 0.5, 0.7, hero)],
    [0.08, K(0, 0.8, 0.5, 0.7, hero)],
    [0.95, F(0, 0.88, 0.5)],
    [2, F(0, 0.88, 0.5)],
    [2, P(2.95, 0.52)],
    [2.2, P(2.95, 0.52)],
    [2.7, P(2.05, 0.56)],
    [3, P(1.95, 0.56)],
    [3, F(0, 1.06, 0.53)],
    [4, F(0, 1.06, 0.53)],
    [4, F(0, 1.02, 0.58)],
    [4.95, F(0, 1.02, 0.58)],
    [5.3, F(1, 1.02, 0.58)],
    [5.95, F(1, 0.98, 0.58)],
    [6.35, F(1, 1.02, 0.58, { cool: 1 })],
    [6.95, F(1, 1.02, 0.58, { cool: 1 })],
    [7.3, F(2, 1.02, 0.6, { cool: 0.55 })],
    [7.95, F(2, 1.02, 0.6, { cool: 0.55 })],
    [8.4, F(3, 1.1, 0.6)],
    [9, F(3, 1.16, 0.6)]
  ];
  const L = (beat, span, o) => K(beat, span, 0.47, 0.5, { f0: 0.72, f1: 1, ...o });
  const large = [
    [0, L(0, 1.85, { ax: 0.745, ay: 0.5 })],
    [0.08, L(0, 1.85, { ax: 0.745, ay: 0.5 })],
    [0.95, L(0, 1.75, { ax: 0.55, ay: 0.5 })],
    [2, L(0, 1.75, { ax: 0.55, ay: 0.5 })],
    [2, L(0, 4.4, { ax: 0.68, ay: 0.52 })],
    [2.2, L(0, 4.4, { ax: 0.68, ay: 0.52 })],
    [2.7, L(0, 3.5, { ax: 0.68, ay: 0.55 })],
    [3, L(0, 3.4, { ax: 0.68, ay: 0.55 })],
    [3, L(0, 2.1, { ax: 0.42 })],
    [4, L(0, 2.1, { ax: 0.42 })],
    [4, L(0, 2.5)],
    [4.95, L(0, 2.5)],
    [5.3, L(1, 2.6)],
    [5.95, L(1, 2.4)],
    [6.35, L(1, 2.7, { cool: 1 })],
    [6.95, L(1, 2.7, { cool: 1 })],
    [7.3, L(2, 2.8, { cool: 0.55 })],
    [7.95, L(2, 2.8, { cool: 0.55 })],
    [8.4, L(3, 2.7)],
    [9, L(3, 2.95)]
  ];
  /* turns one phone key into stage units for the space that is free right now */
  function settleKey(k, free) {
    const w = stage.clientWidth;
    /* hero spans are set for a 390 by 844 phone. Shorter or wider screens zoom out, so the person keeps the same share of the height */
    if (k.fit === undefined) return { ...k, span: k.span * Math.max(1, w / svh / (390 / 844)) };
    /* the room is only so wide. When the space is too low for the whole view, the head stays in and the desk is cut. */
    const span = Math.min(k.max || 3.4, k.fit * w / Math.max(free, 40));
    return { beat: k.beat, span, ax: 0.5, ay: k.at * k.fit * w / span / svh, cool: k.cool, f0: (free - 40) / svh, f1: (free + stripH) / svh };
  }
  function sample(keys, t, free) {
    let i = 0;
    while (i < keys.length - 2 && t > keys[i + 1][0]) i++;
    let [a, A] = keys[i], [b, B] = keys[i + 1];
    if (free !== undefined) { A = settleKey(A, free); B = settleKey(B, free); }
    const k = b > a ? ramp(t, a, b) : 1, out = {};
    for (const n in A) out[n] = mix(A[n], B[n], k);
    return out;
  }

  /* measuring */
  const join = $('join');
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;top:0;height:100svh;width:0;visibility:hidden';
  document.body.appendChild(probe);
  const inset = document.createElement('div'); // the gap under the paper on phones, clear of the home bar
  inset.style.cssText = 'position:absolute;top:0;height:max(10px, env(safe-area-inset-bottom, 0px));width:0;visibility:hidden';
  document.body.appendChild(inset);
  let vh = 1, svh = 1, stageH = 1, stops = [], visitH = 1, fanH = 1, baseH = 1, stripH = 0, under = 10, floor = 0;
  const bar = $('bar'), root = document.documentElement;
  function measure() {
    measurePage(); measurePapers(); V2Scene.resize();
  }
  function measurePage() {
    vh = innerHeight; svh = probe.offsetHeight || vh; stageH = stage.clientHeight; floor = vh;
    root.style.setProperty('--bar', bar.offsetHeight + 'px'); // the hero gives up the height of the line above it, so the beats stay where they were
    beats.forEach((b) => { b.style.height = Math.round(b.dataset.len * svh) + 'px'; });
    const top = flow.getBoundingClientRect().top + scrollY;
    stops = [vh];
    beats.forEach((b) => stops.push(top + b.offsetTop));
    stops.push(top + flow.offsetHeight);
  }
  function measurePapers() { // with every folding part open
    under = inset.offsetHeight;
    for (const n in folds) { folds[n].style.height = ''; foldH[n] = folds[n].offsetHeight; }
    visitH = $('visit').offsetHeight; fanH = fan.offsetHeight; stripH = strip.offsetHeight;
    baseH = bill.offsetHeight - Object.values(foldH).reduce((a, b) => a + b, 0);
    /* the slips cover the rows and stop just above the balance */
    const balTop = bal.offsetTop;
    /* the cover ends above the rule of the balance */ cover.style.top = lines.offsetTop + 'px'; cover.style.height = folds.sums.offsetTop + foldH.sums - lines.offsetTop + 'px';
    [$('eob'), $('share'), $('act')].forEach((s) => { s.style.top = Math.max(2, balTop - 9 - s.offsetHeight) + 'px'; });
    bal.style.setProperty('--shift', fixed.offsetWidth + 10 + 'px');
    /* the line that joins the same amount on both papers */
    const at = (el) => { let x = 0, y = 0; for (let e = el; e && e !== $('desk'); e = e.offsetParent) { x += e.offsetLeft; y += e.offsetTop; } return [x + el.offsetWidth / 2, y, el.offsetHeight]; };
    const [x1, y1, h1] = at($('eobDue')), [x2, y2] = at(total), a = y1 + h1 + 1, b = y2 - 2;
    join.firstChild.setAttribute('d', `M${x1} ${a} C${x1} ${(a + b) / 2} ${x2} ${(a + b) / 2} ${x2} ${b}`);
    [[x1, a], [x2, b]].forEach(([x, y], i) => { join.children[i + 1].setAttribute('cx', x); join.children[i + 1].setAttribute('cy', y); });
  }
  function timeline() {
    const s = scrollY + vh;
    if (s <= stops[0]) return 0;
    for (let i = 0; i < stops.length - 1; i++) if (s < stops[i + 1]) return i + (s - stops[i]) / (stops[i + 1] - stops[i]);
    return beats.length + 1;
  }

  const place = (el, on, x, y, r, o = 1) => {
    el.style.visibility = on > 0.001 && o > 0.001 ? 'visible' : 'hidden';
    el.style.opacity = o;
    el.style.transform = `translate3d(${x}px,${y}px,0) rotate(${r}deg)`;
  };

  let openBeat = 0;
  const pop = (el, k) => { el.style.opacity = k; el.style.visibility = k < 0.02 ? 'hidden' : ''; el.style.scale = k >= 1 ? '' : mix(0.6, 1, k); };
  const lit = (el, k) => el.style.setProperty('--hl', k * 100 + '%');
  function draw(t) {
    const big = wide.matches, off = svh * 0.9;

    /* the fall takes beat 2. The papers keep their own clock, which starts one beat later */
    const pt = t - 1;

    /* the strip comes in with sentence one and stands alone on the bottom edge. No paper shows before the ER. */
    const sIn = ramp(t, 0.55, 1.02);

    /* visit notes. They rise behind the dip to dark and are fully gone at pt 2.93, before any part of the bill shows. */
    const vIn = big ? ramp(pt, 2.06, 2.34) : pt > 2 ? 1 : 0, vOut = ramp(pt, 2.87, 2.93);
    place($('visit'), vIn, 0, (1 - vIn) * off, big ? mix(5, 0, vIn) : 0, (big ? 1 : ramp(pt, 2, 2.05)) * (1 - vOut));
    const wrap = ramp(pt, 2.26, 2.64); // the splint goes on, and its tick follows
    [ramp(pt, 2.24, 2.32), ramp(pt, 2.36, 2.44), ramp(pt, 2.62, 2.7)].forEach((k, i) => pop(ticks[i], k));
    pop($('writeTag'), ramp(pt, 2.7, 2.78));

    /* the bill. In beat 4 the cover shows totals only, in beat 5 the cover lifts off the rows. */
    const gone = ramp(pt, 6.93, 6.99), bIn = ramp(pt, 3.04, 3.28), close = ramp(pt, 4.5, 4.75) * (1 - ramp(pt, 5, 5.2));
    /* on phones it fades in where it stands, attached under the strip, right after the notes are gone */
    const shown = (big ? 1 : ramp(pt, 2.985, 3.03)) * (1 - gone);
    place(bill, big ? bIn : shown, 0, big ? (1 - bIn) * off : 0, big ? mix(-4, 0, bIn) : 0, shown);
    const lift = ramp(pt, 4.01, 4.07);
    cover.style.opacity = 1 - lift; cover.style.visibility = lift > 0.98 ? 'hidden' : '';
    /* one paper at a time: the rows come back only after the cover or a slip has faded, so two texts never mix */
    const rowsOn = ramp(pt, 4.06, 4.13) - ramp(pt, 4.9, 5) * (1 - ramp(pt, 5.1, 5.17)) - ramp(pt, 5.57, 5.62) * (1 - ramp(pt, 6.05, 6.12));
    lines.style.opacity = rowsOn;
    badges.forEach((b, i) => pop(b, i < rows.length ? ramp(pt, 4.12 + i * 0.04, 4.19 + i * 0.04) : ramp(pt, 3.2 + i * 0.02, 3.28 + i * 0.02)));
    pop($('codeTag'), ramp(pt, 4.3, 4.37) * (1 - ramp(pt, 4.46, 4.52)));
    pop($('hint'), ramp(pt, 4.2, 4.27) * (1 - ramp(pt, 4.46, 4.52)));

    /* parts under the balance. Short screens give the totals and the help notice's room to the models. */
    const ai = ramp(pt, 6.1, 6.28), rest = 1 - ramp(pt, 6.08, 6.21), tight = !big || svh < 780;
    let h = baseH;
    h += setFold('sums', tight ? rest : 1); h += setFold('help', tight ? rest : 1);
    h += setFold('models', ai);
    h += setFold('over', ramp(pt, 5.44, 5.54) * (1 - ramp(pt, 5.98, 6.1)));

    /* phones: the paper stands on the bottom edge with the strip on top of it. Spare height goes to the scene.
       Paper heights change only while the paper itself is faded out, so the strip never comes off it. */
    let free;
    if (!big) {
      const H = pt < 2.5 ? mix(0, visitH, ramp(pt, 2, 2.16)) : pt < 5 ? mix(visitH, h, ramp(pt, 2.92, 2.99)) : mix(h, fanH, ramp(pt, 6.95, 7.06));
      const fit = Math.min(1, (floor - under - 4) / (Math.max(H, 1) + stripH)), top = Math.round(floor - under - H * fit);
      $('desk').style.height = H + 'px';
      $('desk').style.transform = `translateY(${top}px)` + (fit < 1 ? ` scale(${fit})` : '');
      free = top - stripH * fit;
      strip.style.visibility = sIn > 0.001 ? 'visible' : 'hidden';
      strip.style.transform = `translateY(${(1 - sIn) * off}px)`;
      strip.classList.toggle('alone', pt <= 2 || pt >= 6.99);
      const now = Math.min(beats.length, Math.max(1, Math.floor(t + 0.01))) - 1;
      says.forEach((p, i) => { p.style.opacity = i === now ? 1 : 0; });
      dots.forEach((d, i) => d.classList.toggle('on', i === now));
    } else {
      $('desk').style.height = '';
      $('desk').style.transform = `scale(${1 + close * 0.03})`;
    }

    /* page one: the total lights up on its own */
    const alone = ramp(pt, 3.34, 3.48) * (1 - ramp(pt, 4, 4.08));

    /* the insurer statement slides over the rows, and the same amount lights up on both papers */
    const eob = ramp(pt, 4.52, 4.7), eobOut = ramp(pt, 5.02, 5.1), out = 1 - ramp(pt, 5, 5.08);
    place($('eob'), eob, (1 - eob) * innerWidth, -eobOut * 26, mix(4, 0, eob), 1 - eobOut);
    lit($('oon'), ramp(pt, 4.7, 4.77)); lit($('eobDue'), ramp(pt, 4.76, 4.82));
    lit(bal, Math.max(alone, ramp(pt, 4.79, 4.85) * out));
    const joined = ramp(pt, 4.82, 4.9);
    join.style.opacity = joined > 0 ? out : 0;
    join.firstChild.style.strokeDashoffset = 1 - joined;
    join.children[1].style.opacity = joined > 0 ? 1 : 0; join.children[2].style.opacity = joined >= 0.98 ? 1 : 0;

    /* the in-network share. The billed amount is struck and the lawful share appears beside it. */
    const share = ramp(pt, 5.16, 5.34), shareOut = ramp(pt, 5.62, 5.7);
    place($('share'), share, 0, (1 - share) * svh * 0.6 - shareOut * 26, mix(5, 0, share), ramp(pt, 5.16, 5.2) * (1 - shareOut));
    const strike = ramp(pt, 5.36, 5.46) * (1 - ramp(pt, 5.98, 6.06));
    bal.style.setProperty('--strike', strike);
    fixed.style.visibility = strike < 0.02 ? 'hidden' : '';

    /* the dispute steps follow, while the struck balance and the share stay in sight under them */
    const act = ramp(pt, 5.7, 5.84), actOut = ramp(pt, 6, 6.08);
    place($('act'), act, 0, (1 - act) * svh * 0.6 - actOut * 26, mix(5, 0, act), ramp(pt, 5.68, 5.74) * (1 - actOut));

    /* model marks */
    setMode(pt >= 6.1 && pt < 7 ? 'ai-' + model : 'none');

    /* four sample bills fan out from one stack */
    const deal = ramp(pt, 7.1, 7.32), fanIn = ramp(pt, 7.02, 7.1);
    place(fan, fanIn, 0, 0, 0, fanIn);
    minis.forEach((m, i) => { m.style.transform = `translate(${(1 - deal) * (i % 2 ? -52 : 52)}%, ${(1 - deal) * (i > 1 ? -52 : 52)}%) rotate(${mix((i - 1.5) * 3, 0, deal)}deg)`; });
    if (fan.inert !== fanIn < 0.5) fan.inert = fanIn < 0.5;

    /* lines under another paper, or on a bill that is not there yet, cannot be tapped or reached by keyboard.
       The rows wake up as soon as they are half faded in. After that each whole row in sight stays tappable:
       a slip that covers a row puts it to sleep, and a row that the slip cuts through is hidden. */
    const slipOn = [[$('eob'), eob > 0.02 && eobOut < 0.98], [$('share'), share > 0.02 && shareOut < 0.98], [$('act'), act > 0.02 && actOut < 0.98]];
    const billBox = bill.getBoundingClientRect();
    const cuts = slipOn.filter(([, on]) => on).map(([s]) => s.getBoundingClientRect()).filter((b) => b.height > 0 && b.bottom > billBox.top && b.top < billBox.bottom && b.right > billBox.left && b.left < billBox.right);
    rows.forEach((r) => {
      const rb = r.getBoundingClientRect(), over = cuts.some((b) => rb.bottom > b.top + 1 && rb.top < b.bottom - 1), cut = over && cuts.some((b) => rb.top < b.top - 1 && rb.bottom > b.top + 1);
      r.style.visibility = cut ? 'hidden' : '';
      if (r.inert !== over) r.inert = over;
    });
    /* the totals lie under every slip, so they never show as a cut line of text below one */
    folds.sums.firstChild.style.visibility = cuts.length || rowsOn < 0.5 ? 'hidden' : '';
    const covered = rowsOn < 0.5 || shown < 0.5;
    if (lines.inert !== covered) lines.inert = covered;
    const asleep = shown < 0.5 || (big && bIn < 0.15);
    if (bill.inert !== asleep) bill.inert = asleep;
    /* an open explainer closes when the beat changes. The change counts a little early,
       before the rows wake up at the start of a beat, so a row tapped there stays open as the scroll comes to rest */
    const beatNow = Math.floor(t + 0.03);
    if (V2Bill.openIn($('desk')) && beatNow !== openBeat) V2Bill.close();
    openBeat = beatNow;

    /* 3D */
    const s = big ? sample(large, t) : sample(small, t, free);
    s.ay = s.ay * svh / stageH;
    stage.style.setProperty('--side', 1 - ramp(t, 0.1, 0.7));
    $('cool').style.opacity = s.cool * 0.16;
    /* the sets change at 2, 3 and 4 behind a short dip to dark. With reduced motion they just change. */
    const dip = (at) => ramp(t, at - 0.07, at - 0.015) * (1 - ramp(t, at + 0.02, at + 0.1));
    $('dip').style.opacity = calm.matches ? 0 : Math.max(dip(2), dip(3), dip(4));
    const up = ramp(t, 8.05, 8.35), fall = clamp((t - 2) / 0.95);
    Object.assign(s, {
      set: t < 2 ? 0 : t < 3 ? 3 : t < 4 ? 1 : 2, fall, splint: wrap, up,
      smile: t < 2 ? 1 : up * 0.7,
      wince: t < 2 ? 0 : t < 3 ? ramp(fall, 0.27, 0.42) : t < 4 ? 0.3 * (1 - ramp(t, 3.5, 3.7)) : 0
    });
    V2Scene.set(s);
  }

  /* a finished card fades as it leaves, so two never overlap. Its text stays readable for screen readers. */
  function fadeCards() {
    const s = scrollY + vh;
    cards.forEach((c, i) => {
      if (i === cards.length - 1) return;
      c.style.opacity = wide.matches ? 1 - clamp((s - stops[i + 2]) / 200) : '';
    });
    $('cue').style.opacity = 1 - clamp((scrollY / svh - 0.04) / 0.16);
    $('hero').style.opacity = wide.matches ? 1 - clamp((scrollY / svh - 0.35) / 0.4) : 1;
  }

  let T = null, last = 0, raf = 0, visible = true;
  /* with reduced motion each beat jumps to finished states instead of moving with the scroll.
     The fall is parked on the steps with the wrist held. Beats that tell two things have two stills: the rows then the statement, the share then the steps */
  const STILLS = [[0, 0], [0.6, 1.5], [2.02, 2.81], [3.02, 3.86], [4.02, 4.9], [5.02, 5.44], [5.55, 5.96], [6.02, 6.56], [6.66, 6.95], [7.02, 7.9], [8.02, 8.95]];
  const settle = (t) => STILLS.reduce((at, [from, still]) => (t >= from ? still : at), 0);
  function frame(now) {
    raf = 0;
    const want = calm.matches ? settle(timeline()) : timeline();
    if (window.__v2Clock !== undefined) now = window.__v2Clock; // capture scripts can set the time
    const dt = Math.min(200, now - last); last = now;
    T = T === null || calm.matches || window.__v2Snap ? want : mix(T, want, 1 - Math.exp(-dt / 85));
    if (Math.abs(T - want) < 0.0005) T = want;
    /* phone browser bars change the visible height. The paper follows the bottom edge smoothly. */
    floor = calm.matches || window.__v2Snap || Math.abs(vh - floor) < 0.5 ? vh : mix(floor, vh, 1 - Math.exp(-dt / 90));
    draw(T); fadeCards();
    V2Scene.render(now, calm.matches);
    window.__v2T = T;
    if (V2Scene.ready && !window.__v2Ready) { stage.classList.add('ready'); window.__v2Ready = true; }
    if (visible && !calm.matches) wake();
  }
  function wake() { if (!raf) raf = requestAnimationFrame(frame); }

  setModel('opus');
  measure();
  let lastW = innerWidth, lastH = innerHeight;
  addEventListener('resize', () => {
    /* phone browser bars change only the height a little. Avoid a jump for that. */
    if (innerWidth === lastW && Math.abs(innerHeight - lastH) < 130 && probe.offsetHeight === svh && !wide.matches) { vh = innerHeight; stops[0] = vh; measurePapers(); wake(); return; }
    lastW = innerWidth; lastH = innerHeight; measure(); wake();
  });
  addEventListener('scroll', wake, { passive: true });
  calm.addEventListener('change', wake);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); }).observe(stage);
  V2Scene.onready = () => { V2Scene.resize(); wake(); };
  if (document.fonts) document.fonts.ready.then(() => { measure(); wake(); });
  wake();
})();
