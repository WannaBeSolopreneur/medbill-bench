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
  const OK = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 8.5l3.6 3.8L13.5 4"/></svg>';
  const WARN = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M8 4.7v3.8M8 11.2v.1"/></svg>';

  /* build the bill, then add the parts only the story uses */
  const ID = 'MBB3-022', bill = $('bill'), due = D.cases[ID].balance.amt;
  bill.innerHTML = V2Bill.render(ID);
  const lines = bill.querySelector('.lines'), rows = [...lines.querySelectorAll('.row')], bal = bill.querySelector('.bal');
  rows.forEach((r) => r.querySelector('small').insertAdjacentHTML('afterend', '<em>False alarm</em>'));
  bal.insertAdjacentHTML('beforeend', '<svg class="pen" aria-hidden="true"><path pathLength="1"/></svg>');
  const help = bill.querySelector('.help'), balBadge = bal.querySelector('.badge');
  bal.insertAdjacentHTML('afterend', '<p class="note" id="note"></p>');
  const note = $('note'), pen = bal.querySelector('.pen'), penPath = pen.firstChild, total = bal.querySelector('b'), balLabel = bal.querySelector('.bl');
  const visitItems = [...$('visit').querySelectorAll('li')];

  /* model selector */
  let model = 'opus';
  const buttons = [...document.querySelectorAll('[data-model]')];
  function setModel(k) {
    const m = D.models[k];
    if (!m) return;
    model = k;
    buttons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.model === k)));
    $('mFound').textContent = m.found; $('mAlarms').textContent = m.alarms; $('mOwed').textContent = m.owed; $('mText').textContent = m.text;
    $('mNote').textContent = m.note || ''; $('mNote').hidden = !m.note;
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
    bal.classList.toggle('ok', !!m && m.state === 'ok');
    bal.classList.toggle('miss', !!m && m.state === 'miss');
    bill.classList.toggle('ai', !!m);
    note.className = 'note' + (m ? ' ' + m.state : '');
    note.innerHTML = m ? (m.state === 'ok' ? OK : WARN) + m.line : '';
    /* the corrected balance is a different row: it turns green and opens its own explanation */
    const fixed = next === 'fixed';
    balLabel.textContent = fixed ? 'Correct balance' : 'Balance due';
    bal.dataset.line = fixed ? 'fixed' : 'balance';
    balBadge.textContent = fixed ? 'OK' : 'Issue';
    [bal, balBadge].forEach((e) => { e.classList.toggle('is-ok', fixed); e.classList.toggle('is-issue', !fixed); });
  }

  /* camera keyframes. Between plateaus the values are eased.
     beat: which scene to show (0 room, 1 reading the bill, 2 phone, 3 resolved), fractions blend two of them.
     span: metres across the stage, ax and ay: where the target sits on the stage (ay in small-viewport heights) */
  const K = (beat, span, ax, ay, o) => ({ beat, span, ax, ay, cool: 0, f0: 0.34, f1: 0.82, ...o });
  const hero = { f0: 0.86, f1: 1.05, open: 1 };
  const small = [
    [0, K(0, 1.12, 0.48, 0.75, hero)],
    [0.08, K(0, 1.12, 0.48, 0.75, hero)],
    [0.95, K(0, 1.74, 0.5, 0.15, { open: 0 })],
    [1.95, K(0, 1.74, 0.5, 0.15)],
    [2.3, K(1, 1.86, 0.5, 0.162)],
    [2.95, K(1, 1.86, 0.5, 0.162)],
    [3.4, K(1, 1.76, 0.5, 0.166)],
    [3.95, K(1, 1.76, 0.5, 0.166)],
    [4.35, K(1, 1.86, 0.5, 0.162, { cool: 1 })],
    [4.95, K(1, 1.86, 0.5, 0.162, { cool: 1 })],
    [5.3, K(2, 2.75, 0.5, 0.105, { cool: 0.55 })],
    [5.95, K(2, 2.75, 0.5, 0.105, { cool: 0.55 })],
    [6.4, K(3, 2.9, 0.5, 0.095)],
    [7, K(3, 2.9, 0.5, 0.095)]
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
  function sample(keys, t) {
    let i = 0;
    while (i < keys.length - 2 && t > keys[i + 1][0]) i++;
    const [a, A] = keys[i], [b, B] = keys[i + 1], k = ramp(t, a, b), out = {};
    for (const n in A) out[n] = mix(A[n], B[n], k);
    return out;
  }

  /* measuring */
  const probe = document.createElement('div');
  probe.style.cssText = 'position:absolute;top:0;height:100svh;width:0;visibility:hidden';
  document.body.appendChild(probe);
  const ruler = document.createElement('div'); // one bill row, measured apart from the folding rows
  ruler.style.cssText = 'position:absolute;top:0;height:var(--row);width:0;visibility:hidden';
  document.body.appendChild(ruler);
  let vh = 1, svh = 1, stageH = 1, stops = [], rowH = 45;
  function measure() {
    vh = innerHeight; svh = probe.offsetHeight || vh; stageH = stage.clientHeight;
    beats.forEach((b) => { b.style.height = Math.round(b.dataset.len * svh) + 'px'; });
    const top = flow.getBoundingClientRect().top + scrollY;
    stops = [vh];
    beats.forEach((b) => stops.push(top + b.offsetTop));
    stops.push(top + flow.offsetHeight);
    rowH = ruler.offsetHeight;
    const w = bal.clientWidth, h = bal.offsetHeight, x = w < 420 ? 4 : 10;
    pen.setAttribute('viewBox', `0 0 ${w} ${h}`);
    penPath.setAttribute('d', `M${w * 0.8} 4 C${w * 0.55} 0 ${w * 0.2} 1 ${x + 14} 6 C${x - 4} 10 ${x - 4} ${h - 9} ${x + 16} ${h - 5} C${w * 0.3} ${h} ${w * 0.75} ${h - 1} ${w - x - 14} ${h - 6} C${w - x + 3} ${h - 11} ${w - x + 3} 9 ${w - x - 18} 5 C${w * 0.85} 1 ${w * 0.76} 1 ${w * 0.68} 5`);
    V2Scene.resize();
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
  const folds = [bill.querySelector('.sums'), help], foldH = [46, 44];
  const shareItems = [...$('share').querySelectorAll('dl div')];
  function draw(t) {
    const big = wide.matches, off = svh * 0.9;

    /* visit notes, then the bill on top of them */
    const vIn = ramp(t, big ? 0.35 : 0.55, 1.02), vOut = ramp(t, 1.95, 2.2);
    place($('visit'), vIn, -vOut * 10, (1 - vIn) * off, mix(5, -0.7, vIn) - vOut * 3, 1 - ramp(t, 2.12, 2.3));
    visitItems.forEach((li, i) => { li.style.opacity = mix(0.12, 1, ramp(t, 1.1 + i * 0.09, 1.24 + i * 0.09)); });
    const bIn = ramp(t, 1.92, 2.16), close = ramp(t, 3.05, 3.4) * (1 - ramp(t, 4, 4.2));
    place(bill, bIn, 0, (1 - bIn) * off, mix(-4, 0.4, bIn));
    const lift = ramp(t, 4.98, 5.2);
    $('desk').style.transform = big ? `scale(${1 + close * 0.03})` : `translateY(${-lift * svh * 0.092 - close * 4}px) scale(${1 + close * 0.025})`;

    /* lines unfold one by one */
    rows.forEach((r, i) => {
      const k = ramp(t, 2.24 + i * 0.09, 2.38 + i * 0.09);
      r.style.height = k >= 1 ? '' : k * rowH + 'px';
      r.style.opacity = k;
      r.style.transform = k >= 1 ? '' : `perspective(500px) rotateX(${(k - 1) * 80}deg)`;
    });

    /* the insurer statement slides over the bill, and the same amount lights up on both */
    const eob = ramp(t, 3.1, 3.38), eobOut = ramp(t, 4.02, 4.18);
    place($('eob'), eob, (1 - eob) * innerWidth, -eobOut * 26, mix(4, -0.6, eob), 1 - eobOut);
    const lit = (el, k) => el.style.setProperty('--hl', k * 100 + '%');
    lit($('oon'), ramp(t, 3.42, 3.56)); lit($('eobDue'), ramp(t, 3.56, 3.68));
    lit(bal, ramp(t, 3.64, 3.78) * (1 - ramp(t, 4.02, 4.16)));

    /* the in-network share */
    const share = ramp(t, 4.16, 4.4), shareOut = ramp(t, 4.98, 5.1);
    place($('share'), share, 0, (1 - share) * svh * 0.6 - shareOut * 26, mix(5, 0.5, share), ramp(t, 4.14, 4.2) * (1 - shareOut));
    shareItems.forEach((d, i) => { d.style.opacity = ramp(t, 4.4 + i * 0.07, 4.48 + i * 0.07); });
    const ring = ramp(t, 4.62, 4.8);
    pen.style.opacity = ring > 0 ? 1 - shareOut : 0;
    penPath.style.strokeDasharray = 1; penPath.style.strokeDashoffset = 1 - ring;

    /* model marks */
    setMode(t >= 5.1 && t < 6.05 ? 'ai-' + model : t >= 6.3 ? 'fixed' : 'none');
    const gap = ramp(t, 5.12, 5.24) * (1 - ramp(t, 5.98, 6.04));
    note.style.height = gap * (!big && svh <= 720 ? 0 : 27) + 'px'; note.style.opacity = gap;
    /* phones need the room, so the printed totals and the hint fold away while the models are shown */
    folds.forEach((f, i) => { f.style.height = big || !gap ? '' : (1 - gap) * foldH[i] + 'px'; f.style.opacity = big ? 1 : 1 - gap; f.style.padding = !big && gap > 0.98 ? '0' : ''; f.style.border = f.style.padding && '0'; });
    help.style.visibility = !big && gap > 0.98 ? 'hidden' : '';

    /* what to say */
    const amount = money(mix(due, D.corrected, ramp(t, 6.24, 6.42)));
    if (total.textContent !== amount) total.textContent = amount;
    const say = ramp(t, 6.3, 6.54);
    place($('say'), say, 0, (1 - say) * svh * 0.6, mix(5, -0.5, say), ramp(t, 6.28, 6.34));

    /* lines under another paper cannot be reached by keyboard either */
    const covered = (eob > 0.3 && eobOut < 0.7) || (share > 0.3 && shareOut < 0.7) || say > 0.3 || t < 2.6;
    if (lines.inert !== covered) lines.inert = covered;
    if (V2Bill.openIn(bill) && Math.floor(t) !== openBeat) V2Bill.close();
    openBeat = Math.floor(t);

    /* 3D */
    const s = sample(big ? large : small, t);
    /* spans are set for a 390 by 844 phone. Shorter or wider screens zoom out, so the person keeps the same share of the height */
    if (!big) s.span *= Math.max(1, stage.clientWidth / svh / (390 / 844));
    if (!big && svh <= 720) { const k = ramp(t, 0.1, 0.9); s.span *= mix(1, 1.3, k); s.ay *= mix(1, 0.7, k); }
    s.ay = s.ay * svh / stageH;
    const fscale = big ? 1 : svh / stageH;
    stage.style.setProperty('--fade0', s.f0 * fscale * 100 + '%');
    stage.style.setProperty('--fade1', s.f1 * fscale * 100 + '%');
    stage.style.setProperty('--glow', s.ay * 100 + '%');
    stage.style.setProperty('--side', 1 - ramp(t, 0.1, 0.7));
    $('cool').style.opacity = s.cool * 0.16;
    V2Scene.set(s);
  }

  /* a finished card fades as it leaves, so it never covers the bill */
  function fadeCards() {
    const s = scrollY + vh;
    cards.forEach((c, i) => {
      if (i === cards.length - 1) return;
      const gone = clamp((s - stops[i + 2]) / (wide.matches ? 200 : 64));
      c.style.opacity = 1 - gone;
      c.style.visibility = gone >= 1 ? 'hidden' : '';
    });
    $('cue').style.opacity = 1 - clamp((scrollY / svh - 0.04) / 0.16);
    $('hero').style.opacity = wide.matches ? 1 - clamp((scrollY / svh - 0.35) / 0.4) : 1;
  }

  let T = null, last = 0, raf = 0, visible = true;
  /* with reduced motion each beat jumps to its finished state instead of moving with the scroll */
  const settle = (t) => (t < 0.6 ? 0 : t < 1.3 ? 1.75 : Math.min(7, Math.floor(t - 0.12) + 0.93));
  function frame(now) {
    raf = 0;
    const want = calm.matches ? settle(timeline()) : timeline();
    if (window.__v2Clock !== undefined) now = window.__v2Clock; // capture scripts can set the time
    const dt = Math.min(200, now - last); last = now;
    T = T === null || calm.matches || window.__v2Snap ? want : mix(T, want, 1 - Math.exp(-dt / 85));
    if (Math.abs(T - want) < 0.0005) T = want;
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
    if (innerWidth === lastW && Math.abs(innerHeight - lastH) < 130 && !wide.matches) { vh = innerHeight; stops[0] = vh; wake(); return; }
    lastW = innerWidth; lastH = innerHeight; measure(); wake();
  });
  addEventListener('scroll', wake, { passive: true });
  calm.addEventListener('change', wake);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); }).observe(stage);
  V2Scene.onready = () => { V2Scene.resize(); wake(); };
  if (document.fonts) document.fonts.ready.then(() => { measure(); wake(); });
  wake();
})();
