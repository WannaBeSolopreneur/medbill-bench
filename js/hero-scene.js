/* Hero: a hospital bill in 3D. A light plane sweeps down it. Above the light the paper turns into an X-ray,
   and rows with a trap lift off the page and get an HTML label. Three.js loads only if WebGL works. */
(function () {
  "use strict";
  const W = 3.1, H = 4.4, PX = 400;             // sheet size in world units, texture pixels per unit
  const ROW_TOP = 0.95, ROW_H = 0.33, ROW_GAP = 0.115;
  const ROWS = [
    { code: "70450", text: "CT scan of the head", amt: "$429.02" },
    { code: "70450", text: "CT scan of the head", amt: "$429.02", tag: ["Billed twice", "one scan, two charges"] },
    { code: "73562 RT", text: "Knee X-ray, 3 pictures", amt: "$367.86" },
    { code: "73560 59", text: "Knee X-ray, 1 or 2", amt: "$287.42", tag: ["One job, split in two", "part of the X-ray above"] },
    { code: "29881 RT", text: "Knee scope, trimming", amt: "$18,415.87", tag: ["Extreme markup", "5.51x Medicare's price"] },
    { code: "99222", text: "Hospital care, day 1", amt: "$422.60", tag: ["Surprise doctor bill", "$240.95 over the limit"] },
    { code: "Income", text: "3 people, $41,500", amt: "Uninsured", tag: ["Charity care missed", "low family income"] },
  ];
  const rowY = (i) => ROW_TOP + i * (ROW_H + ROW_GAP);   // distance from the top edge

  function canvas(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; }

  /* part: "sheet" draws the page, "rows" draws only the line items. film: X-ray colors. */
  function draw(part, film) {
    const c = canvas(W * PX, H * PX), g = c.getContext("2d");
    const ink = film ? "#c4fbec" : "#17262a", dim = film ? "#74bfb1" : "#5a6c70", base = film ? "#10343a" : "#f6f9f8", rule = film ? "#1f5650" : "#cfdbd8";
    const L = 0.2 * PX, R = (W - 0.2) * PX, y = (v) => v * PX;
    if (part === "sheet") {
      g.fillStyle = base; g.fillRect(0, 0, c.width, c.height);
      g.fillStyle = ink; g.font = '700 62px "Atkinson Hyperlegible Next", sans-serif'; g.fillText("Itemized statement", L, y(0.38));
      g.fillStyle = dim; g.font = '400 30px "Atkinson Hyperlegible Next", monospace'; g.fillText("Made-up test bill", L, y(0.54));
      g.fillStyle = film ? "#4f9a8d" : "#cb2f2a"; g.fillRect(L, y(0.68), R - L, 5);
      g.font = '600 26px "Atkinson Hyperlegible Next", monospace'; g.fillStyle = dim;
      g.fillText("CODE", L + 16, y(0.85)); g.fillText("SERVICE", L + 270, y(0.85)); g.textAlign = "right"; g.fillText("CHARGE", R - 16, y(0.85)); g.textAlign = "left";
      ROWS.forEach((r, i) => { g.fillStyle = film ? "#0a2327" : "#e3ebe9"; g.fillRect(L, y(rowY(i)), R - L, y(ROW_H)); });
      g.fillStyle = rule;
      [[0, 0.62], [0, 0.44]].forEach(([x, w], i) => g.fillRect(L + x, y(4.12 + i * 0.1), (R - L) * w, 14));
    } else {
      ROWS.forEach((r, i) => {
        const bad = !!r.tag, t = y(rowY(i)), mid = t + y(ROW_H) / 2 + 12;
        g.fillStyle = film ? (bad ? "#b32f27" : "#1a4a50") : "#ffffff"; g.fillRect(L, t, R - L, y(ROW_H));
        if (film && bad) { g.fillStyle = "#ff6a5c"; g.fillRect(L, t, 10, y(ROW_H)); }
        g.fillStyle = film && bad ? "#fff1ee" : ink;
        g.font = '600 38px "Atkinson Hyperlegible Next", monospace'; g.fillText(r.code, L + 26, mid);
        g.textAlign = "right"; g.fillText(r.amt, R - 18, mid); g.textAlign = "left";
        g.font = '400 29px "Atkinson Hyperlegible Next", monospace'; g.fillStyle = film && bad ? "#ffd0ca" : dim;
        if (r.amt.length < 10) g.fillText(r.text, L + 270, mid - 2); else g.fillText("Knee scope", L + 270, mid - 2);
      });
    }
    return c;
  }

  /* The papers behind the bill. */
  function backSheet(title, sub, color) {
    const c = canvas(W * 200, H * 200), g = c.getContext("2d");
    g.fillStyle = "#c9d6d3"; g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = color; g.fillRect(0, 0, c.width, 16);
    g.fillStyle = "#2c4045"; g.font = '700 40px "Atkinson Hyperlegible Next", sans-serif'; g.fillText(title, 36, 84);
    g.font = '400 20px "Atkinson Hyperlegible Next", monospace'; g.fillText(sub, 36, 118);
    g.fillStyle = "#a4b7b3";
    for (let i = 0; i < 15; i++) g.fillRect(36, 165 + i * 42, (c.width - 72) * [1, 0.8, 0.92, 0.66][i % 4], 12);
    return c;
  }

  function hasWebGL() {
    try { const g = document.createElement("canvas").getContext("webgl2"); if (!g) return false; const x = g.getExtension("WEBGL_lose_context"); if (x) x.loseContext(); return true; } catch (e) { return false; }
  }
  const loadScript = (src) => new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });

  function build(box) {
    const T = window.THREE, reduced = window.MBB.reduced;
    const holder = document.getElementById("scanner-gl"), tagBox = document.getElementById("scanner-tags"), toggle = document.getElementById("scan-toggle");
    const renderer = new T.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.outputColorSpace = T.LinearSRGBColorSpace;   // textures already hold screen colors
    holder.append(renderer.domElement);
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(30, 1, 0.1, 60);
    const bill = new T.Group();
    scene.add(bill);

    const tex = (c) => { const t = new T.CanvasTexture(c); t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t; };
    const scan = { value: 0 }, glow = { value: 1 };
    const xray = (part) => new T.ShaderMaterial({
      uniforms: { paper: { value: tex(draw(part, false)) }, film: { value: tex(draw(part, true)) }, scan, glow },
      vertexShader: "varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }",
      fragmentShader: `uniform sampler2D paper; uniform sampler2D film; uniform float scan; uniform float glow; varying vec2 vUv;
        void main(){ float edge=1.0-scan; float done=smoothstep(edge-.002,edge+.002,vUv.y);
          vec3 c=mix(texture2D(paper,vUv).rgb,texture2D(film,vUv).rgb,done);
          float d=vUv.y-edge; float near=exp(-abs(d)*(d>0.0?16.0:55.0))*glow;
          c+=vec3(.20,.84,.70)*near*(d>0.0?.55:.35); gl_FragColor=vec4(c,1.0); }`,
    });

    const sheet = new T.Mesh(new T.PlaneGeometry(W, H), xray("sheet"));
    const edge = new T.Mesh(new T.BoxGeometry(W, H, 0.03), new T.MeshBasicMaterial({ color: 0x8fa5a1 }));
    edge.position.z = -0.02;
    bill.add(edge, sheet);

    /* Line items: a thin box for the body and a face that shares the page's texture space. */
    const rowMat = xray("rows"), rw = W - 0.4;
    const sideOk = new T.MeshBasicMaterial({ color: 0x9db3af }), sideBad = new T.MeshBasicMaterial({ color: 0xc23a30 });
    const rows = ROWS.map((r, i) => {
      const g = new T.Group(), top = rowY(i), face = new T.PlaneGeometry(rw, ROW_H), uv = face.attributes.uv;
      for (let k = 0; k < uv.count; k++) uv.setXY(k, (0.2 + uv.getX(k) * rw) / W, 1 - (top + (1 - uv.getY(k)) * ROW_H) / H);
      const front = new T.Mesh(face, rowMat), body = new T.Mesh(new T.BoxGeometry(rw, ROW_H, 0.05), r.tag ? sideBad : sideOk);
      front.position.z = 0.027;
      g.add(body, front);
      g.position.set(0, H / 2 - top - ROW_H / 2, 0.03);
      bill.add(g);
      let tag = null;
      if (r.tag) { tag = window.MBB.el(`<div class="scan-tag"><i></i><div><b>${r.tag[0]}</b><span>${r.tag[1]}</span></div></div>`); tagBox.append(tag); }
      return { g, tag, at: (top + ROW_H / 2) / H, lift: 0 };
    });

    const backs = [["Explanation of Benefits", "From your insurer", "#00806b", 1], ["Doctor bill", "A separate bill", "#c26a14", 2]].map(([a, b, c, k]) => {
      const m = new T.Mesh(new T.PlaneGeometry(W, H), new T.MeshBasicMaterial({ map: tex(backSheet(a, b, c)), color: k === 1 ? 0xa9bcb8 : 0x7d9290, side: T.DoubleSide }));
      bill.add(m);
      return { m, k };
    });

    /* The light: a flat plane at a right angle to the page, plus a bright line where it touches. */
    const gc = canvas(256, 64), gg = gc.getContext("2d"), grad = gg.createLinearGradient(0, 0, 0, 64);
    grad.addColorStop(0, "rgba(52,214,180,0)"); grad.addColorStop(1, "rgba(120,255,226,.85)");
    gg.fillStyle = grad; gg.fillRect(0, 0, 256, 64);
    const beamMat = new T.MeshBasicMaterial({ map: tex(gc), transparent: true, blending: T.AdditiveBlending, depthWrite: false, side: T.DoubleSide });
    const beam = new T.Mesh(new T.PlaneGeometry(W + 0.5, 1.5), beamMat);
    beam.rotation.x = Math.PI / 2; beam.position.z = 0.78;
    const lineMat = new T.MeshBasicMaterial({ color: 0xc8fff0, transparent: true });
    const line = new T.Mesh(new T.BoxGeometry(W + 0.5, 0.014, 0.014), lineMat);
    line.position.z = 0.07;
    const light = new T.Group();
    light.add(beam, line);
    bill.add(light);

    let vw = 1, vh = 1, small = false;
    function resize() {
      vw = holder.clientWidth; vh = holder.clientHeight; const room = box.clientWidth;   // the canvas is wider than its column
      small = room < 560;
      renderer.setSize(vw, vh, false);
      camera.aspect = vw / vh;
      const tan = Math.tan(camera.fov * Math.PI / 360);
      /* leave room on the right for the labels */
      camera.position.z = Math.max((H + 0.75) / (2 * tan), (small ? W + 2.05 : W + 2.12) / (2 * tan * room / vh));
      bill.position.x = (small ? -0.82 : -0.78) + (vw - room) * tan * camera.position.z / vh;
      camera.updateProjectionMatrix();
    }

    const mouse = { x: 0, y: 0, tx: 0, ty: 0 }, v = new T.Vector3();
    let scroll = 0, t = 0, auto = !reduced;
    const SWEEP = 6.5, HOLD = 5, BACK = 0.9;

    function frame(dt) {
      if (auto) t = (t + dt) % (SWEEP + HOLD + BACK);
      if (!auto) { scan.value = 1.02; glow.value = 0; }
      else if (t < SWEEP) { scan.value = -0.03 + 1.05 * (t / SWEEP); glow.value = 1; }
      else if (t < SWEEP + HOLD) { scan.value = 1.02; glow.value = 0; }
      else { const p = (t - SWEEP - HOLD) / BACK; scan.value = 1.02 - 1.05 * p * p * (3 - 2 * p); glow.value = 0.5; }
      const lit = auto && t < SWEEP ? Math.min(1, t * 2, (SWEEP - t) * 3) : 0;
      light.visible = lit > 0.01;
      beamMat.opacity = lit * 0.75; lineMat.opacity = lit;
      light.position.y = H / 2 - scan.value * H;

      const ease = auto || !reduced ? 1 - Math.pow(0.002, dt) : 1;
      mouse.x += (mouse.tx - mouse.x) * ease; mouse.y += (mouse.ty - mouse.y) * ease;
      const s = reduced ? 0 : scroll;
      bill.rotation.set(-0.1 + mouse.y * 0.1 - s * 0.35, 0.3 + mouse.x * 0.16 + s * 0.5, 0.02 - s * 0.05);
      bill.position.y = s * 0.5 + (reduced ? 0 : Math.sin(performance.now() / 1700) * 0.03);
      backs.forEach(({ m, k }) => { m.position.set(-0.13 * k - s * 0.35 * k, 0.07 * k + s * 0.12 * k, -0.32 * k - s * 1.1 * k); m.rotation.z = 0.035 * k; });
      bill.updateMatrixWorld();

      rows.forEach((r) => {
        const hit = !!r.tag && scan.value > r.at;
        r.lift += ((hit ? 1 : 0) - r.lift) * ease;
        r.g.position.z = 0.03 + r.lift * (0.2 + s * 0.35);
        r.g.updateMatrixWorld();
        if (!r.tag) return;
        r.tag.classList.toggle("on", hit && s < 0.75);
        v.set(rw / 2, 0, 0.03).applyMatrix4(r.g.matrixWorld).project(camera);
        const x = Math.min((v.x + 1) / 2 * vw, vw - r.tag.offsetWidth - 6), y = (1 - v.y) / 2 * vh - r.tag.offsetHeight / 2;
        r.tag.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;
      });
      renderer.render(scene, camera);
    }

    let raf = 0, last = 0, visible = true;
    function loop(now) { raf = requestAnimationFrame(loop); frame(Math.min(0.1, (now - last) / 1000)); last = now; }
    function run() {
      const on = visible && !document.hidden && !reduced;
      if (on && !raf) { last = performance.now(); raf = requestAnimationFrame(loop); }
      if (!on && raf) { cancelAnimationFrame(raf); raf = 0; }
    }

    box.classList.add("has-gl");
    resize(); frame(1);
    new ResizeObserver(() => { resize(); frame(reduced ? 1 : 0); }).observe(box);
    if (!reduced) {
      new IntersectionObserver((e) => { visible = e[e.length - 1].isIntersecting; run(); }).observe(box);
      document.addEventListener("visibilitychange", run);
      addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") { mouse.tx = e.clientX / innerWidth * 2 - 1; mouse.ty = e.clientY / innerHeight * 2 - 1; } }, { passive: true });
      const hero = document.getElementById("top");
      const onScroll = () => { const r = box.getBoundingClientRect(), from = r.top + scrollY > innerHeight * 0.5 ? r.top + scrollY - innerHeight * 0.3 : 0; scroll = Math.max(0, Math.min(1, (scrollY - from) / (hero.offsetHeight * 0.85))); };
      addEventListener("scroll", onScroll, { passive: true }); onScroll();
      toggle.hidden = false;
      toggle.addEventListener("click", () => { auto = !auto; if (auto) t = 0; toggle.textContent = auto ? "Pause scan" : "Play scan"; });
    }
    renderer.domElement.addEventListener("webglcontextlost", (e) => { e.preventDefault(); visible = false; run(); tagBox.replaceChildren(); toggle.hidden = true; box.classList.remove("has-gl"); });
    run();
  }

  window.MBB.scanner = async function () {
    const box = document.getElementById("scanner");
    if (!hasWebGL()) return;
    try {
      const fonts = ['700 40px "Atkinson Hyperlegible Next"', '400 30px "Atkinson Hyperlegible Next"', '600 30px "Atkinson Hyperlegible Next"'].map((f) => document.fonts.load(f));
      await Promise.all([loadScript("vendor/three.classic.min.js"), ...fonts]);
      build(box);
    } catch (e) { box.classList.remove("has-gl"); }
  };
})();
