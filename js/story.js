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
  const TICK = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 8.5l3.6 3.8L13.5 4"/></svg>';
  const CROSS = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 3.5l9 9M12.5 3.5l-9 9"/></svg>';

  /* build the bill, then add the parts only the story uses */
  const ID = 'MBB3-022', bill = $('bill'), due = D.cases[ID].balance.amt;
  bill.innerHTML = V2Bill.render(ID);
  const lines = bill.querySelector('.lines'), rows = [...lines.querySelectorAll('.row')], bal = bill.querySelector('.bal');
  rows.forEach((r) => r.querySelector('small').insertAdjacentHTML('afterend', '<em>False alarm</em>'));
  const xray = rows[D.cases[ID].lines.findIndex((l) => l.status.includes('gap'))];
  xray.querySelector('.d').insertAdjacentHTML('beforeend', '<i class="tag" id="codeTag">Ask for the code</i>');
  bill.querySelector('header').insertAdjacentHTML('beforeend', '<i class="tag" id="hint">Tap any row</i>');
  bal.querySelector('.bl').innerHTML = '<span>Balance due</span><i class="tag" id="sawTag">What the AI saw</i>';
  const balBadge = bal.querySelector('.badge'), total = bal.querySelector('b'), balLabel = bal.querySelector('.bl span');
  const badges = [...rows, bal, bill.querySelector('.help')].map((r) => r.querySelector('.badge'));

  /* parts of the bill that open and close. Rows never do, because they must stay tappable. */
  const wrap = (el) => { const f = document.createElement('div'); f.className = 'fold'; el.replaceWith(f); f.appendChild(el); return f; };
  const folds = { sums: wrap(bill.querySelector('.sums')), help: wrap(bill.querySelector('.help')) }, foldH = {};
  const MODELS = [['opus', 'Claude Opus 5.6', 'with lookup tools'], ['ministral', 'Ministral 3B', 'with lookup tools'], ['gemma', 'Gemma 3 12B', 'from memory']];
  bal.insertAdjacentHTML('afterend', `
    <div class="fold" id="overFold"><p class="after"><i class="tag red">$1,066.83 above the share</i><b>$349.42</b></p></div>
    <div class="fold" id="saveFold"><p class="after"><i class="tag green">Save $1,066.83</i><span>if corrected</span></p></div>
    <div class="fold" id="modelFold"><div class="models">
      <div class="pick" role="group" aria-label="Choose a model to see its saved result on this bill">${MODELS.map(([k, name, setup]) => {
        const m = D.models[k], ok = m.state === 'ok';
        return `<button type="button" data-model="${k}"><b>${name}</b><span>${setup}</span><strong class="${ok ? 'is-ok' : 'is-issue'}">${ok ? TICK + 'Caught' : CROSS + 'Missed'}</strong><span>said Avery owes</span><b class="owed">${m.owed}</b></button>`;
      }).join('')}</div>
      <button type="button" class="detail-btn" data-doc="model" aria-haspopup="dialog"><span id="mMore"></span><svg class="go" viewBox="0 0 8 14" aria-hidden="true"><path d="M1.5 1.5L6.5 7l-5 5.5"/></svg></button>
    </div></div>`);
  folds.over = $('overFold'); folds.save = $('saveFold'); folds.models = $('modelFold');
  function setFold(name, k) { // k: 0 closed, 1 open
    const f = folds[name];
    f.style.height = k >= 1 ? '' : k * foldH[name] + 'px';
    f.style.opacity = k;
    f.style.visibility = k < 0.02 ? 'hidden' : '';
    return k * foldH[name];
  }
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
      body: `<section><dl class="facts"><div><dt>Trap found</dt><dd>${m.found}</dd></div><div><dt>False alarms</dt><dd>${m.alarms}</dd></div><div><dt>Said Avery owes</dt><dd>${m.owed}</dd></div></dl></section>
        <section><h4>What it did</h4><p>${m.text}</p>${m.note ? `<p class="proof">${m.note}</p>` : ''}</section>
        <section><h4>All models on this bill</h4><p>This bill has one scored trap. All three large models caught it, with or without tools. The two small models shown here missed it.</p></section>` };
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
    /* the corrected balance is a different row: it turns green and opens its own explanation */
    const fixed = next === 'fixed';
    balLabel.textContent = fixed ? 'Correct balance' : 'Balance due';
    bal.dataset.line = fixed ? 'fixed' : 'balance';
    balBadge.textContent = fixed ? 'OK' : 'Issue';
    [bal, balBadge].forEach((e) => { e.classList.toggle('is-ok', fixed); e.classList.toggle('is-issue', !fixed); });
  }

  /* camera keyframes. Between plateaus the values are eased.
     beat: which scene to show (0 room, 1 reading the bill, 2 phone, 3 resolved), fractions blend two of them.
     span: metres across the stage, ax and ay: where the target sits on the stage (ay in small-viewport heights).
     On phones the paper stands on the bottom edge and the scene gets the space above it. There, fit is the metres
     seen from the top of the screen to the strip, and at is where the target sits in that space (0 top, 1 strip). */
  const K = (beat, span, ax, ay, o) => ({ beat, span, ax, ay, cool: 0, f0: 0.34, f1: 0.82, ...o });
  const F = (beat, fit, at, o) => ({ beat, fit, at, cool: 0, ...o });
  const hero = { f0: 0.86, f1: 1.05, open: 1 };
  const small = [
    [0, K(0, 1.12, 0.48, 0.75, hero)],
    [0.08, K(0, 1.12, 0.48, 0.75, hero)],
    [0.95, F(0, 1.02, 0.58, { open: 0 })],
    [1.88, F(0, 1.02, 0.58)],
    [2.2, F(1, 1.02, 0.58)],
    [2.95, F(1, 1.02, 0.58)],
    [3.4, F(1, 0.98, 0.58)],
    [3.95, F(1, 0.98, 0.58)],
    [4.35, F(1, 1.02, 0.58, { cool: 1 })],
    [4.95, F(1, 1.02, 0.58, { cool: 1 })],
    [5.3, F(2, 1.02, 0.6, { cool: 0.55 })],
    [5.95, F(2, 1.02, 0.6, { cool: 0.55 })],
    [6.4, F(3, 1.02, 0.6)],
    [7, F(3, 1.02, 0.6)]
  ];
  const L = (beat, span, o) => K(beat, span, 0.47, 0.5, { f0: 0.72, f1: 1, ...o });
  const large = [
    [0, L(0, 2.1, { ax: 0.73, ay: 0.64, open: 1 })],
    [0.08, L(0, 2.1, { ax: 0.73, ay: 0.64, open: 1 })],
    [0.95, L(0, 2.8, { open: 0 })],
    [1.95, L(0, 2.8)],
    [2.3, L(1, 2.7)],
    [2.95, L(1, 2.7)],
    [3.4, L(1, 2.4)],
    [3.95, L(1, 2.4)],
    [4.35, L(1, 2.7, { cool: 1 })],
    [4.95, L(1, 2.7, { cool: 1 })],
    [5.3, L(2, 2.8, { cool: 0.55 })],
    [5.95, L(2, 2.8, { cool: 0.55 })],
    [6.4, L(3, 2.8)],
    [7, L(3, 2.8)]
  ];
  /* turns one phone key into stage units for the space that is free right now */
  function settleKey(k, free) {
    const w = stage.clientWidth;
    /* hero spans are set for a 390 by 844 phone. Shorter or wider screens zoom out, so the person keeps the same share of the height */
    if (k.fit === undefined) return { ...k, span: k.span * Math.max(1, w / svh / (390 / 844)) };
    /* the room is only so wide. When the space is too low for the whole view, the head stays in and the desk is cut. */
    const span = Math.min(3.4, k.fit * w / Math.max(free, 40));
    return { beat: k.beat, span, ax: 0.5, ay: k.at * k.fit * w / span / svh, cool: k.cool, f0: (free - 40) / svh, f1: (free + stripH) / svh, open: k.open || 0 };
  }
  function sample(keys, t, free) {
    let i = 0;
    while (i < keys.length - 2 && t > keys[i + 1][0]) i++;
    let [a, A] = keys[i], [b, B] = keys[i + 1];
    if (free !== undefined) { A = settleKey(A, free); B = settleKey(B, free); }
    const k = ramp(t, a, b), out = {};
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
  let vh = 1, svh = 1, stageH = 1, stops = [], visitH = 1, baseH = 1, stripH = 0, under = 10, floor = 0;
  function measure() {
    measurePage(); measurePapers(); V2Scene.resize();
  }
  function measurePage() {
    vh = innerHeight; svh = probe.offsetHeight || vh; stageH = stage.clientHeight; floor = vh;
    beats.forEach((b) => { b.style.height = Math.round(b.dataset.len * svh) + 'px'; });
    const top = flow.getBoundingClientRect().top + scrollY;
    stops = [vh];
    beats.forEach((b) => stops.push(top + b.offsetTop));
    stops.push(top + flow.offsetHeight);
  }
  function measurePapers() { // with every folding part open
    under = inset.offsetHeight;
    for (const n in folds) { folds[n].style.height = ''; foldH[n] = folds[n].offsetHeight; }
    visitH = $('visit').offsetHeight; stripH = strip.offsetHeight;
    baseH = bill.offsetHeight - Object.values(foldH).reduce((a, b) => a + b, 0);
    /* the slips cover the rows and stop just above the balance */
    const balTop = bal.offsetTop;
    [$('eob'), $('share'), $('act')].forEach((s) => { s.style.top = Math.max(2, balTop - 9 - s.offsetHeight) + 'px'; });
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
    return 7;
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

    /* visit notes. They are fully gone at 1.95, before any part of the bill shows at 1.96. */
    const vIn = ramp(t, big ? 0.35 : 0.55, 1.02), vOut = ramp(t, 1.88, 1.95);
    place($('visit'), vIn, 0, (1 - vIn) * off, big ? mix(5, -0.7, vIn) : mix(4, 0, vIn), 1 - vOut);
    ticks.forEach((k, i) => pop(k, ramp(t, 1.12 + i * 0.12, 1.2 + i * 0.12)));
    pop($('writeTag'), ramp(t, 1.48, 1.56));

    /* the bill, with every row already open */
    const bIn = ramp(t, 1.96, 2.14), close = ramp(t, 3.05, 3.4) * (1 - ramp(t, 4, 4.2));
    /* on phones it fades in where it stands, attached under the strip, right after the notes are gone */
    const shown = big ? bIn : ramp(t, 1.95, 1.99);
    if (big) place(bill, bIn, 0, (1 - bIn) * off, mix(-4, 0.4, bIn)); else place(bill, shown, 0, 0, 0, shown);
    badges.forEach((b, i) => pop(b, ramp(t, 2.14 + i * 0.05, 2.22 + i * 0.05)));
    pop($('codeTag'), ramp(t, 2.48, 2.56) * (1 - ramp(t, 3.02, 3.1)));
    pop($('hint'), ramp(t, 2.56, 2.64) * (1 - ramp(t, 3.02, 3.1)));

    /* parts under the balance. Short screens give the totals and the help notice's room to the models. */
    const ai = ramp(t, 5.1, 5.24) * (1 - ramp(t, 5.96, 6.06)), tight = !big || svh < 780;
    let h = baseH;
    h += setFold('sums', tight ? 1 - ai : 1); h += setFold('help', tight ? 1 - ai : 1);
    h += setFold('models', ai);
    h += setFold('over', ramp(t, 4.6, 4.72) * (1 - ramp(t, 4.98, 5.08)));
    h += setFold('save', ramp(t, 6.4, 6.52));

    /* phones: the paper stands on the bottom edge with the strip on top of it. Spare height goes to the scene.
       The strip reaches the bill's height while the notes fade, so the bill never starts below the screen edge. */
    let free;
    if (!big) {
      const H = mix(visitH, h, ramp(t, 1.88, 1.96)), fit = Math.min(1, (floor - under - 4) / (h + stripH)), top = Math.round(floor - under - H * fit);
      $('desk').style.height = H + 'px';
      $('desk').style.transform = `translateY(${top}px)` + (fit < 1 ? ` scale(${fit})` : '');
      free = top - stripH * fit;
      strip.style.visibility = vIn > 0.001 ? 'visible' : 'hidden';
      strip.style.transform = `translateY(${(1 - vIn) * off}px)`;
      const now = Math.min(5, Math.max(0, Math.floor(t + 0.02) - 1));
      says.forEach((p, i) => { p.style.opacity = (i === Math.min(5, Math.max(0, Math.floor(t + 0.01) - 1))) ? 1 : 0; });
      dots.forEach((d, i) => d.classList.toggle('on', i === now));
    } else {
      $('desk').style.height = '';
      $('desk').style.transform = `scale(${1 + close * 0.03})`;
    }

    /* the insurer statement slides over the rows, and the same amount lights up on both papers */
    const eob = ramp(t, 3.1, 3.38), eobOut = ramp(t, 4.02, 4.18), out = 1 - ramp(t, 4, 4.1);
    place($('eob'), eob, (1 - eob) * innerWidth, -eobOut * 26, mix(4, 0, eob), 1 - eobOut);
    lit($('oon'), ramp(t, 3.42, 3.54)); lit($('eobDue'), ramp(t, 3.54, 3.64));
    lit(bal, ramp(t, 3.6, 3.7) * out);
    const joined = ramp(t, 3.68, 3.82);
    join.style.opacity = joined > 0 ? out : 0;
    join.firstChild.style.strokeDashoffset = 1 - joined;
    join.children[1].style.opacity = joined > 0 ? 1 : 0; join.children[2].style.opacity = joined >= 0.98 ? 1 : 0;

    /* the in-network share. The billed amount is struck and the lawful share appears under it. */
    const share = ramp(t, 4.16, 4.4), shareOut = ramp(t, 4.98, 5.1);
    place($('share'), share, 0, (1 - share) * svh * 0.6 - shareOut * 26, mix(5, 0, share), ramp(t, 4.14, 4.2) * (1 - shareOut));
    total.style.setProperty('--strike', ramp(t, 4.5, 4.62) * (1 - ramp(t, 4.98, 5.06)));

    /* model marks */
    setMode(t >= 5.1 && t < 6.05 ? 'ai-' + model : t >= 6.3 ? 'fixed' : 'none');

    /* the corrected balance and what to do */
    const amount = money(mix(due, D.corrected, ramp(t, 6.24, 6.42)));
    if (total.textContent !== amount) total.textContent = amount;
    const act = ramp(t, 6.3, 6.54);
    place($('act'), act, 0, (1 - act) * svh * 0.6, mix(5, 0, act), ramp(t, 6.28, 6.34));

    /* lines under another paper, or on a bill that is not there yet, cannot be tapped or reached by keyboard.
       The rows wake up as soon as the bill can be read: half faded in on phones, first rows on screen on wide screens */
    /* a slip can land in the middle of a row. Hide any row it cuts through, so only whole rows stay visible above it. */
    const slipOn = [[$('eob'), eob > 0.02 && eobOut < 0.98], [$('share'), share > 0.02 && shareOut < 0.98], [$('act'), act > 0.02]];
    const billBox = bill.getBoundingClientRect();
    const cuts = slipOn.filter(([, on]) => on).map(([s]) => s.getBoundingClientRect()).filter((b) => b.height > 0 && b.bottom > billBox.top && b.top < billBox.bottom && b.right > billBox.left && b.left < billBox.right);
    rows.forEach((r) => {
      const rb = r.getBoundingClientRect();
      const cut = cuts.some((b) => rb.bottom > b.top + 1 && rb.top < b.top - 1 && rb.bottom > b.top);
      r.style.visibility = cut ? 'hidden' : '';
    });
    const covered = (eob > 0.3 && eobOut < 0.7) || (share > 0.3 && shareOut < 0.7) || act > 0.3 || shown < (big ? 0.15 : 0.5);
    if (lines.inert !== covered) lines.inert = covered;
    /* an open explainer closes when the beat changes. The change counts a little early,
       before the rows wake up at the start of beat 2, so a row tapped there stays open as the scroll comes to rest */
    const beatNow = Math.floor(t + 0.03);
    if (V2Bill.openIn($('desk')) && beatNow !== openBeat) V2Bill.close();
    openBeat = beatNow;

    /* 3D */
    const s = big ? sample(large, t) : sample(small, t, free);
    s.ay = s.ay * svh / stageH;
    const fscale = big ? 1 : svh / stageH;
    stage.style.setProperty('--fade0', s.f0 * fscale * 100 + '%');
    stage.style.setProperty('--fade1', s.f1 * fscale * 100 + '%');
    stage.style.setProperty('--glow', s.ay * 100 + '%');
    stage.style.setProperty('--side', 1 - ramp(t, 0.1, 0.7));
    $('cool').style.opacity = s.cool * 0.16;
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
  /* with reduced motion each beat jumps to its finished state instead of moving with the scroll */
  const settle = (t) => (t < 0.6 ? 0 : t < 2.12 ? 1.85 : Math.min(7, Math.floor(t - 0.12) + 0.93));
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
