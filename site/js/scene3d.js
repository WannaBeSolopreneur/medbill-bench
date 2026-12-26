/* MedBill Bench 3D scene: a patient at home, falling down porch steps, in the ER, and back at the desk
   with a left forearm cast in a sling.
   Classic script. Needs the globals THREE and THREE_GLTF. Exposes window.MedBillScene3D.

   init(canvas, options)      build and start. glb: model path. manual: the page calls step() itself.
                              onready() and onfail(message) report the result.
   setLens({span, ax, ay})    span is the metres seen across the canvas at the target. ax and ay (0..1)
                              say where on the canvas the target lands. Without it the beats set the framing.
   setStory({set, fall, smile, wince, splint, up})  which set is on and the state of the person, see "the story" below.
   setBeat(i, p, snap)        0 room, 1 bill, 2 phone, 3 resolved. p (0..1) moves from beat i to beat i + 1.
   resize()                   call when the canvas box changes.
   pause() / play()           stop or restart the clock.
   setTime(t)                 pause and render the frame at t seconds. Stepping forward is deterministic.
   step(dt, show)             pause and advance by dt seconds, show = false skips the drawing.
   snap()                     jump to the current beat without easing. */
window.MedBillScene3D = (() => {
  'use strict';
  const api = { ready: false };
  const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
  const Q = () => new THREE.Quaternion();
  const mix = (a, b, k) => a + (b - a) * k;
  const smooth = (x, a, b) => THREE.MathUtils.smoothstep(x, a, b);
  const FLOOR = 0.35, DESK = 1.1, WALL = -1.55;
  const DESK_BACK = 0.235, DESK_FRONT = 0.99, DESK_HALF = 0.82;
  const LAMP = { x: 0.395, z: 0.38 };

  let renderer, canvas, room, erRoom, yard, front, home, papers, er, porch, camera, envMap, coolMap, person, sitterPen, slingGroup;
  const bones = {}, rest = {};

  /* ---------- small tools ---------- */
  function random(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
  function paint(w, h, draw, data) {
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = new THREE.CanvasTexture(c);
    if (!data) t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  }
  const tile = (t, x, y) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(x, y); return t; };
  const std = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0, envMapIntensity: 0.4, ...extra });
  function add(parent, geo, mat, x = 0, y = 0, z = 0, cast = true) {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z); m.castShadow = cast; m.receiveShadow = true;
    parent.add(m);
    return m;
  }
  const box = (parent, mat, w, h, d, x, y, z, cast) => add(parent, new THREE.BoxGeometry(w, h, d), mat, x, y, z, cast);
  const lathe = (points, n = 48) => new THREE.LatheGeometry(points.map((p) => new THREE.Vector2(p[0], p[1])), n);
  const wire = (points, r, mat, parent, n = 40, closed = false) =>
    add(parent, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points, closed), n, r, 8, closed), mat);

  /* a slab with rounded corners, lying flat, top face at y = h */
  function slab(w, d, h, r, bevel = 0.001) {
    const s = new THREE.Shape(), x = w / 2 - bevel, y = d / 2 - bevel;
    s.moveTo(-x + r, -y); s.lineTo(x - r, -y); s.quadraticCurveTo(x, -y, x, -y + r); s.lineTo(x, y - r);
    s.quadraticCurveTo(x, y, x - r, y); s.lineTo(-x + r, y); s.quadraticCurveTo(-x, y, -x, y - r);
    s.lineTo(-x, -y + r); s.quadraticCurveTo(-x, -y, -x + r, -y);
    const g = new THREE.ExtrudeGeometry(s, { depth: h - 2 * bevel, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 3, curveSegments: 8 });
    g.rotateX(-Math.PI / 2); g.translate(0, bevel, 0);
    return g;
  }

  /* ---------- painted textures ---------- */
  function woodTexture(seed, tones, planks, data) {
    return paint(2048, 1024, (g, w, h) => {
      const rnd = random(seed), ph = h / planks;
      for (let p = 0; p < planks; p++) {
        g.save(); g.beginPath(); g.rect(0, p * ph, w, ph); g.clip();
        g.fillStyle = data ? '#969696' : tones[p % tones.length]; g.fillRect(0, p * ph, w, ph);
        const cx = rnd() * w, cy = p * ph + ph * (0.3 + rnd() * 0.4), wob = rnd() * 9;
        for (let i = -34; i < 34; i++) { // growth rings, stretched into cathedral arches
          const dark = rnd();
          g.strokeStyle = data ? `rgba(${dark > 0.5 ? 210 : 70},${dark > 0.5 ? 210 : 70},${dark > 0.5 ? 210 : 70},.16)` : `rgba(88,47,18,${0.05 + dark * 0.15})`;
          g.lineWidth = 0.8 + rnd() * 3;
          g.beginPath();
          for (let x = -40; x <= w + 40; x += 32) {
            const u = (x - cx) / w, arch = Math.exp(-u * u * 9) * ph * 0.16 * Math.sign(i || 1);
            const y = cy + i * ph / 42 * (1 + 0.25 * Math.sin(i)) + arch + Math.sin(x * 0.004 + wob + i * 0.05) * 7 + Math.sin(x * 0.013 + wob) * 2;
            x < 0 ? g.moveTo(x, y) : g.lineTo(x, y);
          }
          g.stroke();
        }
        for (let i = 0; i < 620; i++) { // pores
          const x = rnd() * w, y = p * ph + rnd() * ph, len = 12 + rnd() * 90;
          g.strokeStyle = data ? 'rgba(235,235,235,.22)' : rnd() > 0.35 ? `rgba(70,36,14,${0.06 + rnd() * 0.16})` : `rgba(240,196,138,${0.05 + rnd() * 0.12})`;
          g.lineWidth = 0.6 + rnd() * 1.1;
          g.beginPath(); g.moveTo(x, y); g.lineTo(x + len, y + (rnd() - 0.5) * 2); g.stroke();
        }
        g.restore();
        if (p) { g.fillStyle = data ? 'rgba(255,255,255,.5)' : 'rgba(48,24,9,.55)'; g.fillRect(0, p * ph - 1.2, w, 2.4); }
      }
    }, data);
  }
  /* soft cloudy noise, used for plaster and for cloth wear */
  function clouds(size, seed, base, spread, marks) {
    return paint(size, size, (g) => {
      const rnd = random(seed);
      g.fillStyle = `rgb(${base})`; g.fillRect(0, 0, size, size);
      for (let i = 0; i < 260; i++) {
        const r = size * (0.03 + rnd() * 0.16), x = rnd() * size, y = rnd() * size, up = rnd() > 0.5 ? 255 : 0;
        for (const dx of [-size, 0, size]) for (const dy of [-size, 0, size]) {
          if (x + dx + r < 0 || x + dx - r > size || y + dy + r < 0 || y + dy - r > size) continue;
          const f = g.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, r);
          f.addColorStop(0, `rgba(${up},${up},${up},${spread})`); f.addColorStop(1, `rgba(${up},${up},${up},0)`);
          g.fillStyle = f; g.fillRect(x + dx - r, y + dy - r, r * 2, r * 2);
        }
      }
      for (let i = 0; i < marks; i++) {
        const v = rnd() > 0.5 ? 255 : 0;
        g.fillStyle = `rgba(${v},${v},${v},${0.02 + rnd() * 0.05})`;
        g.fillRect(rnd() * size, rnd() * size, 1 + rnd() * 3, 1 + rnd() * 2);
      }
    }, true);
  }
  function weave(n, contrast) {
    return paint(128, 128, (g) => {
      g.fillStyle = '#808080'; g.fillRect(0, 0, 128, 128);
      const c = 128 / n;
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
        const over = (i + j) % 2;
        g.fillStyle = over ? `rgba(255,255,255,${contrast})` : `rgba(0,0,0,${contrast})`;
        g.fillRect(i * c + c * 0.1, j * c + c * 0.1, c * 0.8, c * 0.8);
      }
    }, true);
  }
  const radial = (stops) => paint(256, 256, (g) => {
    const f = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    for (const [at, c] of stops) f.addColorStop(at, c);
    g.fillStyle = f; g.fillRect(0, 0, 256, 256);
  });

  /* ---------- light reflections: a tiny lit room, baked once ---------- */
  function buildEnvironment(cool) {
    const s = new THREE.Scene(), glow = (hex, k) => new THREE.MeshBasicMaterial({ color: new THREE.Color(hex).multiplyScalar(k), side: THREE.DoubleSide });
    add(s, new THREE.BoxGeometry(8, 5, 8), new THREE.MeshBasicMaterial({ color: cool ? 0x5d6d74 : 0x4a3526, side: THREE.BackSide }));
    add(s, new THREE.PlaneGeometry(1.6, 2.2), cool ? glow(0xcfe6ff, 3) : glow(0x6f95d0, 2.4), -2.4, 0.6, -3.8);
    add(s, new THREE.SphereGeometry(0.7), cool ? glow(0xe8f4ff, 4) : glow(0xffc27a, 9), 2.2, 0.6, 1.2);
    add(s, new THREE.PlaneGeometry(5, 5), cool ? glow(0xe4f0f6, 1.5) : glow(0xd9a873, 0.9), 0, 2.4, 0).rotation.x = Math.PI / 2;
    add(s, new THREE.PlaneGeometry(8, 8), cool ? glow(0x6d7f86, 0.6) : glow(0x6a4021, 0.6), 0, -2.4, 0).rotation.x = Math.PI / 2;
    const pm = new THREE.PMREMGenerator(renderer), map = pm.fromScene(s, 0.035).texture;
    pm.dispose();
    return map;
  }

  /* ---------- the room behind the desk (its own scene, drawn first and slightly blurred) ---------- */
  function buildRoom() {
    room = new THREE.Scene();
    room.environment = envMap;
    room.background = new THREE.Color(0x2a1d14);
    const TOP = FLOOR + 2.75, RAIL = FLOOR + 0.93;
    const win = { x: -0.87, y: 2.0, w: 0.98, h: 1.36 };

    /* plaster wall with a hole for the window */
    const s = new THREE.Shape();
    s.moveTo(-4, RAIL - 0.02); s.lineTo(4, RAIL - 0.02); s.lineTo(4, TOP); s.lineTo(-4, TOP); s.closePath();
    const hole = new THREE.Path(), hx = win.w / 2, hy = win.h / 2;
    hole.moveTo(win.x - hx, win.y - hy); hole.lineTo(win.x - hx, win.y + hy); hole.lineTo(win.x + hx, win.y + hy); hole.lineTo(win.x + hx, win.y - hy); hole.closePath();
    s.holes.push(hole);
    const plaster = tile(clouds(512, 5, '218,218,218', 0.022, 2600), 0.7, 0.7);
    plaster.colorSpace = THREE.SRGBColorSpace;
    add(room, new THREE.ShapeGeometry(s), std(0xc8bca8, { map: plaster, bumpMap: plaster, bumpScale: 1.4, roughness: 0.96, envMapIntensity: 0.22 }), 0, 0, WALL, false);

    /* wainscot: rail, panels, baseboard */
    const trim = std(0xb9ae94, { roughness: 0.6, envMapIntensity: 0.25 }), field = std(0xa79d84, { roughness: 0.65, envMapIntensity: 0.22 });
    box(room, field, 8, RAIL - FLOOR, 0.02, 0, (RAIL + FLOOR) / 2, WALL - 0.004, false);
    box(room, trim, 8, 0.028, 0.055, 0, RAIL, WALL + 0.026);
    box(room, trim, 8, 0.045, 0.026, 0, RAIL - 0.036, WALL + 0.012);
    box(room, trim, 8, 0.13, 0.03, 0, FLOOR + 0.065, WALL + 0.014);
    box(room, trim, 8, 0.02, 0.018, 0, FLOOR + 0.14, WALL + 0.012);
    for (let i = -4; i <= 4; i++) {
      const x = i * 0.74 + 0.06, w = 0.58, y0 = FLOOR + 0.23, y1 = RAIL - 0.13, h = y1 - y0, b = 0.024;
      box(room, trim, w, b, 0.016, x, y1, WALL + 0.012); box(room, trim, w, b, 0.016, x, y0, WALL + 0.012);
      box(room, trim, b, h, 0.016, x - w / 2, (y0 + y1) / 2, WALL + 0.012); box(room, trim, b, h, 0.016, x + w / 2, (y0 + y1) / 2, WALL + 0.012);
    }

    /* floor and rug */
    const boards = tile(woodTexture(77, ['#a8703f', '#9b6437', '#b17a47', '#a26a3b', '#965f34'], 7), 3, 9);
    add(room, new THREE.PlaneGeometry(7, 9), std(0xffffff, { map: boards, roughness: 0.55, envMapIntensity: 0.4 }), 0, FLOOR, 1.6, false).rotation.set(-Math.PI / 2, 0, Math.PI / 2); // boards run towards the wall
    const RUG = { w: 2.1, d: 1.6, z: 0.6 };
    const rug = paint(1024, 1024, (g, w, h) => { // flat woven wool: cream field, two quiet bands
      g.fillStyle = '#d8cbb1'; g.fillRect(0, 0, w, h);
      for (const e of [0, 1]) { const y = (v, t) => (e ? h - v - t : v); g.fillStyle = '#9c5c43'; g.fillRect(0, y(70, 34), w, 34); g.fillStyle = '#6d7f80'; g.fillRect(0, y(122, 14), w, 14); g.fillStyle = '#b89a6c'; g.fillRect(0, y(154, 8), w, 8); }
      const rnd = random(8);
      for (let y = 0; y < h; y += 8) for (let x = 0; x < w; x += 16) { const o = (y / 8) % 2 * 8, v = rnd(); g.fillStyle = `rgba(${v > 0.5 ? '255,246,226' : '70,46,28'},${0.05 + rnd() * 0.12})`; g.fillRect(x + o, y, 14, 6); }
      g.fillStyle = 'rgba(60,38,22,.16)'; for (let y = 6; y < h; y += 8) g.fillRect(0, y, w, 2);
    });
    add(room, slab(RUG.w, RUG.d, 0.012, 0.01), std(0xb3a68e, { roughness: 1 }), 0, FLOOR, RUG.z, false);
    add(room, new THREE.PlaneGeometry(RUG.w - 0.01, RUG.d - 0.01), std(0xffffff, { map: rug, roughness: 1, envMapIntensity: 0.3 }), 0, FLOOR + 0.0135, RUG.z, false).rotation.x = -Math.PI / 2;
    const fringe = new THREE.InstancedMesh(new THREE.BoxGeometry(0.006, 0.004, 0.045), std(0xd8ccb2, { roughness: 1 }), 105), fm = new THREE.Matrix4();
    for (let i = 0; i < 105; i++) fringe.setMatrixAt(i, fm.makeTranslation(-RUG.w / 2 + 0.01 + i * 0.02, FLOOR + 0.004, RUG.z - RUG.d / 2 - 0.02));
    room.add(fringe);
    const under = add(room, new THREE.PlaneGeometry(2.5, 1.7), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, opacity: 0.42, map: radial([[0, 'rgba(18,9,4,.95)'], [0.55, 'rgba(18,9,4,.6)'], [1, 'rgba(18,9,4,0)']]) }), 0, FLOOR + 0.016, 0.45, false);
    under.rotation.x = -Math.PI / 2; under.receiveShadow = false;

    /* twilight outside, sash and mullions */
    const dusk = paint(512, 768, (g, w, h) => {
      const f = g.createLinearGradient(0, 0, 0, h);
      f.addColorStop(0, '#22365c'); f.addColorStop(0.4, '#476591'); f.addColorStop(0.6, '#8599b4'); f.addColorStop(0.7, '#c0aba6'); f.addColorStop(0.76, '#c79e88'); f.addColorStop(1, '#6d6672');
      g.fillStyle = f; g.fillRect(0, 0, w, h);
      const rnd = random(31);
      const trees = (base, size, color) => { g.fillStyle = color; g.fillRect(0, h * base, w, h); for (let x = -10; x < w + 10; x += size * 0.55) { g.beginPath(); g.arc(x, h * base + rnd() * 6, size * (0.45 + rnd() * 0.55), 0, 7); g.fill(); } };
      trees(0.745, 22, '#566480');
      const house = (x, y, ww, c) => { g.fillStyle = c; g.fillRect(x, h * y, ww, h); g.beginPath(); g.moveTo(x - 10, h * y); g.lineTo(x + ww / 2, h * y - ww * 0.36); g.lineTo(x + ww + 10, h * y); g.fill(); g.fillRect(x + ww * 0.68, h * y - ww * 0.36, 12, 40); };
      house(150, 0.735, 120, '#36425c'); house(330, 0.745, 100, '#303b54');
      g.fillStyle = '#ffca80'; for (const [x, y] of [[172, 0.752], [226, 0.752], [352, 0.765], [394, 0.765]]) g.fillRect(x, h * y, 18, 24);
      trees(0.83, 30, '#252f43');
    });
    add(room, new THREE.PlaneGeometry(1.5, 2), new THREE.MeshBasicMaterial({ map: dusk }), win.x, win.y - 0.02, WALL - 0.2, false);
    const sash = std(0xd9cfba, { roughness: 0.5, envMapIntensity: 0.25 });
    for (const sx of [-1, 1]) {
      box(room, sash, 0.012, win.h, 0.12, win.x + sx * win.w / 2, win.y, WALL - 0.055);
      box(room, sash, 0.075, win.h + 0.15, 0.03, win.x + sx * (win.w / 2 + 0.035), win.y, WALL + 0.014);
      box(room, sash, 0.04, win.h, 0.03, win.x + sx * (win.w / 2 - 0.02), win.y, WALL - 0.07);
    }
    box(room, sash, win.w, 0.012, 0.12, win.x, win.y + win.h / 2, WALL - 0.055);
    box(room, sash, win.w + 0.2, 0.09, 0.036, win.x, win.y + win.h / 2 + 0.045, WALL + 0.018);
    box(room, sash, win.w + 0.22, 0.03, 0.16, win.x, win.y - win.h / 2 - 0.01, WALL + 0.02);
    box(room, sash, win.w, 0.045, 0.034, win.x, win.y, WALL - 0.068);
    for (const y of [-1, 1]) box(room, sash, win.w, y > 0 ? 0.04 : 0.05, 0.03, win.x, win.y + y * (win.h / 2 - 0.02), WALL - 0.07);
    for (const x of [-1, 1]) box(room, sash, 0.02, win.h, 0.026, win.x + x * win.w / 6, win.y, WALL - 0.07);

    /* sheer curtains on a brass rod */
    const linen = tile(weave(32, 0.12), 14, 24);
    const sheer = std(0xe6dcc8, { side: THREE.DoubleSide, transparent: true, opacity: 0.78, roughness: 1, bumpMap: linen, bumpScale: 0.5, envMapIntensity: 0.35, emissive: 0x53658c, emissiveIntensity: 0.16 });
    function curtain(x, w, seed) {
      const top = win.y + win.h / 2 + 0.13, h = top - FLOOR - 0.03, g = new THREE.PlaneGeometry(w, h, 90, 24), p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const u = p.getX(i) / w + 0.5, v = 0.5 - p.getY(i) / h;
        p.setZ(i, Math.sin(u * Math.PI * 2 * 4.5 + seed + v * 0.7 + Math.sin(u * 5 + seed) * 0.6) * (0.017 + v * 0.012) + Math.sin(u * 23 + seed * 2) * 0.007);
        p.setX(i, p.getX(i) * (0.9 + v * 0.16) + Math.sin(v * 3 + seed) * 0.008);
      }
      g.computeVertexNormals();
      add(room, g, sheer, x, top - h / 2, WALL + 0.12);
    }
    curtain(win.x + 0.5, 0.27, 1); curtain(win.x - 0.52, 0.36, 4);
    const brass = std(0x9a6f35, { metalness: 0.85, roughness: 0.38, envMapIntensity: 1 });
    add(room, new THREE.CylinderGeometry(0.01, 0.01, 1.62, 12), brass, win.x, win.y + win.h / 2 + 0.14, WALL + 0.12).rotation.z = Math.PI / 2;
    for (const x of [-0.82, 0.82]) add(room, new THREE.SphereGeometry(0.021, 16, 12), brass, win.x + x, win.y + win.h / 2 + 0.14, WALL + 0.12);

    /* shelf with books and a trailing plant */
    const walnut = std(0xffffff, { map: tile(woodTexture(19, ['#7d5030', '#754a2b'], 2), 0.5, 0.3), roughness: 0.6 });
    const iron = std(0x3b2a1e, { roughness: 0.6 });
    const sx = 0.5, sy = 2.0;
    box(room, walnut, 0.6, 0.026, 0.19, sx, sy, WALL + 0.097);
    for (const d of [-0.22, 0.22]) box(room, iron, 0.01, 0.05, 0.008, sx + d, sy - 0.036, WALL + 0.006), box(room, iron, 0.01, 0.007, 0.15, sx + d, sy - 0.0165, WALL + 0.08);
    let bx = sx - 0.24;
    for (const [w, h, c, lean] of [[0.034, 0.205, 0x4b6068, 0], [0.027, 0.185, 0xc7a36a, 0], [0.036, 0.215, 0x7e3f30, -0.1]]) {
      const b = new THREE.Group(); b.position.set(bx + w / 2 + (lean ? 0.012 : 0), sy + 0.013, WALL + 0.1); b.rotation.z = -lean; room.add(b);
      box(b, std(c, { roughness: 0.75 }), w, h, 0.14, 0, h / 2, 0); box(b, std(0xe8dcc4), w * 0.8, h * 0.96, 0.138, 0, h / 2 + 0.001, -0.003);
      box(b, std(0xe0cfa6, { roughness: 0.6 }), w * 1.01, 0.006, 0.1405, 0, h * 0.8, 0, false);
      bx += w + 0.003;
    }
    const px = sx + 0.15, pz = WALL + 0.1, py = sy + 0.013;
    add(room, lathe([[0, 0], [0.045, 0], [0.05, 0.01], [0.062, 0.1], [0.065, 0.105], [0.058, 0.107], [0.054, 0.09], [0, 0.088]], 32), std(0xd8c7ab, { roughness: 0.7 }), px, py, pz);
    const leafShape = new THREE.Shape(); leafShape.moveTo(0, 0); leafShape.bezierCurveTo(0.03, 0.006, 0.026, 0.038, 0, 0.056); leafShape.bezierCurveTo(-0.026, 0.038, -0.03, 0.006, 0, 0);
    const leafGeo = new THREE.ShapeGeometry(leafShape, 6), lp = leafGeo.attributes.position;
    for (let i = 0; i < lp.count; i++) lp.setZ(i, -Math.abs(lp.getX(i)) * 0.35 - lp.getY(i) * lp.getY(i) * 4);
    leafGeo.computeVertexNormals();
    const greens = [0x5b7d48, 0x6f9154, 0x486a3e].map((c) => std(c, { side: THREE.DoubleSide, roughness: 0.6 })), stem = std(0x587043);
    const rnd = random(5), leaf = (p, rx, ry, k) => { const m = add(room, leafGeo, greens[(rnd() * 3) | 0], p.x, p.y, p.z); m.rotation.set(rx, ry, (rnd() - 0.5) * 0.7, 'YXZ'); m.scale.setScalar(k); };
    for (let i = 0; i < 26; i++) { const a = rnd() * 6.28, r = 0.015 + rnd() * 0.05; leaf(V(px + Math.cos(a) * r, py + 0.1 + rnd() * 0.05, pz + Math.sin(a) * r), 0.5 + rnd() * 0.9, Math.PI / 2 - a, 0.8 + rnd() * 0.6); }
    for (const [dx, len, seed] of [[0.07, 0.62, 1], [0.045, 0.42, 2.4], [-0.03, 0.3, 4], [0.1, 0.36, 5.2]]) {
      const pts = [V(px + dx * 0.4, py + 0.1, pz + 0.02), V(px + dx, py + 0.115, pz + 0.06), V(px + dx * 1.3, py + 0.03, pz + 0.1)];
      for (let k = 1; k <= 5; k++) pts.push(V(px + dx * 1.35 + Math.sin(k * 1.3 + seed) * 0.022, py + 0.03 - len * k / 5, pz + 0.1 - 0.05 * k / 5));
      const c = new THREE.CatmullRomCurve3(pts); wire(pts, 0.0022, stem, room, 36);
      const n = Math.round(len * 26);
      for (let k = 3; k <= n; k++) leaf(c.getPointAt(k / n), 2.3 + rnd() * 0.5, (k % 2 ? 1 : -1) * (0.5 + rnd() * 0.6), 0.65 + rnd() * 0.4);
    }

    /* framed abstract print, seen in wide views */
    const art = paint(420, 560, (g, w, h) => {
      g.fillStyle = '#efe6d4'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#c98f5a'; g.beginPath(); g.arc(w * 0.6, h * 0.36, 74, 0, 7); g.fill();
      g.fillStyle = '#5f7672'; g.beginPath(); g.moveTo(60, h * 0.62); g.bezierCurveTo(140, h * 0.46, 230, h * 0.7, 360, h * 0.52); g.lineTo(360, h * 0.76); g.lineTo(60, h * 0.76); g.fill();
      g.fillStyle = '#8c4a35'; g.beginPath(); g.moveTo(60, h * 0.72); g.bezierCurveTo(170, h * 0.62, 250, h * 0.8, 360, h * 0.68); g.lineTo(360, h * 0.86); g.lineTo(60, h * 0.86); g.fill();
    });
    for (const [x, y, w, h] of [[1.42, 2.02, 0.42, 0.56]]) {
      box(room, walnut, w + 0.05, h + 0.05, 0.026, x, y, WALL + 0.014);
      add(room, new THREE.PlaneGeometry(w, h), std(0xffffff, { map: art, roughness: 0.5 }), x, y, WALL + 0.029, false);
    }
    /* low cabinet under the print */
    box(room, walnut, 1.15, 0.03, 0.4, 1.5, FLOOR + 0.72, WALL + 0.23); box(room, walnut, 1.1, 0.56, 0.37, 1.5, FLOOR + 0.425, WALL + 0.215);
    for (const x of [1.0, 2.0]) box(room, walnut, 0.04, 0.15, 0.04, x, FLOOR + 0.075, WALL + 0.36);
    for (const x of [1.225, 1.775]) { box(room, trim, 0.52, 0.5, 0.012, x, FLOOR + 0.425, WALL + 0.405); add(room, new THREE.SphereGeometry(0.013, 14, 10), brass, x + (x < 1.5 ? 0.21 : -0.21), FLOOR + 0.46, WALL + 0.424); }
    add(room, lathe([[0, 0], [0.05, 0], [0.085, 0.07], [0.07, 0.16], [0.03, 0.215], [0.034, 0.24], [0.026, 0.238], [0.02, 0.2]], 36), std(0x6d7f80, { roughness: 0.45, envMapIntensity: 0.7 }), 1.78, FLOOR + 0.735, WALL + 0.22);

    /* room light: lamp spill on the wall, cool window, soft ambient */
    room.add(new THREE.HemisphereLight(0xe9d6bd, 0x4b3322, 0.62));
    const spill = new THREE.SpotLight(0xffc48c, 12, 0, 1.15, 1, 1.7);
    spill.position.set(0.55, 1.72, 0.35); spill.target.position.set(0.45, 1.7, WALL);
    spill.castShadow = true; spill.shadow.mapSize.set(1024, 1024); spill.shadow.camera.near = 0.4; spill.shadow.camera.far = 6;
    spill.shadow.bias = -0.0008; spill.shadow.normalBias = 0.01; spill.shadow.radius = 5;
    spill.shadow.autoUpdate = false; spill.shadow.needsUpdate = true; // nothing in here moves
    const low = new THREE.SpotLight(0xffd3a3, 9, 0, 0.62, 1, 1.6); // soft fill on the floor and the wall under the desk
    low.position.set(0.2, 2.5, 2.4); low.target.position.set(0, FLOOR, -0.6); room.add(low, low.target);
    const cool = new THREE.PointLight(0x7ea2e0, 0.9, 2.6, 2); cool.position.set(win.x, win.y, WALL + 0.35);
    room.add(spill, spill.target, cool);
    room.traverse((o) => { o.matrixAutoUpdate = false; o.updateMatrix(); });
  }

  /* ---------- desk and props ---------- */
  const blobMat = () => new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, map: blobMat.map || (blobMat.map = radial([[0, 'rgba(30,13,4,.85)'], [0.45, 'rgba(30,13,4,.5)'], [0.75, 'rgba(30,13,4,.14)'], [1, 'rgba(30,13,4,0)']])) });
  function ground(x, z, w, d, turn = 0, strength = 0.8, parent = home) {
    const m = add(parent, new THREE.PlaneGeometry(w, d), blobMat(), x, DESK + 0.0005, z, false);
    m.rotation.set(-Math.PI / 2, 0, turn); m.material.opacity = strength; m.receiveShadow = false;
  }
  const PHONE = { x: -0.35, z: 0.49, turn: 0.3 }, BILL = { x: -0.09, z: 0.5, turn: 0.1 };
  function buildDesk() {
    front = new THREE.Scene();
    front.environment = envMap;
    home = new THREE.Group(); papers = new THREE.Group(); home.add(papers); front.add(home);
    const oakMap = tile(woodTexture(11, ['#b9793f', '#b07038', '#c08147', '#b5753c', '#ad6c35'], 5), 1, 1);
    const oakRough = tile(woodTexture(11, [], 5, true), 1, 1);
    const oak = std(0xffffff, { map: oakMap, roughnessMap: oakRough, roughness: 0.82, bumpMap: oakRough, bumpScale: -0.35, envMapIntensity: 0.55 });
    const side = std(0xffffff, { map: tile(oakMap.clone(), 0.9, 0.18), roughness: 0.6, envMapIntensity: 0.4 });
    const w = DESK_HALF * 2, d = DESK_FRONT - DESK_BACK, zc = (DESK_FRONT + DESK_BACK) / 2;
    const top = slab(w, d, 0.034, 0.012, 0.005), p = top.attributes.position, uv = top.attributes.uv, n = top.attributes.normal;
    for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + 0.5, (Math.abs(n.getZ(i)) > 0.7 ? 0.1 + p.getY(i) : p.getZ(i) / d + 0.5));
    add(home, top, oak, 0, DESK - 0.034, zc);
    box(home, side, w - 0.1, 0.1, 0.02, 0, DESK - 0.084, DESK_FRONT - 0.045);
    for (const x of [-1, 1]) {
      box(home, side, 0.02, 0.1, d - 0.12, x * (w / 2 - 0.05), DESK - 0.084, zc);
      for (const z of [DESK_BACK + 0.05, DESK_FRONT - 0.055]) add(home, new THREE.CylinderGeometry(0.027, 0.018, DESK - 0.034 - FLOOR, 20), side, x * (w / 2 - 0.055), (DESK - 0.034 + FLOOR) / 2, z);
      box(home, side, 0.56, 0.072, 0.012, x * 0.33, DESK - 0.084, DESK_FRONT - 0.032);
      add(home, new THREE.SphereGeometry(0.011, 16, 12), std(0xa8793c, { metalness: 0.9, roughness: 0.3, envMapIntensity: 1.2 }), x * 0.33, DESK - 0.084, DESK_FRONT - 0.018);
    }
    /* chair */
    const chair = new THREE.Group(); chair.rotation.y = TURN; home.add(chair);
    const seat = FLOOR + 0.47;
    add(chair, slab(0.44, 0.42, 0.03, 0.05, 0.006), side, 0, seat, 0.03);
    for (const x of [-1, 1]) {
      for (const z of [-0.15, 0.2]) add(chair, new THREE.CylinderGeometry(0.016, 0.012, seat - FLOOR, 14), side, x * 0.18, (seat + FLOOR) / 2, z);
      wire([V(x * 0.19, seat + 0.02, -0.16), V(x * 0.195, seat + 0.25, -0.2), V(x * 0.19, seat + 0.47, -0.25)], 0.013, side, chair, 16);
    }
    wire([V(-0.2, seat + 0.475, -0.25), V(0, seat + 0.485, -0.285), V(0.2, seat + 0.475, -0.25)], 0.018, side, chair, 20).scale.y = 1;

    /* bill and opened envelope */
    const white = std(0xf4efe4, { roughness: 0.92, side: THREE.DoubleSide });
    const set = new THREE.Group(); set.position.set(BILL.x, DESK, BILL.z); set.rotation.y = BILL.turn; papers.add(set);
    const sheetMap = paint(512, 680, (g, W, H) => { // abstract line blocks only
      g.fillStyle = '#f7f2e8'; g.fillRect(0, 0, W, H);
      const bar = (x, y, ww, h, c) => { g.fillStyle = c; g.fillRect(x, y, ww, h); };
      bar(44, 44, 150, 18, '#8f8a83'); bar(44, 74, 96, 9, '#bdb7ad'); bar(350, 44, 118, 9, '#bdb7ad'); bar(350, 62, 80, 9, '#bdb7ad');
      bar(44, 118, 424, 24, '#dcd5c8');
      for (let i = 0; i < 9; i++) { const y = 164 + i * 36; bar(44, y, 34, 9, '#b3ada3'); bar(96, y, 130 + (i * 53) % 90, 9, '#a49e95'); bar(410 + (i * 17) % 20, y, 58 - (i * 17) % 20, 9, '#a49e95'); bar(44, y + 21, 424, 1.5, '#ddd6ca'); }
      bar(290, 506, 178, 34, '#d5cdbf'); bar(304, 518, 60, 10, '#8f8a83'); bar(400, 518, 54, 10, '#77726b');
      for (let i = 0; i < 3; i++) bar(44, 580 + i * 18, 300 - i * 60, 7, '#cbc4b8');
    });
    const sheet = new THREE.PlaneGeometry(0.215, 0.285, 6, 60), sp = sheet.attributes.position;
    const lift = (v) => 0.0038 + 0.0075 * smooth(v, 0.12, 0.33) * (1 - smooth(v, 0.33, 0.6)) + 0.004 * smooth(v, 0.86, 1); // letter folds, still a little open
    for (let i = 0; i < sp.count; i++) sp.setZ(i, lift(0.5 - sp.getY(i) / 0.285));
    sheet.computeVertexNormals();
    const bill = add(set, sheet, std(0xffffff, { map: sheetMap, roughness: 0.9, side: THREE.DoubleSide, envMapIntensity: 0.3 }), 0, 0, 0);
    bill.rotation.set(-Math.PI / 2, 0, Math.PI); // upright for the reader
    const env = new THREE.Group(); env.position.set(0.012, 0, 0.142); env.rotation.y = 0.05; set.add(env);
    const EW = 0.245, ED = 0.135;
    const flat = (points, y, m, cast) => { const s = new THREE.Shape(points.map((q) => new THREE.Vector2(q[0], -q[1]))); const g = new THREE.ExtrudeGeometry(s, { depth: 0.0006, bevelEnabled: false }); g.rotateX(-Math.PI / 2); return add(env, g, m, 0, y, 0, cast); };
    const kraft = std(0xe7dcc6, { roughness: 0.95 }), inner = std(0xb9b7b2, { roughness: 0.95 });
    flat([[-EW / 2, -ED / 2], [EW / 2, -ED / 2], [EW / 2, ED / 2], [-EW / 2, ED / 2]], 0.0012, inner);
    flat([[-EW / 2, -ED / 2], [EW / 2, -ED / 2], [EW / 2 - 0.05, -ED / 2 - 0.058], [-EW / 2 + 0.05, -ED / 2 - 0.058]], 0.0012, inner); // the open flap, under the sheet
    flat([[-EW / 2, -ED / 2 + 0.004], [-0.03, -ED / 2 + 0.018], [0.03, -ED / 2 + 0.018], [EW / 2, -ED / 2 + 0.004], [EW / 2, ED / 2], [-EW / 2, ED / 2]], 0.0072, kraft);
    for (const [x, z, a, b] of [[-EW / 2, 0, 0.0012, ED], [EW / 2, 0, 0.0012, ED], [0, ED / 2, EW, 0.0012]]) box(env, kraft, a, 0.007, b, x, 0.0042, z);
    ground(BILL.x, BILL.z + 0.05, 0.36, 0.5, BILL.turn, 0.38, papers);

    /* notepad */
    const pad = new THREE.Group(); pad.position.set(-0.29, DESK, 0.75); pad.rotation.y = 0.26; papers.add(pad);
    add(pad, slab(0.125, 0.175, 0.004, 0.004, 0.0008), std(0x3d4a4e, { roughness: 0.7 }), 0, 0, 0);
    box(pad, white, 0.12, 0.008, 0.168, 0, 0.008, 0);
    const ruled = paint(256, 360, (g, W, H) => { g.fillStyle = '#f5eedd'; g.fillRect(0, 0, W, H); g.fillStyle = '#c9cfd0'; for (let y = 52; y < H - 14; y += 24) g.fillRect(16, y, W - 32, 2); });
    add(pad, new THREE.PlaneGeometry(0.12, 0.168), std(0xffffff, { map: ruled }), 0, 0.0123, 0, false).rotation.x = -Math.PI / 2;
    const steel = std(0x8c8a86, { metalness: 0.9, roughness: 0.35, envMapIntensity: 1.2 });
    for (let i = 0; i < 13; i++) add(pad, new THREE.TorusGeometry(0.0072, 0.0009, 6, 16), steel, -0.051 + i * 0.0085, 0.0075, -0.083).rotation.y = Math.PI / 2;
    ground(-0.29, 0.75, 0.21, 0.27, 0.26, 0.7, papers);

    /* coaster and mug */
    const mx = 0.3, mz = 0.64;
    add(home, lathe([[0, 0], [0.05, 0], [0.0525, 0.002], [0.0525, 0.007], [0.05, 0.009], [0, 0.009]], 48), std(0x7a4a28, { map: oakMap, roughness: 0.6 }), mx, DESK, mz);
    const cream = std(0xefe4cf, { roughness: 0.36, envMapIntensity: 0.6, side: THREE.DoubleSide }), my = DESK + 0.009;
    add(home, lathe([[0, 0.002], [0.026, 0], [0.032, 0.002], [0.039, 0.012], [0.0415, 0.03], [0.0415, 0.088], [0.0405, 0.0915], [0.0385, 0.0905], [0.038, 0.084], [0.037, 0.016], [0, 0.012]], 56), cream, mx, my, mz);
    const handle = wire([V(0.039, 0.074, 0), V(0.056, 0.075, 0), V(0.068, 0.058, 0), V(0.063, 0.034, 0), V(0.04, 0.022, 0)], 0.0056, cream, home, 30);
    handle.position.set(mx, my, mz); handle.rotation.y = -0.55;
    add(home, new THREE.CircleGeometry(0.038, 40), std(0x2c160b, { roughness: 0.12, envMapIntensity: 1 }), mx, my + 0.076, mz, false).rotation.x = -Math.PI / 2;
    ground(mx, mz, 0.19, 0.19, 0, 0.9);

    /* folded reading glasses */
    const gl = new THREE.Group(); gl.position.set(0.15, DESK + 0.003, 0.845); gl.rotation.y = -0.3; home.add(gl);
    const frame = std(0x4a2f1f, { roughness: 0.3, envMapIntensity: 0.9 }), lens = std(0xdfe8ec, { roughness: 0.05, transparent: true, opacity: 0.16, envMapIntensity: 1.6, side: THREE.DoubleSide });
    for (const x of [-1, 1]) {
      const pts = []; for (let i = 0; i < 20; i++) { const a = i / 20 * Math.PI * 2; pts.push(V(x * 0.033 + Math.cos(a) * 0.0245, 0.0205 + Math.sin(a) * 0.019, 0)); }
      wire(pts, 0.0017, frame, gl, 60, true);
      const L = add(gl, new THREE.CircleGeometry(1, 32), lens, x * 0.033, 0.0205, 0, false); L.scale.set(0.024, 0.0185, 1);
      const z = x > 0 ? -0.006 : -0.011;
      wire([V(x * 0.0575, 0.026, 0), V(x * 0.0615, 0.0255, -0.003), V(x * 0.056, 0.0245, z), V(-x * 0.03, 0.021, z - 0.002), V(-x * 0.055, 0.008, z - 0.003)], 0.0016, frame, gl, 40);
    }
    wire([V(-0.009, 0.023, 0), V(0, 0.028, 0.001), V(0.009, 0.023, 0)], 0.0016, frame, gl, 12);
    gl.rotation.order = 'YXZ'; gl.rotation.x = -0.28;
    ground(0.15, 0.835, 0.17, 0.07, -0.3, 0.6);

    /* phone */
    const phone = new THREE.Group(); phone.position.set(PHONE.x, DESK, PHONE.z); phone.rotation.y = PHONE.turn; home.add(phone);
    add(phone, slab(0.074, 0.152, 0.0085, 0.012, 0.0018), std(0x33363a, { metalness: 0.7, roughness: 0.35, envMapIntensity: 1 }), 0, 0, 0);
    const screen = paint(256, 540, (g, W, H) => { const f = g.createLinearGradient(0, 0, W, H); f.addColorStop(0, '#0d1420'); f.addColorStop(0.44, '#16243a'); f.addColorStop(0.46, '#26384f'); f.addColorStop(0.6, '#1a2940'); f.addColorStop(0.62, '#0c121c'); f.addColorStop(1, '#07090d'); g.fillStyle = f; g.fillRect(0, 0, W, H); });
    const glass = slab(0.069, 0.147, 0.0007, 0.01, 0.0002), gp = glass.attributes.position, gu = glass.attributes.uv;
    for (let i = 0; i < gp.count; i++) gu.setXY(i, gp.getX(i) / 0.069 + 0.5, 0.5 - gp.getZ(i) / 0.147);
    api._screen = std(0xffffff, { map: screen, roughness: 0.07, metalness: 0.1, envMapIntensity: 1.1, emissive: 0x9fc0ea, emissiveMap: screen, emissiveIntensity: 0.4 });
    add(phone, glass, api._screen, 0, 0.0085, 0, false);
    ground(PHONE.x, PHONE.z, 0.13, 0.21, PHONE.turn, 0.85);

    /* lamp: turned brass and a linen drum shade */
    const L = new THREE.Group(); L.position.set(LAMP.x, DESK, LAMP.z); home.add(L);
    const brass = std(0xb98a44, { metalness: 0.92, roughness: 0.3, envMapIntensity: 1.5 });
    add(L, lathe([[0, 0], [0.074, 0], [0.076, 0.004], [0.074, 0.01], [0.066, 0.014], [0.06, 0.015], [0.052, 0.022], [0.026, 0.03], [0.015, 0.04], [0.0115, 0.052], [0.016, 0.06], [0.0175, 0.066], [0.012, 0.074], [0.0082, 0.085], [0.0078, 0.17], [0.013, 0.178], [0.014, 0.184], [0.009, 0.192], [0.0075, 0.2], [0.0072, 0.3], [0.0135, 0.302], [0.0135, 0.335], [0, 0.336]], 56), brass);
    for (let i = 0; i < 3; i++) { const a = i * 2.094 + 0.4; wire([V(0, 0.44, 0), V(Math.cos(a) * 0.07, 0.442, Math.sin(a) * 0.07), V(Math.cos(a) * 0.118, 0.452, Math.sin(a) * 0.118)], 0.0018, brass, L, 10).castShadow = false; }
    add(L, new THREE.SphereGeometry(0.009, 16, 12), brass, 0, 0.455, 0, false);
    const linen = paint(1024, 256, (g, W, H) => {
      const f = g.createLinearGradient(0, 0, 0, H); f.addColorStop(0, '#e2a35c'); f.addColorStop(0.3, '#f8cd8c'); f.addColorStop(0.62, '#ffe2ab'); f.addColorStop(1, '#eeb068');
      g.fillStyle = f; g.fillRect(0, 0, W, H);
      const r = random(3);
      for (let i = 0; i < 1500; i++) { const l = r() > 0.5; g.fillStyle = l ? `rgba(255,240,205,${r() * 0.13})` : `rgba(140,80,30,${r() * 0.13})`; r() > 0.5 ? g.fillRect(r() * W, r() * H, 1.2, 20 + r() * 90) : g.fillRect(r() * W, r() * H, 30 + r() * 120, 1.2); }
    });
    const shade = std(0xd9b98c, { map: linen, emissive: 0xffffff, emissiveMap: linen, emissiveIntensity: 0.8, side: THREE.DoubleSide, roughness: 1 });
    add(L, new THREE.CylinderGeometry(0.122, 0.146, 0.185, 64, 1, true), shade, 0, 0.365, 0, false);
    const tape = std(0xd9a866, { emissive: 0xc27a35, emissiveIntensity: 0.35, roughness: 1 });
    add(L, new THREE.TorusGeometry(0.146, 0.0028, 8, 64), tape, 0, 0.2735, 0, false).rotation.x = Math.PI / 2;
    add(L, new THREE.TorusGeometry(0.122, 0.0028, 8, 64), tape, 0, 0.4565, 0, false).rotation.x = Math.PI / 2;
    add(L, new THREE.SphereGeometry(0.027, 20, 16), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xffd9a0).multiplyScalar(2.2) }), 0, 0.365, 0, false);
    ground(LAMP.x, LAMP.z, 0.26, 0.26, 0, 0.9);
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ depthWrite: false, transparent: true, blending: THREE.AdditiveBlending, opacity: 0.44, map: radial([[0, 'rgba(255,176,92,.75)'], [0.25, 'rgba(240,146,66,.34)'], [0.6, 'rgba(200,104,40,.09)'], [1, 'rgba(160,80,30,0)']]) }));
    halo.position.set(LAMP.x, DESK + 0.32, LAMP.z - 0.85); halo.scale.set(1.9, 1.9, 1); // behind the sitter, so it never cuts through the body front.add(halo);

    /* light on the foreground */
    const hemi = new THREE.HemisphereLight(0xf6e0c6, 0x6e4a32, 0.8); front.add(hemi);
    const bulb = new THREE.SpotLight(0xffc78e, 3.6, 0, 1.08, 0.7, 1.6); // shines out of the shade, towards the sitter and the desk
    bulb.position.set(LAMP.x - 0.03, DESK + 0.4, LAMP.z + 0.05); bulb.target.position.set(-0.12, DESK + 0.05, 0.28);
    const key = new THREE.SpotLight(0xffe6cc, 14, 0, 0.42, 0.9, 2); // warm ceiling light from the front
    key.position.set(1.05, 3.0, 2.3); key.target.position.set(0, 1.25, 0.25);
    for (const l of [bulb, key]) {
      l.castShadow = true; l.shadow.mapSize.set(1024, 1024); l.shadow.bias = -0.0007; l.shadow.normalBias = 0.008; l.shadow.radius = 5;
      front.add(l, l.target);
    }
    bulb.shadow.mapSize.set(2048, 2048); bulb.shadow.camera.near = 0.06; bulb.shadow.camera.far = 2.5; key.shadow.camera.near = 1; key.shadow.camera.far = 5;
    const dusk = new THREE.DirectionalLight(0x9db6e0, 0.7); dusk.position.set(-2.2, 2.3, -1.6);
    const bounce = new THREE.PointLight(0xffb066, 0.35, 1.6, 2); bounce.position.set(LAMP.x, DESK + 0.12, LAMP.z + 0.1);
    const knee = new THREE.PointLight(0xffcf9e, 0.5, 1.5, 1.6); knee.position.set(0.05, FLOOR + 0.35, 1.25);
    front.add(dusk, bounce, knee);
    /* the hospital uses the same lamps with other colours, strengths and places. The number of lights never
       changes, because that would make the browser compile every material again in the middle of a scroll. */
    const cool = [[hemi, 0xe6f0f4, 0.95], [bulb, 0xd3e8ff, 1.5, [-0.75, 1.75, 1.15], [0, 1.3, 0.1]], [key, 0xf1f7ff, 13, [0.75, 3.1, 2.4], [0, 1.2, 0.15]],
      [dusk, 0xc4e2f2, 0.8, [-2.0, 2.6, -1.4]], [bounce, 0xbfe2ff, 0.4, [-0.42, 1.5, 0.45]], [knee, 0xcddbe2, 0.55, [0.05, FLOOR + 0.5, 1.25]]];
    /* outdoors the ceiling light becomes the low sun and the others stand in for the sky and the light off the path */
    const sunny = [[hemi, 0xe3edf6, 1.35], [bulb, 0xcfe0f2, 2.2, [-1.5, 2.1, 1.7], [0, 0.8, 0.4]], [key, 0xffdfb0, 62, [2.3, 3.3, 3.0], [-0.1, 0.8, 0.3]],
      [dusk, 0xc9dcf0, 0.7, [-2.2, 2.3, -1.6]], [bounce, 0xffe6c4, 0.3, [0.6, 0.5, 1.5]], [knee, 0xffe6c4, 0.4, [0.9, 0.7, 0.9]]];
    const keep = [hemi, bulb, key, dusk, bounce, knee].map((l) => [l, l.color.getHex(), l.intensity, l.position.toArray(), l.target && l.target.position.toArray()]);
    const moods = [keep, cool, sunny], hemiGround = [hemi.groundColor.getHex(), 0x71808a, 0xa89a7e], sunCone = [[0.42, 5], [0.42, 5], [0.6, 8]];
    setMood = (k) => { // 0 home, 1 hospital, 2 porch
      for (const [l, color, power, at, to] of moods[k]) { l.color.set(color); l.intensity = power; if (at) l.position.set(...at); if (to) l.target.position.set(...to); }
      hemi.groundColor.set(hemiGround[k]);
      [key.angle, key.shadow.camera.far] = sunCone[k]; key.shadow.camera.updateProjectionMatrix();
    };
  }

  /* ---------- the hospital: an exam bed, a lit X-ray and an IV stand in front, its own room behind ---------- */
  let setMood = () => {};
  const SEAT = FLOOR + 0.5; // same height as the chair at home, so the legs keep their pose
  function xrayTexture() { // a left wrist, seen from the back of the hand
    return paint(640, 800, (g, W, H) => {
      const bg = g.createRadialGradient(W / 2, H * 0.52, 60, W / 2, H / 2, H * 0.62);
      bg.addColorStop(0, '#1d4460'); bg.addColorStop(0.6, '#0f2a40'); bg.addColorStop(1, '#081826');
      g.fillStyle = bg; g.fillRect(0, 0, W, H);
      g.lineCap = g.lineJoin = 'round';
      const limb = (w, c, pts) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
      const fingers = [ // knuckle, then the three finger joints
        [[268, 392], [236, 262], [216, 164], [206, 106], [202, 66]], [[312, 384], [306, 240], [302, 128], [300, 64], [299, 24]],
        [[352, 390], [372, 256], [386, 152], [394, 92], [398, 52]], [[386, 408], [430, 292], [462, 208], [480, 160], [490, 128]]];
      const thumb = [[238, 446], [158, 366], [108, 288], [80, 230]];
      /* soft tissue */
      g.globalAlpha = 0.2;
      for (const f of fingers) limb(62, '#9fd0ea', f);
      limb(66, '#9fd0ea', thumb); limb(190, '#9fd0ea', [[318, 400], [318, 470]]); limb(176, '#9fd0ea', [[318, 500], [322, 830]]);
      g.globalAlpha = 1;
      /* bones: a bright rim around a softer core, thicker at both ends */
      const bone = (a, b, w) => {
        const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L, p = (t, o) => [a[0] + ux * L * t - uy * o, a[1] + uy * L * t + ux * o];
        g.beginPath(); g.moveTo(...p(0.03, w * 0.62));
        g.quadraticCurveTo(...p(0.2, w * 0.62), ...p(0.36, w * 0.36)); g.lineTo(...p(0.66, w * 0.34)); g.quadraticCurveTo(...p(0.84, w * 0.56), ...p(0.95, w * 0.52));
        g.quadraticCurveTo(...p(1.03, 0), ...p(0.95, -w * 0.52)); g.quadraticCurveTo(...p(0.84, -w * 0.56), ...p(0.66, -w * 0.34)); g.lineTo(...p(0.36, -w * 0.36));
        g.quadraticCurveTo(...p(0.2, -w * 0.62), ...p(0.03, -w * 0.62)); g.quadraticCurveTo(...p(-0.04, 0), ...p(0.03, w * 0.62)); g.closePath();
        g.fillStyle = 'rgba(206,234,248,.72)'; g.fill(); g.strokeStyle = 'rgba(246,253,255,.95)'; g.lineWidth = 5; g.stroke();
      };
      g.shadowColor = 'rgba(190,232,255,.55)'; g.shadowBlur = 14;
      for (const f of fingers) for (let i = 0; i < 4; i++) { const [a, b] = [f[i], f[i + 1]]; bone([mix(a[0], b[0], 0.05), mix(a[1], b[1], 0.05)], [mix(a[0], b[0], 0.94), mix(a[1], b[1], 0.94)], [40, 32, 27, 23][i]); }
      for (let i = 0; i < 3; i++) bone(thumb[i], [mix(thumb[i][0], thumb[i + 1][0], 0.93), mix(thumb[i][1], thumb[i + 1][1], 0.93)], [42, 36, 30][i]);
      const blob = (x, y, rx, ry, a) => { g.beginPath(); g.ellipse(x, y, rx, ry, a, 0, 7); g.fillStyle = 'rgba(214,238,250,.72)'; g.fill(); g.strokeStyle = 'rgba(246,253,255,.95)'; g.lineWidth = 5; g.stroke(); };
      for (const q of [[252, 462, 24, 20, 0.4], [288, 426, 20, 19, 0], [328, 430, 23, 30, 0.1], [374, 440, 24, 24, 0.3], [270, 506, 26, 32, 0.5], [322, 500, 27, 24, 0], [368, 490, 21, 25, -0.2]]) blob(...q);
      bone([292, 548], [276, 850], 84); bone([376, 540], [388, 850], 50);
      g.shadowBlur = 0;
      g.fillStyle = 'rgba(240,250,255,.95)'; g.font = '700 64px sans-serif'; g.fillText('L', 566, 92); // side marker
    });
  }
  function buildClinic() {
    er = new THREE.Group(); er.visible = false; front.add(er);
    const metal = std(0xb9c4ca, { metalness: 0.75, roughness: 0.35, envMapIntensity: 1 }), vinyl = std(0x4e7f8c, { roughness: 0.55, envMapIntensity: 0.5 }), paperMat = std(0xeef3f4, { roughness: 0.95 }), plastic = std(0xe3e9ea, { roughness: 0.5, envMapIntensity: 0.6 });
    /* exam bed, seen from its long side */
    const W = 1.9, D = 0.68, bz = -0.13;
    add(er, slab(W, D, 0.1, 0.05, 0.018), vinyl, 0, SEAT - 0.102, bz);
    add(er, slab(1.5, D + 0.006, 0.004, 0.002, 0.0008), paperMat, -0.12, SEAT - 0.003, bz);
    const drop = add(er, new THREE.PlaneGeometry(1.5, 0.13), paperMat, -0.12, SEAT - 0.066, bz + D / 2 + 0.006, false); drop.material.side = THREE.DoubleSide;
    box(er, plastic, W - 0.12, 0.05, D - 0.08, 0, SEAT - 0.13, bz);
    for (const x of [-0.72, 0.72]) for (const z of [-0.22, 0.22]) { add(er, new THREE.CylinderGeometry(0.018, 0.018, 0.3, 16), metal, x, FLOOR + 0.2, bz + z); add(er, new THREE.SphereGeometry(0.036, 18, 14), std(0x3a464c, { roughness: 0.6 }), x, FLOOR + 0.036, bz + z); }
    box(er, metal, W - 0.36, 0.03, 0.03, 0, FLOOR + 0.24, bz + 0.22);
    /* a cushion under the forearm */
    const pillow = new THREE.SphereGeometry(1, 48, 32), pp = pillow.attributes.position, sq = (v, e) => Math.sign(v) * Math.abs(v) ** e;
    for (let i = 0; i < pp.count; i++) pp.setXYZ(i, sq(pp.getX(i), 0.45) * 0.175, pp.getY(i) * 0.09 * (1 - 0.25 * Math.abs(pp.getX(i)) ** 3), sq(pp.getZ(i), 0.5) * 0.12);
    pillow.computeVertexNormals();
    add(er, pillow, std(0xcfe0e6, { roughness: 1 }), 0.06, 1.09, 0.29).rotation.z = -0.12;
    /* X-ray viewer on a stand */
    const view = new THREE.Group(); view.position.set(-0.52, 0, 0.12); view.rotation.y = 0.2; er.add(view);
    const bw = 0.37, bh = 0.46, cy = 1.52;
    add(view, slab(bw, bh, 0.045, 0.018, 0.005), std(0xd7dfe2, { roughness: 0.5, envMapIntensity: 0.6 }), 0, cy, -0.045).rotation.x = Math.PI / 2;
    add(view, new THREE.PlaneGeometry(bw - 0.024, bh - 0.024), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xe6f5ff).multiplyScalar(1.25) }), 0, cy, 0.0015, false);
    add(view, new THREE.PlaneGeometry(bw - 0.052, bh - 0.052), new THREE.MeshBasicMaterial({ map: xrayTexture(), color: new THREE.Color(1.25, 1.25, 1.25) }), 0, cy, 0.0035, false);
    for (const x of [-0.09, 0.09]) box(view, metal, 0.035, 0.016, 0.012, x, cy + bh / 2 - 0.016, 0.008);
    add(view, new THREE.CylinderGeometry(0.012, 0.012, cy - FLOOR - 0.05, 16), metal, 0, (cy + FLOOR) / 2, -0.06);
    for (let i = 0; i < 5; i++) { const a = i / 5 * Math.PI * 2, m = box(view, metal, 0.24, 0.02, 0.026, Math.cos(a) * 0.12, FLOOR + 0.05, -0.06 - Math.sin(a) * 0.12); m.rotation.y = a; }
    const glow = add(er, new THREE.PlaneGeometry(1.15, 1.25), new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.4, map: radial([[0, 'rgba(150,205,240,.7)'], [0.4, 'rgba(120,185,225,.28)'], [1, 'rgba(90,150,200,0)']]) }), -0.53, cy, 0.02, false); glow.receiveShadow = false;
    /* IV stand */
    const iv = new THREE.Group(); iv.position.set(0.5, 0, -0.2); er.add(iv);
    add(iv, new THREE.CylinderGeometry(0.009, 0.009, 1.62, 14), metal, 0, FLOOR + 0.81, 0);
    wire([V(-0.09, FLOOR + 1.58, 0), V(-0.075, FLOOR + 1.56, 0), V(0, FLOOR + 1.62, 0), V(0.075, FLOOR + 1.56, 0), V(0.09, FLOOR + 1.58, 0)], 0.005, metal, iv, 30);
    const bag = add(iv, slab(0.105, 0.17, 0.028, 0.02, 0.009), std(0xe8f4f8, { roughness: 0.2, transparent: true, opacity: 0.72, envMapIntensity: 1.2 }), -0.075, FLOOR + 1.45, -0.014, false); bag.rotation.x = Math.PI / 2;
    box(iv, std(0x5b93ad, { roughness: 0.8 }), 0.07, 0.05, 0.001, -0.075, FLOOR + 1.45, 0.016, false);
    add(iv, new THREE.CylinderGeometry(0.011, 0.009, 0.05, 14), std(0xe8f4f8, { roughness: 0.2, transparent: true, opacity: 0.7 }), -0.075, FLOOR + 1.32, 0, false);
    wire([V(-0.075, FLOOR + 1.3, 0), V(-0.07, FLOOR + 0.95, 0.02), V(-0.02, FLOOR + 0.72, 0.03), V(-0.01, FLOOR + 1.0, 0.01)], 0.0022, plastic, iv, 40);
  }
  function buildClinicRoom() {
    erRoom = new THREE.Scene(); erRoom.environment = coolMap; erRoom.background = new THREE.Color(0x35464e);
    const wall = std(0x9db7bd, { roughness: 0.95, envMapIntensity: 0.3 }), low = std(0x7ea0a8, { roughness: 0.8, envMapIntensity: 0.3 }), white = std(0xd6dfe1, { roughness: 0.6, envMapIntensity: 0.4 }), metal = std(0xaab8be, { metalness: 0.7, roughness: 0.35, envMapIntensity: 1 });
    add(erRoom, new THREE.PlaneGeometry(9, 3.4), wall, 0, FLOOR + 1.7, WALL, false);
    box(erRoom, low, 9, 0.95, 0.012, 0, FLOOR + 0.475, WALL + 0.004, false); box(erRoom, white, 9, 0.07, 0.04, 0, FLOOR + 0.98, WALL + 0.02);
    const tiles = paint(512, 512, (g) => { g.fillStyle = '#8fa2a7'; g.fillRect(0, 0, 512, 512); const r = random(9); for (let i = 0; i < 2600; i++) { g.fillStyle = r() > 0.5 ? 'rgba(255,255,255,.1)' : 'rgba(40,60,70,.1)'; g.fillRect(r() * 512, r() * 512, 3, 3); } g.strokeStyle = 'rgba(50,70,78,.35)'; g.lineWidth = 3; g.strokeRect(0, 0, 512, 512); });
    add(erRoom, new THREE.PlaneGeometry(8, 8), std(0xffffff, { map: tile(tiles, 12, 12), roughness: 0.35, envMapIntensity: 0.6 }), 0, FLOOR, 1.8, false).rotation.x = -Math.PI / 2;
    /* privacy curtain on a ceiling track */
    const cg = new THREE.PlaneGeometry(1.5, 2.15, 150, 6), cp = cg.attributes.position;
    for (let i = 0; i < cp.count; i++) { const u = cp.getX(i) / 1.5; cp.setZ(i, Math.sin(u * Math.PI * 2 * 11) * 0.035 + Math.sin(u * 23) * 0.012); }
    cg.computeVertexNormals(); add(erRoom, cg, std(0x4f8c94, { roughness: 1, side: THREE.DoubleSide }), -1.35, FLOOR + 1.38, WALL + 0.35);
    box(erRoom, metal, 2.6, 0.03, 0.03, -1.0, FLOOR + 2.48, WALL + 0.35);
    /* vital signs monitor */
    const trace = paint(512, 360, (g, W, H) => {
      g.fillStyle = '#07161d'; g.fillRect(0, 0, W, H); g.lineWidth = 6; g.lineJoin = 'round';
      const wave = (y, c, f) => { g.strokeStyle = c; g.beginPath(); for (let x = 16; x < 350; x += 3) { const v = y - f((x % 84) / 84); x < 17 ? g.moveTo(x, v) : g.lineTo(x, v); } g.stroke(); };
      wave(92, '#58e08c', (p) => (p > 0.4 && p < 0.46 ? -14 : p >= 0.46 && p < 0.54 ? 56 : p >= 0.54 && p < 0.6 ? -20 : 0)); wave(200, '#5cc8f0', (p) => 40 * Math.exp(-((p - 0.35) ** 2) * 40) + 14 * Math.exp(-((p - 0.62) ** 2) * 60)); wave(300, '#f0cf5c', (p) => 16 * Math.sin(p * 6.28));
      g.font = '700 74px sans-serif'; g.fillStyle = '#58e08c'; g.fillText('76', 380, 106); g.fillStyle = '#5cc8f0'; g.fillText('98', 380, 216); g.fillStyle = '#f0cf5c'; g.fillText('16', 380, 318);
    });
    box(erRoom, std(0x2c383e, { roughness: 0.5 }), 0.54, 0.4, 0.07, 0.72, 2.02, WALL + 0.09); box(erRoom, metal, 0.05, 0.5, 0.05, 0.72, 1.85, WALL + 0.03);
    add(erRoom, new THREE.PlaneGeometry(0.49, 0.345), new THREE.MeshBasicMaterial({ map: trace }), 0.72, 2.02, WALL + 0.127, false);
    /* outlet rail, wall cabinet and counter */
    box(erRoom, white, 1.0, 0.1, 0.05, 0.3, FLOOR + 1.2, WALL + 0.03); for (const [x, c] of [[0.0, 0x4fa36c], [0.16, 0xd8c04a], [0.32, 0x5c86c4]]) add(erRoom, new THREE.CylinderGeometry(0.022, 0.022, 0.05, 18), std(c), x, FLOOR + 1.2, WALL + 0.07).rotation.x = Math.PI / 2;
    box(erRoom, white, 1.1, 0.62, 0.3, 1.75, 2.12, WALL + 0.16); box(erRoom, metal, 1.3, 0.04, 0.5, 1.75, FLOOR + 0.92, WALL + 0.26); box(erRoom, white, 1.26, 0.86, 0.46, 1.75, FLOOR + 0.46, WALL + 0.24);
    for (const x of [1.72, 1.78]) box(erRoom, metal, 0.012, 0.16, 0.02, x, 1.95, WALL + 0.32);
    /* ceiling panel light and the lamps of the room */
    add(erRoom, new THREE.PlaneGeometry(1.4, 0.6), new THREE.MeshBasicMaterial({ color: new THREE.Color(0xf2fbff).multiplyScalar(1.8) }), 0.1, FLOOR + 2.72, -0.6, false).rotation.x = Math.PI / 2;
    erRoom.add(new THREE.HemisphereLight(0xe2eff4, 0x5b6d74, 0.85));
    const top = new THREE.SpotLight(0xeaf6ff, 11, 0, 1.15, 1, 1.7); top.position.set(0.3, 2.9, 0.7); top.target.position.set(0.1, 1.5, WALL);
    top.castShadow = true; top.shadow.mapSize.set(1024, 1024); top.shadow.camera.near = 0.4; top.shadow.camera.far = 6; top.shadow.bias = -0.0008; top.shadow.normalBias = 0.01; top.shadow.radius = 5; top.shadow.autoUpdate = false; top.shadow.needsUpdate = true;
    const fill = new THREE.SpotLight(0xdcecf6, 6, 0, 0.62, 1, 1.6); fill.position.set(0.2, 2.5, 2.4); fill.target.position.set(0, FLOOR, -0.6);
    const tint = new THREE.PointLight(0x9fd6e6, 0.6, 2.6, 2); tint.position.set(-1.0, 2.0, WALL + 0.7);
    erRoom.add(top, top.target, fill, fill.target, tint);
    erRoom.traverse((o) => { o.matrixAutoUpdate = false; o.updateMatrix(); });
  }

  /* ---------- the porch: his sister's front steps, seen from the side in low afternoon sun ----------
     Measured from the ground (y = 0) and the edge of the deck (z = 0). The steps go down along z, the way he faces. */
  const STEP = { rise: 0.17, run: 0.32, count: 3 }, DECK = STEP.rise * (STEP.count + 1);
  function buildPorch() {
    porch = new THREE.Group(); porch.rotation.y = TURN; porch.visible = false; front.add(porch);
    const wood = [0xa88b6b, 0x9f8263, 0xb09373].map((c) => std(c, { roughness: 0.8 })), white = std(0xddd8cc, { roughness: 0.7 }), shade = std(0x5f5548, { roughness: 1 });
    const X0 = -2.6, X1 = 0.95, HALF = 0.66, RAIL_X = -0.72, HIGH = 0.86;
    /* deck boards with thin gaps over a dark underside, and a white face board */
    box(porch, shade, X1 - X0 - 0.04, 0.05, 1.46, (X0 + X1) / 2, DECK - 0.06, -0.77, false);
    for (let i = 0; i < 12; i++) box(porch, wood[i % 3], X1 - X0, 0.03, 0.12, (X0 + X1) / 2, DECK - 0.015, 0.02 - 0.06 - i * 0.125);
    box(porch, white, X1 - X0 - 0.02, 0.16, 0.024, (X0 + X1) / 2, DECK - 0.11, -0.014);
    box(porch, shade, X1 - X0 - 0.1, DECK - 0.18, 0.02, (X0 + X1) / 2, (DECK - 0.18) / 2, -0.06, false);
    for (const x of [X0 + 0.06, -0.74, X1 - 0.06]) box(porch, white, 0.1, DECK - 0.03, 0.1, x, (DECK - 0.03) / 2, -0.03);
    /* steps: two boards for each tread, a white riser, and closed sides */
    for (let i = 1; i <= STEP.count; i++) {
      const top = DECK - i * STEP.rise, z = (i - 1) * STEP.run;
      for (const k of [0, 1]) box(porch, wood[(i + k) % 3], HALF * 2, 0.03, STEP.run / 2 - 0.004, 0, top - 0.015, z + STEP.run * (0.25 + k * 0.5) + 0.012);
      box(porch, white, HALF * 2 - 0.04, STEP.rise - 0.03, 0.04, 0, top + (STEP.rise - 0.03) / 2, z);
      for (const x of [-1, 1]) box(porch, white, 0.03, top - 0.03, STEP.run, x * (HALF - 0.035), (top - 0.03) / 2, z + STEP.run / 2);
    }
    box(porch, white, HALF * 2 - 0.04, STEP.rise - 0.03, 0.02, 0, (STEP.rise - 0.03) / 2, STEP.count * STEP.run - 0.004);
    /* handrail on the far side, so it never hides him, and the porch rail beyond it */
    const post = (x, y, z, h) => { box(porch, white, 0.085, h, 0.085, x, y + h / 2, z); box(porch, white, 0.11, 0.025, 0.11, x, y + h + 0.012, z); };
    const endZ = STEP.count * STEP.run - 0.05, drop = STEP.rise / STEP.run;
    post(RAIL_X, DECK, -0.05, HIGH + 0.06); post(RAIL_X, 0, endZ, HIGH + STEP.rise + 0.02);
    const slope = (y, w, h) => { const len = Math.hypot(endZ + 0.05, (endZ + 0.05) * drop), m = box(porch, white, w, h, len, RAIL_X, y - (endZ + 0.05) * drop / 2, (endZ - 0.05) / 2); m.rotation.x = Math.atan(drop); };
    slope(DECK + HIGH - 0.02, 0.07, 0.04); slope(DECK + 0.13, 0.04, 0.035);
    for (let z = 0.08; z < endZ - 0.06; z += 0.125) { const y = DECK - (z + 0.05) * drop; box(porch, white, 0.026, HIGH - 0.17, 0.026, RAIL_X, y + 0.13 + (HIGH - 0.17) / 2, z); }
    box(porch, white, RAIL_X - X0, 0.04, 0.07, (RAIL_X + X0) / 2, DECK + HIGH - 0.02, -0.05); box(porch, white, RAIL_X - X0, 0.035, 0.04, (RAIL_X + X0) / 2, DECK + 0.1, -0.05);
    for (let x = RAIL_X - 0.13; x > X0 + 0.08; x -= 0.13) box(porch, white, 0.026, HIGH - 0.13, 0.026, x, DECK + 0.1 + (HIGH - 0.13) / 2, -0.05);
    post(X0 + 0.05, DECK, -0.05, 2.4);
    /* the front path */
    const stone = std(0xb7b0a2, { roughness: 0.95 });
    for (let i = 0; i < 4; i++) box(porch, stone, 1.5, 0.03, 0.78, 0, -0.012, 1.2 + i * 0.8, false);
    box(porch, stone, 1.5, 0.03, 0.9, 0, -0.012, 0.35, false);
    porch.traverse((o) => { o.matrixAutoUpdate = false; o.updateMatrix(); });
  }
  function buildYard() { // drawn first and blurred, like the other rooms. The same kinds of lights as there, so the shaders are shared
    yard = new THREE.Scene(); yard.environment = coolMap; yard.background = new THREE.Color(0xd8dcda);
    const house = new THREE.Group(); house.rotation.y = TURN; yard.add(house);
    const siding = std(0xa9b7b4, { roughness: 0.9, envMapIntensity: 0.3 }), trim = std(0xe2ddd1, { roughness: 0.7, envMapIntensity: 0.3 }), door = std(0x3e5560, { roughness: 0.55 }), glass = std(0x2c3a42, { roughness: 0.25, envMapIntensity: 0.9 });
    const Z = -1.5, X0 = -2.75, X1 = 3.4, lap = 0.15;
    for (let i = 0; i < 24; i++) box(house, siding, X1 - X0, lap + 0.01, 0.02, (X0 + X1) / 2, lap * (i + 0.5), Z - 0.02).rotation.x = -0.09; // lap siding
    box(house, trim, 0.13, 3.6, 0.06, X0, 1.8, Z); box(house, siding, 0.02, 3.6, 4, X0 - 0.02, 1.8, Z - 2, false);
    /* front door with a glass pane, and a window beside it */
    const dx = -1.5, dy = DECK;
    box(house, door, 0.86, 2.0, 0.05, dx, dy + 1.0, Z + 0.01); box(house, glass, 0.5, 0.72, 0.02, dx, dy + 1.45, Z + 0.035); box(house, trim, 0.02, 0.72, 0.024, dx, dy + 1.45, Z + 0.036);
    for (const y of [0.35, 0.75]) box(house, siding, 0.56, 0.025, 0.02, dx, dy + y, Z + 0.035);
    for (const x of [-0.49, 0.49]) box(house, trim, 0.12, 2.12, 0.07, dx + x, dy + 1.06, Z + 0.01);
    box(house, trim, 1.16, 0.14, 0.08, dx, dy + 2.12, Z + 0.01);
    add(house, new THREE.SphereGeometry(0.035, 16, 12), std(0xb98a44, { metalness: 0.9, roughness: 0.35 }), dx + 0.34, dy + 0.98, Z + 0.08);
    box(house, glass, 0.9, 1.1, 0.03, 0.35, dy + 1.4, Z); for (const x of [-0.5, 0, 0.5]) box(house, trim, x ? 0.1 : 0.04, 1.2, 0.06, 0.35 + x, dy + 1.4, Z + 0.01); for (const y of [0.8, 1.4, 2.0]) box(house, trim, 1.1, y === 1.4 ? 0.04 : 0.1, 0.06, 0.35, dy + y, Z + 0.01);
    /* lawn, a low hedge, and a painted street far behind */
    add(yard, new THREE.PlaneGeometry(40, 40), std(0x8b9a62, { roughness: 1, envMapIntensity: 0.3 }), -6, -0.03, 0, false).rotation.x = -Math.PI / 2;
    const leaves = std(0x66794c, { roughness: 1 }), rnd = random(12);
    for (let i = 0; i < 9; i++) add(yard, new THREE.IcosahedronGeometry(0.3 + rnd() * 0.12, 2), leaves, -3.4 - rnd() * 0.3, 0.2 + rnd() * 0.12, 1.2 - i * 0.42);
    const street = paint(1024, 512, (g, w, h) => {
      const f = g.createLinearGradient(0, 0, 0, h); f.addColorStop(0, '#b9cbd8'); f.addColorStop(0.45, '#dfe0d8'); f.addColorStop(0.72, '#f0dfc2'); f.addColorStop(1, '#d9cfae');
      g.fillStyle = f; g.fillRect(0, 0, w, h);
      const r = random(21), trees = (base, size, color) => { g.fillStyle = color; g.fillRect(0, h * base, w, h); for (let x = -10; x < w + 20; x += size * 0.6) { g.beginPath(); g.arc(x, h * base + r() * 8, size * (0.5 + r() * 0.6), 0, 7); g.fill(); } };
      trees(0.7, 46, '#b3bba0');
      for (const [x, ww, c] of [[90, 170, '#cfc6b4'], [420, 200, '#c3c9c6'], [760, 170, '#d2c3ae']]) { g.fillStyle = c; g.fillRect(x, h * 0.66, ww, h); g.fillStyle = '#8d8478'; g.beginPath(); g.moveTo(x - 16, h * 0.66); g.lineTo(x + ww / 2, h * 0.66 - ww * 0.34); g.lineTo(x + ww + 16, h * 0.66); g.fill(); g.fillStyle = '#7f8c90'; g.fillRect(x + ww * 0.2, h * 0.71, 26, 34); g.fillRect(x + ww * 0.65, h * 0.71, 26, 34); }
      trees(0.86, 30, '#93a074');
    });
    const far = add(yard, new THREE.PlaneGeometry(18, 9), new THREE.MeshBasicMaterial({ map: street }), -11, 2.4, -5.5, false); far.lookAt(3.2, 2.4, 2.75);
    yard.add(new THREE.HemisphereLight(0xe3edf6, 0xa89a7e, 1.3));
    const sun = new THREE.SpotLight(0xffdfb0, 2.6, 0, 1.0, 0.4, 0); sun.position.set(2.6, 4.4, 5.2); sun.target.position.set(-1.4, 1, -1.5);
    sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.camera.near = 1; sun.shadow.camera.far = 14; sun.shadow.bias = -0.0008; sun.shadow.normalBias = 0.01; sun.shadow.radius = 5; sun.shadow.autoUpdate = false; sun.shadow.needsUpdate = true;
    const soft = new THREE.SpotLight(0xe6eef6, 0.3, 0, 0.9, 1, 0); soft.position.set(-6, 4, 5); soft.target.position.set(-2, 1, -1.5);
    const glow = new THREE.PointLight(0xffe0b0, 0.4, 2.5, 2); glow.position.set(-1.5, DECK + 2.3, -1.1);
    yard.add(sun, sun.target, soft, soft.target, glow);
    yard.traverse((o) => { o.matrixAutoUpdate = false; o.updateMatrix(); });
  }

  /* ---------- skeleton helpers ---------- */
  const TURN = -0.1; // the sitter is turned a little, so the sling side faces the camera
  const turnQ = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), TURN);
  const body = (x, y, z) => V(x, y, z).applyQuaternion(turnQ);
  const LEFT = body(1, 0, 0), UP = V(0, 1, 0), FWD = body(0, 0, 1);
  const pos = (n) => bones[n].getWorldPosition(V());
  function setWorld(name, q) {
    const b = bones[name];
    b.quaternion.copy(b.parent.getWorldQuaternion(Q()).invert().multiply(q));
    b.updateMatrixWorld(true);
  }
  const rotate = (name, axis, a) => setWorld(name, Q().setFromAxisAngle(axis, a).multiply(bones[name].getWorldQuaternion(Q())));
  const aim = (name, dir) => setWorld(name, Q().setFromUnitVectors(rest[name].dir, dir.clone().normalize()).multiply(rest[name].world));
  /* turn a hand or forearm so it points along dir with the thumb side towards thumb */
  function frameQ(name, dir, thumb) {
    const basis = (d, t) => { const a = d.clone().normalize(), b = t.clone().addScaledVector(a, -t.dot(a)).normalize(); return new THREE.Matrix4().makeBasis(a, b, a.clone().cross(b)); };
    const side = name.endsWith('L') ? 1 : -1;
    const from = basis(name.startsWith('Hand') ? body(side, 0, 0) : rest[name].dir, body(0, 0, 1));
    return Q().setFromRotationMatrix(basis(dir, thumb).multiply(from.transpose())).multiply(rest[name].world);
  }
  function curl(s, finger, angles, palm) {
    angles.forEach((a, i) => {
      const n = finger + (finger === 'Thumb' ? i + 2 : i + 2) + '.' + s, b = bones[n];
      const d = b.children[0].getWorldPosition(V()).sub(b.getWorldPosition(V())).normalize();
      rotate(n, d.cross(palm).normalize(), a);
    });
  }

  function gather(s, finger, dir, k) { // bring a spread finger closer to a direction
    const b = bones[finger + '2.' + s], d = b.children[0].getWorldPosition(V()).sub(b.getWorldPosition(V())).normalize();
    setWorld(finger + '2.' + s, Q().slerp(Q().setFromUnitVectors(d, dir.clone().normalize()), k).multiply(b.getWorldQuaternion(Q())));
  }

  /* ---------- pose ---------- */
  const hipsHome = V(); // where the hips belong in every set except the porch
  const fixed = {}; // bones that never change relative to their parent: left arm in the sling, grip, legs
  const ARM_L = { upper: [0.2, -0.86, 0.46], fore: [-0.88, 0.17, 0.46] };
  const GRIP = { dir: [0.42, -0.3, 0.86], thumb: [0.62, 0.72, 0.2] };
  const REACH = { dir: [-0.12, -0.2, 0.97], thumb: [0.9, 0.42, 0.1] };
  let penLocal = null, gripQ, reachQ;

  function spine(breath, lean) {
    for (const n in rest) { bones[n].quaternion.copy(fixed[n] || rest[n].local); }
    bones.Hips.position.copy(hipsHome); // only the fall moves the hips
    bones.Hips.updateMatrixWorld(true);
    rotate('Abdomen', LEFT, 0.1 + lean * 0.17 - breath * 0.006);
    rotate('Torso', LEFT, 0.09);
    rotate('Chest', LEFT, 0.05);
    bones.Chest.scale.setScalar(1 + breath * 0.009);
    bones.Chest.updateMatrixWorld(true);
  }
  function freezePose() { // solved once in the neutral pose
    spine(0, 0);
    rotate('Shoulder.L', FWD, -0.05);
    aim('UpperArm.L', body(...ARM_L.upper));
    rotate('UpperArm.L', body(...ARM_L.upper).normalize(), -0.5); // share some of the forearm roll with the sleeve
    const fore = body(...ARM_L.fore), thumb = body(0, 1, 0);
    setWorld('LowerArm.L', frameQ('LowerArm.L', fore, thumb));
    setWorld('Hand.L', frameQ('Hand.L', fore, thumb));
    const palmL = fore.clone().normalize().cross(thumb).normalize(); if (palmL.dot(FWD) > 0) palmL.negate();
    const along = fore.clone().normalize();
    for (const [f, a, droop] of [['Index', 0.4, -0.15], ['Middle', 0.47, -0.05], ['Ring', 0.53, 0.04], ['Pinky', 0.58, 0.13]]) {
      gather('L', f, along.clone().addScaledVector(UP, droop), 1); curl('L', f, [a, a * 1.7, a * 1.3], palmL);
    }
    gather('L', 'Thumb', along.clone().addScaledVector(UP, -0.04).addScaledVector(palmL, 0.12), 0.9); curl('L', 'Thumb', [0, 0.3], palmL); // the thumb rests along the hand
    for (const s of ['L', 'R']) {
      const k = s === 'L' ? 1 : -1;
      aim('UpperLeg.' + s, body(k * 0.2, -0.05, 1)); aim('LowerLeg.' + s, body(k * 0.02, -1, 0.06));
      setWorld('Foot.' + s, Q().setFromAxisAngle(UP, k * 0.12).multiply(rest['Foot.' + s].world));
    }
    /* pen grip */
    const dir = body(...GRIP.dir), th = body(...GRIP.thumb);
    aim('UpperArm.R', body(-0.3, -0.8, 0.5));
    setWorld('LowerArm.R', frameQ('LowerArm.R', dir, th)); setWorld('Hand.R', frameQ('Hand.R', dir, th));
    const d = dir.clone().normalize(), t = th.clone().addScaledVector(d, -th.dot(d)).normalize(), palm = d.clone().cross(t).normalize(); // right hand: palm side
    if (palm.y > 0) palm.negate();
    for (const f of ['Index', 'Middle', 'Ring', 'Pinky']) gather('R', f, d, 0.7);
    curl('R', 'Index', [0.6, 0.72, 0.35], palm); curl('R', 'Middle', [0.8, 0.9, 0.5], palm);
    curl('R', 'Ring', [0.95, 1.05, 0.6], palm); curl('R', 'Pinky', [1.0, 1.1, 0.7], palm);
    const end = (n) => bones[n].children[0].getWorldPosition(V());
    gather('R', 'Thumb', end('Index4.R').sub(pos('Thumb2.R')), 1); gather('R', 'Thumb', d, 0.12);
    const grip = end('Index4.R').lerp(end('Thumb3.R'), 0.5), web = pos('Index2.R').lerp(pos('Thumb2.R'), 0.3).addScaledVector(palm, -0.014).addScaledVector(t, 0.012);
    const axis = web.clone().sub(grip).normalize(), nib = grip.clone().addScaledVector(axis, -0.036);
    addPen(nib, axis);
    penLocal = nib.clone().sub(pos('Hand.R')).applyQuaternion(bones['Hand.R'].getWorldQuaternion(Q()).invert());
    gripQ = frameQ('Hand.R', dir, th); reachQ = frameQ('Hand.R', body(...REACH.dir), body(...REACH.thumb));
    for (const n in rest) if (/\.(L|R)$/.test(n) && !/^(Shoulder|UpperArm|LowerArm|Hand)\.R$/.test(n)) fixed[n] = bones[n].quaternion.clone();
  }
  function rightArm(nib, handQ) {
    const wrist = nib.clone().sub(penLocal.clone().applyQuaternion(handQ)), S = pos('UpperArm.R');
    const a = rest['UpperArm.R'].len, b = rest['LowerArm.R'].len, to = wrist.clone().sub(S), d = Math.min(to.length(), (a + b) * 0.992);
    to.normalize();
    const pole = body(-0.75, -0.6, -0.5), out = pole.addScaledVector(to, -pole.dot(to)).normalize(), c = (a * a + d * d - b * b) / (2 * a * d);
    const elbow = S.clone().addScaledVector(to, a * c).addScaledVector(out, a * Math.sqrt(Math.max(0, 1 - c * c)));
    aim('UpperArm.R', elbow.clone().sub(S));
    const handThumb = V(0, 0, 1).applyQuaternion(turnQ).applyQuaternion(rest['Hand.R'].world.clone().invert()).applyQuaternion(handQ);
    setWorld('LowerArm.R', frameQ('LowerArm.R', wrist.clone().sub(pos('LowerArm.R')), handThumb));
    setWorld('Hand.R', handQ.clone());
  }
  function pose(s, breath, glance, scribble) {
    spine(breath, s.lean);
    const look = s.look * (1 - glance * 0.75);
    rotate('Neck', LEFT, look * 0.05); // the neck moves little, so it stays clear of the strap
    rotate('Head', LEFT, -0.25 + look * 0.43);
    rotate('Neck', UP, s.side * 0.2);
    rotate('Head', UP, 0.06 + s.side * 0.8 - glance * 0.1);
    rotate('Head', FWD, s.tilt);
    const nib = V(BILL.x - 0.035 + scribble.x, DESK + 0.0085 + scribble.y, BILL.z - 0.02 + scribble.z);
    const at = V(PHONE.x + 0.065, DESK + 0.035, PHONE.z - 0.015), k = s.phone;
    const goal = nib.lerp(at, k); goal.y += Math.sin(Math.PI * k) * 0.035;
    rightArm(goal, gripQ.clone().slerp(reachQ, k));
  }

  /* ---------- arm poses away from the desk pose ----------
     Each is solved once at load and stored as bone turns relative to the parent, so it can be blended.
     The pose with the sling never uses these. */
  const ARM_BONE = /^(Shoulder|UpperArm|LowerArm|Hand|Index\d|Middle\d|Ring\d|Pinky\d|Thumb\d)\.(L|R)$/, arms = {}, SIT = { calm: 0.1, hurt: 0.55, er: 0.05 };
  function reach(s, wrist, pole, dir, thumb, roll) { // two bone reach: wrist in world space, pole is where the elbow points
    const S = pos('UpperArm.' + s), a = rest['UpperArm.' + s].len, b = rest['LowerArm.' + s].len, to = wrist.clone().sub(S), d = Math.min(to.length(), (a + b) * 0.992);
    to.normalize();
    const p = body(...pole), out = p.addScaledVector(to, -p.dot(to)).normalize(), c = (a * a + d * d - b * b) / (2 * a * d);
    const elbow = S.clone().addScaledVector(to, a * c).addScaledVector(out, a * Math.sqrt(Math.max(0, 1 - c * c)));
    aim('UpperArm.' + s, elbow.clone().sub(S));
    setWorld('LowerArm.' + s, frameQ('LowerArm.' + s, wrist.clone().sub(elbow), body(...(roll || thumb))));
    setWorld('Hand.' + s, frameQ('Hand.' + s, body(...dir), body(...thumb)));
  }
  function fingers(s, dir, thumb, bend, tight = 0.4, thumbBend = [0.1, 0.2]) {
    const d = body(...dir).normalize(), t = body(...thumb), palm = d.clone().cross(t).normalize(); if (s === 'R') palm.negate();
    ['Index', 'Middle', 'Ring', 'Pinky'].forEach((f, i) => { gather(s, f, d, tight); curl(s, f, bend.map((v) => v * (1 + i * 0.05)), palm); });
    curl(s, 'Thumb', thumbBend, palm);
    return palm;
  }
  function solve(lean, fn) {
    spine(0, lean);
    for (const n in rest) if (ARM_BONE.test(n)) bones[n].quaternion.copy(rest[n].local);
    bones.Hips.updateMatrixWorld(true);
    fn();
    const map = {}; for (const n in rest) if (ARM_BONE.test(n)) map[n] = bones[n].quaternion.clone();
    return map;
  }
  function solveArms() {
    /* forearms resting on the empty desk */
    arms.calm = solve(SIT.calm, () => {
      reach('R', body(-0.185, DESK + 0.047, 0.42), [-0.8, -0.35, -0.3], [0.3, -0.1, 0.94], [0.88, 0.45, -0.24]); fingers('R', [0.3, -0.1, 0.94], [0.88, 0.45, -0.24], [0.22, 0.4, 0.25], 0.8);
      reach('L', body(0.185, DESK + 0.047, 0.4), [0.8, -0.35, -0.3], [-0.3, -0.1, 0.94], [-0.88, 0.45, -0.24]); fingers('L', [-0.3, -0.1, 0.94], [-0.88, 0.45, -0.24], [0.22, 0.4, 0.25], 0.8);
    });
    /* the hurt wrist drawn in to the chest, the other hand closed around it. between keeps the hand clear of the arm on the way */
    const hold = (gap, open, lift, at0 = [0.005, 1.35, 0.32], limp = [-0.86, 0.36, 0.42]) => () => {
      rotate('Shoulder.L', FWD, 0.13 * lift); rotate('Shoulder.R', FWD, -0.07 * lift);
      const W = body(...at0), limpThumb = [0.35, 0.9, 0.1];
      reach('L', W, [0.6, -0.8, 0.1], limp, limpThumb, [0.5, 0.6, 0.3]); fingers('L', limp, limpThumb, [0.4, 0.65, 0.5], 0.85, [0.05, 0.2]);
      const E = pos('LowerArm.L'), at = W.clone().lerp(E, 0.14), dir = [0.84, 0.52, 0.06], thumb = [-0.52, 0.84, 0.1];
      const d = body(...dir).normalize(), palm = body(0, 0, -1);
      reach('R', at.addScaledVector(d, -0.078).addScaledVector(palm, -0.052 - gap), [-0.7, -0.7, -0.1], dir, thumb, [-0.3, 0.9, 0.3]);
      fingers('R', dir, thumb, open ? [0.15, 0.25, 0.2] : [0.85, 1.15, 0.7], open ? 0.7 : 0.97, open ? [0, 0] : [0.25, 0.35]);
    };
    const low = [[0.01, 1.27, 0.34], [-0.86, 0.14, 0.46]]; // below the chin, so the face stays in sight
    arms.between = solve(SIT.hurt * 0.6, hold(0.09, true, 0.6, ...low));
    arms.hurt = solve(SIT.hurt, hold(0, false, 1, ...low));
    /* on the exam bed: the left arm as it will lie in the sling, on a cushion. The right hand rests on the bed */
    arms.er = solve(SIT.er, () => {
      for (const n in fixed) if (ARM_BONE.test(n) && n.endsWith('.L')) bones[n].quaternion.copy(fixed[n]);
      reach('R', body(-0.3, SEAT + 0.075, 0.1), [-0.7, 0, -0.7], [-0.1, -0.35, 0.93], [0.95, 0.1, 0.1]); fingers('R', [-0.1, -0.35, 0.93], [0.95, 0.1, 0.1], [0.12, 0.25, 0.2]);
    });
  }
  function poseFree(breath) { // sitting without the sling: at the desk before the fall, and on the exam bed
    const inER = story.set === 1, map = inER ? arms.er : arms.calm;
    spine(breath, inER ? SIT.er : SIT.calm);
    for (const n in map) bones[n].quaternion.copy(map[n]);
    bones.Chest.updateMatrixWorld(true);
    rotate('Neck', LEFT, 0.02);
    rotate('Head', LEFT, inER ? -0.12 : -0.2);
    rotate('Head', UP, inER ? -0.12 : 0.1);
    rotate('Head', FWD, inER ? 0.02 : 0.045);
  }

  /* ---------- the fall on the porch steps ----------
     One table of key moments. Each frame reads a smooth curve through them, then places the hips, bends the back and
     solves legs and arms, so the feet and the catching hand meet the steps. A plain function of p (0..1), so it scrubs both ways.
     Lengths are metres from the ground and the deck edge, angles are radians, positive leans forward or points the toes down.
     hy hz hips | pitch hips, bend back, roll to his left, head | ly lz lp left ankle and foot angle | ry rz rp the right one */
  const FALL = ['hy', 'hz', 'pitch', 'bend', 'roll', 'head', 'ly', 'lz', 'lp', 'ry', 'rz', 'rp'], FALL_KEYS = [
    [0.00, 1.505, -0.17, 0.00, 0.06, 0.00, 0.22, 0.715, -0.08, 0.05, 0.708, -0.24, 0.00], // on the deck, looking at the steps
    [0.10, 1.475, -0.11, 0.02, 0.06, 0.00, 0.26, 0.750, 0.08, 0.10, 0.710, -0.24, 0.02],
    [0.20, 1.375, -0.02, 0.04, 0.08, 0.02, 0.22, 0.550, 0.17, 0.05, 0.745, -0.23, 0.18], // the front foot meets the first step
    [0.26, 1.345, 0.02, 0.02, 0.06, 0.02, 0.12, 0.542, 0.24, -0.08, 0.772, -0.22, 0.30],
    [0.34, 1.245, 0.08, -0.04, 0.10, 0.04, -0.05, 0.540, 0.46, -0.35, 0.792, -0.20, 0.40], // and slides off it
    [0.43, 0.965, 0.20, 0.08, 0.30, 0.08, -0.30, 0.425, 0.76, -0.45, 0.775, -0.10, 0.45],
    [0.52, 0.625, 0.38, 0.32, 0.70, 0.16, -0.60, 0.190, 1.02, -0.35, 0.625, 0.16, 0.35],
    [0.58, 0.402, 0.50, 0.58, 1.02, 0.32, -0.84, 0.050, 1.14, -0.20, 0.300, 0.72, 0.15], // down on the second step, left hand on the third
    [0.65, 0.395, 0.51, 0.55, 0.96, 0.30, -0.50, 0.032, 1.16, -0.05, 0.205, 0.77, 0.00],
    [0.77, 0.397, 0.50, 0.16, 0.42, 0.05, -0.10, 0.031, 1.14, 0.00, 0.198, 0.77, 0.00],
    [0.88, 0.397, 0.50, 0.10, 0.38, 0.03, 0.06, 0.031, 1.14, 0.00, 0.198, 0.77, 0.00],
    [1.00, 0.397, 0.50, 0.12, 0.42, 0.03, 0.12, 0.031, 1.14, 0.00, 0.198, 0.77, 0.00]];
  /* directions of upper arm and forearm before the hands take over, right then left. x points away from the body */
  const SWING = ['rux', 'ruy', 'ruz', 'rfx', 'rfy', 'rfz', 'lux', 'luy', 'luz', 'lfx', 'lfy', 'lfz'], SWING_KEYS = [
    [0.00, 0.22, -1, 0.05, 0.08, -1, 0.28, 0.22, -1, -0.05, 0.08, -1, 0.25],
    [0.20, 0.28, -1, 0.22, 0.12, -0.9, 0.5, 0.26, -1, -0.2, 0.12, -1, 0.15],
    [0.34, 0.90, -0.45, 0.1, 0.75, 0.3, 0.5, 0.50, -0.8, 0.45, 0.25, -0.4, 0.85],
    [0.43, 1.00, 0.20, -0.1, 0.70, 0.75, 0.2, 0.45, -0.45, 0.85, 0.15, -0.35, 0.95],
    [0.55, 0.95, 0.40, -0.3, 0.60, 0.80, 0.0, 0.30, -0.75, 0.6, 0.05, -0.95, 0.35],
    [0.70, 0.60, -0.70, 0.3, -0.10, -0.1, 0.9, 0.30, -0.75, 0.6, 0.05, -0.95, 0.35]];
  const CATCH = { x: 0.38, y: DECK - 3 * STEP.rise + 0.045, z: 0.86 }; // the left wrist when the palm is on the third step
  function curve(keys, names, p) { // cubic through the keys that never swings past them
    let i = 0; while (i < keys.length - 2 && p > keys[i + 1][0]) i++;
    const A = keys[i], B = keys[i + 1], h = B[0] - A[0], t = THREE.MathUtils.clamp((p - A[0]) / h, 0, 1), out = {};
    const rate = (n, c) => (keys[n + 1][c] - keys[n][c]) / (keys[n + 1][0] - keys[n][0]);
    const tangent = (n, c) => { if (n === 0 || n === keys.length - 1) return 0; const a = rate(n - 1, c), b = rate(n, c); return a * b <= 0 ? 0 : 2 * a * b / (a + b); };
    names.forEach((name, k) => {
      const c = k + 1, m = tangent(i, c) * h, n = tangent(i + 1, c) * h, t2 = t * t, t3 = t2 * t;
      out[name] = (2 * t3 - 3 * t2 + 1) * A[c] + (t3 - 2 * t2 + t) * m + (3 * t2 - 2 * t3) * B[c] + (t3 - t2) * n;
    });
    return out;
  }
  function leg(s, y, z, pitch, spread) { // two bone reach from the hip to the ankle, knee to the front. spread moves foot and knee outwards
    const k = s === 'L' ? 1 : -1, S = pos('UpperLeg.' + s), a = rest['UpperLeg.' + s].len, b = rest['LowerLeg.' + s].len;
    const to = body(k * (0.12 + spread * 0.04), y, z).sub(S), d = Math.min(to.length(), (a + b) * 0.995); to.normalize();
    const pole = body(k * (0.08 + spread * 0.25), 0.5, 1), out = pole.addScaledVector(to, -pole.dot(to)).normalize(), c = (a * a + d * d - b * b) / (2 * a * d);
    const knee = to.clone().multiplyScalar(a * c).addScaledVector(out, a * Math.sqrt(Math.max(0, 1 - c * c)));
    aim('UpperLeg.' + s, knee); aim('LowerLeg.' + s, to.multiplyScalar(d).sub(knee));
    setWorld('Foot.' + s, Q().setFromAxisAngle(LEFT, pitch).multiply(Q().setFromAxisAngle(UP, k * 0.12)).multiply(rest['Foot.' + s].world));
  }
  function poseFall(p, breath) {
    const f = curve(FALL_KEYS, FALL, p), w = curve(SWING_KEYS, SWING, p), down = smooth(p, 0.4, 0.6);
    for (const n in rest) bones[n].quaternion.copy(rest[n].local);
    bones.Chest.scale.setScalar(1 + breath * 0.009 * smooth(p, 0.8, 1));
    bones.Hips.position.copy(bones.Hips.parent.worldToLocal(body(0, f.hy, f.hz))); bones.Hips.updateMatrixWorld(true);
    rotate('Hips', LEFT, f.pitch);
    rotate('Abdomen', LEFT, f.bend * 0.4); rotate('Torso', LEFT, f.bend * 0.3); rotate('Chest', LEFT, f.bend * 0.3);
    rotate('Abdomen', FWD, -f.roll * 0.5); rotate('Chest', FWD, -f.roll * 0.5);
    rotate('Neck', LEFT, f.head * 0.35); rotate('Head', LEFT, f.head * 0.65);
    rotate('Head', UP, 0.32 * smooth(p, 0.3, 0.7)); // the face turns a little towards the camera
    leg('L', f.ly, f.lz, f.lp, -down); /* the left knee stays in, clear of the left arm */ leg('R', f.ry, f.rz, f.rp, down);
    /* arms: swing freely, then the left hand meets the step, then both come in and the right hand closes around the left wrist */
    const catching = smooth(p, 0.42, 0.55), near = smooth(p, 0.64, 0.76), grab = smooth(p, 0.72, 0.82), open = smooth(p, 0.28, 0.4);
    for (const s of ['R', 'L']) {
      const k = s === 'L' ? 1 : -1, c = s === 'L' ? 'l' : 'r', get = (n) => body(k * w[c + n + 'x'], w[c + n + 'y'], w[c + n + 'z']), thumb = body(-k * 0.6, 0.4, 0.7);
      for (const n in arms.calm) if (n.endsWith(s) && !/^(Shoulder|UpperArm|LowerArm|Hand)/.test(n)) bones[n].quaternion.copy(arms.calm[n]).slerp(rest[n].local, open);
      aim('UpperArm.' + s, get('u')); setWorld('LowerArm.' + s, frameQ('LowerArm.' + s, get('f'), thumb)); setWorld('Hand.' + s, frameQ('Hand.' + s, get('f'), thumb));
      if (s === 'L' && catching > 0 && near < 1) {
        const names = ['UpperArm.L', 'LowerArm.L', 'Hand.L'], free = names.map((n) => bones[n].quaternion.clone());
        reach('L', body(CATCH.x, CATCH.y, CATCH.z), [1, 0.1, -0.4], [0.3, -0.12, 0.94], [-0.94, 0.1, 0.3], [-0.8, 0.2, 0.5]);
        names.forEach((n, i) => bones[n].quaternion.copy(free[i].slerp(bones[n].quaternion, catching)));
      }
      if (near) for (const n in arms.calm) if (n.endsWith(s)) { const q = bones[n].quaternion; q.slerp(arms.between[n], near); if (grab) q.slerp(arms.hurt[n], grab); }
    }
    bones.Hips.updateMatrixWorld(true);
  }

  function addPen(nib, axis) {
    const pen = new THREE.Group(), dark = std(0x24344a, { roughness: 0.28, envMapIntensity: 1 }), metal = std(0xc9a468, { metalness: 0.9, roughness: 0.28, envMapIntensity: 1.4 });
    add(pen, lathe([[0, 0], [0.0006, 0.0004], [0.0009, 0.003], [0.0026, 0.012], [0.0031, 0.016]], 20), metal);
    add(pen, lathe([[0.0031, 0.016], [0.0041, 0.024], [0.0043, 0.08], [0.0043, 0.0815]], 20), dark);
    add(pen, lathe([[0.0043, 0.0815], [0.0046, 0.082], [0.0046, 0.0845], [0.0043, 0.085]], 20), metal);
    add(pen, lathe([[0.0043, 0.085], [0.0042, 0.134], [0.003, 0.138], [0, 0.1385]], 20), dark);
    box(pen, metal, 0.002, 0.036, 0.0012, 0, 0.116, 0.0055);
    pen.position.copy(nib); pen.quaternion.setFromUnitVectors(UP, axis);
    front.add(pen); pen.updateMatrixWorld(true); bones['Hand.R'].attach(pen); sitterPen = pen;
  }

  /* ---------- character ---------- */
  function soften(geo, crease) { // smooth normals up to a crease angle
    const g = geo.index ? geo.toNonIndexed() : geo, p = g.attributes.position, n = p.count, a = V(), b = V(), c = V(), faces = [], at = new Map(), keys = [];
    for (let i = 0; i < n; i++) {
      if (i % 3 === 0) {
        a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1).sub(a); c.fromBufferAttribute(p, i + 2).sub(a);
        const area = b.cross(c).multiplyScalar(1e6).clone(); faces.push({ area, dir: area.clone().normalize() });
      }
      const k = [p.getX(i), p.getY(i), p.getZ(i)].map((v) => Math.round(v * 1e6)).join();
      keys.push(k); at.has(k) ? at.get(k).push(faces.length - 1) : at.set(k, [faces.length - 1]);
    }
    const out = new Float32Array(n * 3), min = Math.cos(crease);
    for (let i = 0; i < n; i++) {
      const own = faces[(i / 3) | 0], sum = V();
      for (const f of at.get(keys[i])) if (faces[f].dir.dot(own.dir) >= min) sum.add(faces[f].area);
      sum.normalize().toArray(out, i * 3);
    }
    g.setAttribute('normal', new THREE.BufferAttribute(out, 3));
    return g;
  }
  function relaxBrows(geo) {
    const p = geo.attributes.position; geo.computeBoundingBox();
    const { min, max } = geo.boundingBox, mid = (min.z + max.z) / 2;
    for (let i = 0; i < p.count; i++) {
      const inner = 1 - Math.abs(p.getX(i)) / max.x;
      p.setZ(i, mid + (p.getZ(i) - mid) * 0.75 + 0.00006 + inner * 0.00008); p.setY(i, p.getY(i) - 0.00005);
    }
  }
  /* The mouth is one tube with three shapes: calm, smile and wince. All have the same points, so they blend. */
  const face = { mouth: null, brows: [], eyes: [], last: '' };
  function addMouth() {
    const ray = new THREE.Raycaster(), N = 12;
    const shapes = [(u) => [u * 0.021, 1.6255 + u * u * 0.0022], (u) => [u * 0.031, 1.6205 + u * u * 0.0125], (u) => [u * 0.0235, 1.6275 - u * u * 0.0062 + Math.sin(u * 7.2) * 0.0014]];
    const radius = [() => 0.0021, (u) => 0.0029 - 0.0011 * u * u, () => 0.0024];
    const tubes = shapes.map((shape, n) => {
      const pts = [];
      for (let i = -N; i <= N; i++) {
        const [x, y] = shape(i / N); ray.set(body(x, y, 0.6), body(0, 0, -1));
        const hit = ray.intersectObject(person, true)[0]; if (hit) pts.push(hit.point.addScaledVector(FWD, 0.0006));
      }
      if (pts.length < 2 * N + 1) return null;
      const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 36, 1, 8), c = new THREE.CatmullRomCurve3(pts), p = g.attributes.position, nn = g.attributes.normal;
      for (let i = 0; i <= 36; i++) { const o = c.getPointAt(i / 36), r = radius[n](i / 18 - 1); for (let j = 0; j <= 8; j++) { const k = i * 9 + j; p.setXYZ(k, o.x + nn.getX(k) * r, o.y + nn.getY(k) * r, o.z + nn.getZ(k) * r); } }
      return g;
    });
    if (tubes.includes(null)) return;
    const m = add(front, tubes[0].clone(), std(0x6b3a28)); m.updateMatrixWorld(true); bones.Head.attach(m);
    face.mouth = { mesh: m, shapes: tubes.map((g) => g.attributes.position.array) };
  }
  function keepFace(o) { // brows and eyes: remember the calm shape and work out the others from it
    const g = o.geometry, p = g.attributes.position, base = p.array.slice(); g.computeBoundingBox();
    const { min, max } = g.boundingBox;
    if (o.material.name === 'Eye') { face.eyes.push({ p, base, mat: o.material, mid: (min.z + max.z) / 2 }); return; }
    const smile = base.slice(), wince = base.slice();
    for (let i = 0; i < base.length; i += 3) {
      const out = Math.abs(base[i]) / max.x, arch = 1 - (out - 0.6) ** 2 * 4;
      smile[i + 2] += 0.00004 + 0.00005 * Math.max(0, arch) + 0.00007 * out; // lifted and level
      wince[i + 2] += (0.5 - out) * 0.0002 + 0.00001; wince[i] *= 0.95; // inner ends up, outer ends down
    }
    face.brows.push({ p, base, smile, wince });
  }
  function setFace(smile, wince) {
    const key = smile.toFixed(3) + wince.toFixed(3); if (key === face.last) return; face.last = key;
    if (face.mouth) {
      const p = face.mouth.mesh.geometry.attributes.position, [a, b, c] = face.mouth.shapes;
      for (let i = 0; i < a.length; i++) p.array[i] = a[i] + (b[i] - a[i]) * smile + (c[i] - a[i]) * wince;
      p.needsUpdate = true;
    }
    for (const o of face.brows) { for (let i = 0; i < o.base.length; i++) o.p.array[i] = o.base[i] + (o.smile[i] - o.base[i]) * smile + (o.wince[i] - o.base[i]) * wince; o.p.needsUpdate = true; }
    for (const o of face.eyes) { const k = 1 - wince * 0.45 - smile * 0.08; for (let i = 2; i < o.base.length; i += 3) o.p.array[i] = o.mid + (o.base[i] - o.mid) * k; o.p.needsUpdate = true; }
  }

  /* ---------- cast on the LEFT forearm ----------
     Modelled in the rest pose around the forearm axis: x runs from elbow to hand, y is the back of the hand,
     z points to the little finger. Skinned to forearm, hand and thumb. The sleeve ends in a rolled cuff. */
  const CAST = { start: 0.066, end: 0.35 };
  const SHAPE = [ // x, centre y, centre z, half height (y), half width (z)
    [0.04, -0.002, 0, 0.0545, 0.0545], [0.1, -0.002, 0, 0.053, 0.0545], [0.16, 0, 0, 0.0475, 0.05], [0.215, 0, 0.002, 0.039, 0.0435],
    [0.258, 0.001, 0.003, 0.0345, 0.042], [0.29, 0, 0.004, 0.0345, 0.049], [0.32, -0.001, 0.014, 0.035, 0.054], [0.36, -0.001, 0.02, 0.0345, 0.0575]];
  function outline(s) {
    let i = 0; while (i < SHAPE.length - 2 && s > SHAPE[i + 1][0]) i++;
    const k = smooth(s, SHAPE[i][0], SHAPE[i + 1][0]);
    return SHAPE[i].map((v, n) => v + (SHAPE[i + 1][n] - v) * k);
  }
  function addCast() {
    const E = pos('LowerArm.L'), axis = pos('Hand.L').sub(E).normalize();
    const up = V(0, 1, 0).addScaledVector(axis, -axis.y).normalize(), out = up.clone().cross(axis);
    const local = (p) => { const d = p.clone().sub(E); return V(d.dot(axis), d.dot(up), d.dot(out)); };
    const world = (v) => E.clone().addScaledVector(axis, v.x).addScaledVector(up, v.y).addScaledVector(out, v.z);
    let cloth, skin;
    person.traverse((o) => {
      if (!o.isSkinnedMesh) return;
      const whole = o.geometry.clone(); let changed = false;
      const p = o.geometry.attributes.position, back = o.matrixWorld.clone().invert(), at = [];
      const put = (i, v) => { v.applyMatrix4(back); p.setXYZ(i, v.x, v.y, v.z); };
      if (o.material.name === 'Purple') { // drop the sleeve under the cast, tuck its last ring inside
        const hidden = (v) => v.x > CAST.start - 0.004 && v.x < 0.3 && Math.hypot(v.y, v.z) < 0.1;
        for (let i = 0; i < p.count; i++) at.push(local(o.localToWorld(o.getVertexPosition(i, V()))));
        if (!at.some(hidden)) return;
        cloth = o.material; const keep = [];
        for (let i = 0; i < p.count; i += 3) if (!(hidden(at[i]) && hidden(at[i + 1]) && hidden(at[i + 2]))) keep.push(i, i + 1, i + 2);
        for (const i of keep) if (hidden(at[i])) put(i, world(V(CAST.start + 0.012, at[i].y * 0.72, at[i].z * 0.72)));
        o.geometry.setIndex(keep); changed = true;
      } else if (o.material.name.startsWith('Skin')) { // slim the wrist so it stays inside
        for (let i = 0; i < p.count; i++) {
          const v = local(o.localToWorld(o.getVertexPosition(i, V())));
          if (v.x > 0.2 && v.x < 0.318 && Math.hypot(v.y, v.z) < 0.1) { put(i, world(V(v.x, v.y * 0.7, v.z * 0.7))); changed = true; }
        }
        if (changed) skin = o.material;
      }
      if (changed) sleeves.push({ mesh: o, whole, cut: o.geometry }); // both versions are kept, the story picks one
    });
    const skeleton = new THREE.Skeleton(['LowerArm.L', 'Hand.L', 'Thumb2.L'].map((n) => bones[n]));
    function tube(rings, around, point, weight, tint, material) {
      const p = [], c = [], si = [], sw = [], idx = [];
      for (let i = 0; i < rings; i++) for (let j = 0; j < around; j++) {
        const v = point(i, j / around);
        p.push(...world(v).toArray()); c.push(...tint(i, j / around)); si.push(0, 1, 2, 0); sw.push(...weight(v), 0);
        if (i === rings - 1) continue;
        const a = i * around + j, b = i * around + (j + 1) % around;
        idx.push(a, b, a + around, b, b + around, a + around); // mirrored arm, mirrored winding
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
      g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4));
      g.setIndex(idx); g.computeVertexNormals();
      const m = new THREE.SkinnedMesh(g, material); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; m.name = 'cast';
      front.add(m); m.updateMatrixWorld(true); m.bind(skeleton); castParts.push(m);
      return m;
    }
    /* hard shell: the wound casting tape shows only as faint ridges */
    const PITCH = 0.027, turnAt = (s, a) => (((s / PITCH + a) % 1) + 1) % 1;
    const wrap = (s, a) => { const f = turnAt(s, a); return f < 0.86 ? f / 0.86 : 1 - smooth(f, 0.86, 1); };
    const seam = (s, a) => { const f = turnAt(s, a); return smooth(f, 0.8, 0.94) * (1 - smooth(f, 0.97, 1)); };
    const shade = (k) => [1 - k * 0.07, 1 - k * 0.08, 1 - k * 0.1];
    const plaster = std(0xdcd2bd, { roughness: 0.6, vertexColors: true, envMapIntensity: 0.55 }), padding = std(0xebe4d4, { roughness: 1, vertexColors: true, envMapIntensity: 0.4 });
    function rows(a, b, count, lip) {
      const list = [[a + 0.016, -0.014], [a + 0.004, -0.008]];
      for (let i = 0; i <= 6; i++) { const t = Math.PI * i / 6; list.push([a + lip * (1 - Math.sin(t)) * (i < 3 ? 1 : 0) + (i < 3 ? 0 : lip * (i - 3) / 2), i < 3 ? -0.005 + 0.0025 * i : 0.0024 * Math.sin(t)]); }
      const from = a + lip * 1.5 + 0.002, to = b - lip * 1.5 - 0.002;
      for (let i = 0; i <= count; i++) list.push([from + (to - from) * i / count, 0, 1]);
      list.push([b - lip * 1.5, 0.0008], [b - lip, 0.0022], [b - lip * 0.5, 0.0024], [b - lip * 0.1, 0.0012], [b, -0.0015], [b - 0.001, -0.005], [b - 0.005, -0.009], [b - 0.016, -0.014]);
      return list;
    }
    const main = rows(CAST.start, CAST.end, 100, 0.005);
    tube(main.length, 56, (i, a) => {
      const [s, lift, on] = main[i], [, cy, cz, ry, rz] = outline(s), t = a * Math.PI * 2, r = lift + (on ? wrap(s, a) * 0.0011 : 0);
      return V(s, cy + Math.sin(t) * (ry + r), cz + Math.cos(t) * (rz + r));
    }, (v) => { const k = smooth(v.x, 0.215, 0.275); return [1 - k, k, 0]; }, (i, a) => shade(main[i][2] ? seam(main[i][0], a) : 0), plaster);
    const t2 = local(pos('Thumb2.L')), t3 = local(pos('Thumb3.L')), from = V(0.24, 0, 0.002);
    const path = new THREE.CatmullRomCurve3([from, t2.clone().lerp(from, 0.45), t2, t2.clone().lerp(t3, 0.5)]), len = path.getLength(), ring = rows(0, len, 40, 0.004);
    tube(ring.length, 36, (i, a) => {
      const [s, lift, on] = ring[i], u = Math.min(1, Math.max(0, s / len)), t = a * Math.PI * 2;
      const c = path.getPointAt(u), d = path.getTangentAt(u), n = V(0, 1, 0).addScaledVector(d, -d.y).normalize(), b = d.cross(n);
      const r = 0.018 + 0.0155 * smooth(u, 0, 0.6) - 0.006 * smooth(u, 0.6, 1) + lift + (on ? wrap(s, a) * 0.0005 : 0);
      return c.addScaledVector(n, Math.sin(t) * r).addScaledVector(b, Math.cos(t) * r);
    }, (v) => { const k = smooth(v.x, 0.3, 0.33); return [0, 1 - k, k]; }, (i, a) => shade(ring[i][2] ? seam(ring[i][0], a) : 0), plaster);
    /* soft padding that rolls out over each end of the shell */
    const pad = (at, half, thick, weight) => tube(17, 56, (i, a) => {
      const q = Math.PI * 2 * i / 16, t = a * Math.PI * 2, [, cy, cz, ry, rz] = outline(at), puff = 0.0004 * Math.sin(t * 11) + 0.0003 * Math.sin(t * 17 + 1);
      const l = 0.0006 + Math.sin(q) * thick + puff;
      return V(at - Math.cos(q) * half, cy + Math.sin(t) * (ry + l), cz + Math.cos(t) * (rz + l));
    }, () => weight, () => [1, 1, 1], padding);
    pad(CAST.start + 0.017, 0.0085, 0.0042, [1, 0, 0]); pad(CAST.end - 0.003, 0.0085, 0.0046, [0, 1, 0]);
    const CUFF = 14, FOLD = [[0.03, -0.03], [0.044, -0.014]], fabric = cloth.clone(); fabric.vertexColors = true;
    tube(CUFF + 3, 48, (i, a) => {
      const q = Math.PI * 2 * (i - 2) / CUFF, t = a * Math.PI * 2, [, cy, cz, ry, rz] = outline(CAST.start), fold = 0.0012 * Math.sin(t * 3 + 0.6) + 0.0008 * Math.sin(t * 7);
      if (i < 2) return V(FOLD[i][0], cy + Math.sin(t) * (ry + FOLD[i][1]), cz + Math.cos(t) * (rz + FOLD[i][1]));
      const r = 0.002 + Math.sin(q) * 0.005 + fold;
      return V(CAST.start - 0.002 - Math.cos(q) * 0.0115 + fold * 1.5, cy + Math.sin(t) * (ry + r), cz + Math.cos(t) * (rz + r));
    }, () => [1, 0, 0], () => [1, 1, 1], fabric);
    /* the bare forearm, seen in the ER before the splint is wrapped on */
    const bareSkin = skin.clone(); bareSkin.vertexColors = true;
    bareArm = tube(24, 32, (i, a) => {
      const s = mix(0.045, 0.292, i / 23), t = a * Math.PI * 2, [, cy, cz, ry, rz] = outline(s), slim = mix(0.8, 0.74, smooth(s, 0.05, 0.2));
      return V(s, cy + Math.sin(t) * ry * slim, cz + Math.cos(t) * rz * slim);
    }, (v) => { const k = smooth(v.x, 0.235, 0.29); return [1 - k, k, 0]; }, () => [1, 1, 1], bareSkin);
    castParts.pop();
  }
  const sleeves = [], castParts = []; let bareArm;
  /* castParts: shell, thumb, padding at the elbow, padding at the hand, rolled sleeve. k (0..1) winds the splint on from the elbow */
  function wrapCast(k) {
    const [shell, thumb, near, far, cuff] = castParts, on = (m, v) => { m.visible = v; };
    const part = (m, a, b) => { const v = THREE.MathUtils.clamp((k - a) / (b - a), 0, 1), n = m.geometry.index.count; m.geometry.setDrawRange(0, v >= 1 ? Infinity : Math.floor(n * v / 6) * 6); on(m, v > 0); };
    part(shell, 0.04, 0.8); part(thumb, 0.74, 0.96); on(near, k > 0.02); on(far, k >= 0.8); on(cuff, true);
    bareArm.visible = k < 0.98;
  }

  /* ---------- sling ----------
     Built once in the neutral seated pose, then parented to the chest bone. The left arm is also rigid
     relative to the chest, so arm, cast, pouch and strap breathe together. */
  function bodySurface(skip, only = /^(Purple|Skin)/, sleeves = false) { // the posed character as world space triangles
    const tris = [];
    person.traverse((o) => {
      if (!o.isSkinnedMesh || !only.test(o.material.name)) return;
      const g = o.geometry, si = g.attributes.skinIndex, sw = g.attributes.skinWeight, names = o.skeleton.bones.map((b) => b.name.replace(/\./g, ''));
      const idx = g.index ? Array.from(g.index.array) : [...Array(g.attributes.position.count).keys()];
      for (let i = 0; i < idx.length; i += 3) {
        const P = [0, 1, 2].map((k) => o.localToWorld(o.getVertexPosition(idx[i + k], V())));
        let best = 0, name = '';
        for (let k = 0; k < 4; k++) if (sw.getComponent(idx[i], k) > best) { best = sw.getComponent(idx[i], k); name = names[si.getComponent(idx[i], k)]; }
        if ((skip.test(name) && !(sleeves && o.material.name === 'Purple')) || Math.max(P[0].y, P[1].y, P[2].y) < 1.0) continue;
        const t = new THREE.Triangle(...P), n = t.getNormal(V()); if (n.lengthSq() < 0.5) continue;
        const c = P[0].clone().add(P[1]).add(P[2]).divideScalar(3);
        tris.push({ t, n, c, r: Math.max(...P.map((q) => q.distanceTo(c))) });
      }
    });
    const cp = V();
    return {
      tris,
      /* nearest point, distance (negative inside) and outward direction */
      near(p, limit = 0.2) {
        let d = limit, hit = null; const at = V();
        for (const f of tris) {
          if (p.distanceTo(f.c) - f.r > d) continue;
          f.t.closestPointToPoint(p, cp); const e = p.distanceTo(cp);
          if (e < d - 1e-7 || (hit && Math.abs(e - d) < 1e-6 && Math.abs(p.clone().sub(cp).dot(f.n)) > Math.abs(p.clone().sub(at).dot(hit.n)))) { d = Math.min(d, e); hit = f; at.copy(cp); }
        }
        if (!hit) return null;
        const inside = p.clone().sub(at).dot(hit.n) < 0, dir = d > 1e-5 ? p.clone().sub(at).divideScalar(inside ? -d : d) : hit.n.clone();
        return { at, dir, d: inside ? -d : d };
      }
    };
  }
  function pushOut(surface, p, gap) { const h = surface.near(p, 0.1); if (h && h.d < gap) p.copy(h.at).addScaledVector(h.dir, gap); return h; }

  const POUCH = { from: -0.07, to: 0.302 };
  function addSling() {
    const sling = new THREE.Group(); sling.name = 'sling'; front.add(sling); slingGroup = sling;
    const torso = bodySurface(/^(LowerArm|UpperArm|Hand|Index|Middle|Ring|Pinky|Thumb)/), leftHand = /^(LowerArmL|HandL|(Index|Middle|Ring|Pinky|Thumb)\dL)/, all = bodySurface(leftHand, undefined, true), hoodie = bodySurface(leftHand, /^Purple/, true), skin = bodySurface(leftHand, /^Skin/);
    const E = pos('LowerArm.L'), a = pos('Hand.L').sub(E).normalize(), u = UP.clone().addScaledVector(a, -a.y).normalize(), f = a.clone().cross(u); if (f.dot(FWD) < 0) f.negate();
    const at = (s, ff, uu) => E.clone().addScaledVector(a, s).addScaledVector(f, ff).addScaledVector(u, uu);

    const weaveMap = tile(weave(8, 0.22), 30, 22);
    const cloth = std(0x3a557d, { roughness: 0.94, side: THREE.DoubleSide, bumpMap: weaveMap, bumpScale: 0.3, envMapIntensity: 0.4 });
    const bind = std(0x2c4261, { roughness: 0.85, envMapIntensity: 0.4 }), thread = std(0xaebccb, { roughness: 0.9 });

    /* pouch: a hanging U that follows the cast. v = 0 is the top of the back panel, v = 1 the top of the front panel */
    const NS = 84, NV = 60;
    function point(s, v) {
      const [, cy, cz, ry, rz] = outline(Math.max(s, 0.04));
      const cap = s < 0.0 ? Math.sqrt(Math.max(0, 1 - (s / POUCH.from) ** 2)) : 1;
      const capUp = smooth(s, POUCH.from, -0.012), flare = smooth(s, 0.2, POUCH.to), rf = (ry + 0.0135 + flare * 0.004) * mix(0.02, 1, cap), ru = (rz + 0.014 + flare * 0.002) * mix(0.35, 1, cap);
      const back = (rz + 0.003) * smooth(s, 0.066, 0.112) + 0.012 * capUp, ahead = mix(0.05, 0.03, smooth(s, 0.02, 0.2)) * capUp - 0.03 * smooth(s, 0.225, POUCH.to) ** 2;
      const bend = Math.PI * 0.5 * Math.sqrt((rf * rf + ru * ru) / 2) * 2, total = back + bend + ahead, d = v * total;
      let ff, uu;
      if (d < back) { ff = -rf; uu = back - d; } else if (d > back + bend) { ff = rf - (d - back - bend) * 0.12; uu = d - back - bend; } else {
        const t = (d - back) / bend * Math.PI; ff = -Math.cos(t) * rf; uu = -Math.sin(t) * ru * (1 + 0.05 * Math.sin(t));
      }
      /* folds: drapes that run from the elbow corner and from the strap end, always outwards */
      const onFront = smooth(v, 0.35, 0.6), h = uu + 0.06;
      const psi = Math.atan2(h + 0.05, s + 0.11), dist = Math.hypot(h, s + 0.1);
      const folds = (0.5 + 0.5 * Math.sin(psi * 21 + 0.6)) * 0.0032 * smooth(dist, 0.05, 0.13) * (1 - smooth(dist, 0.2, 0.34))
        + (0.5 + 0.5 * Math.sin(Math.atan2(h - 0.09, 0.3 - s) * 17)) * 0.0024 * smooth(s, 0.1, 0.2) + 0.0014 * (1 + Math.sin(s * 70 + v * 9)) * smooth(cap, 0, 0.6);
      const len = Math.hypot(ff, uu) || 1, k = folds * onFront * (v > 0.97 ? 0.4 : 1);
      return at(s, cy + ff + ff / len * k, -cz + uu + Math.min(0, uu) / len * k);
    }
    const P = [], uv = [], idx = [];
    const grid = [];
    for (let i = 0; i <= NS; i++) {
      const s = mix(POUCH.from, POUCH.to, i / NS); grid.push([]);
      for (let j = 0; j <= NV; j++) {
        const p = point(s, j / NV); if (j < NV * 0.62) pushOut(torso, p, 0.0125);
        grid[i].push(p); P.push(p.x, p.y, p.z); uv.push(i / NS, j / NV);
        if (i < NS && j < NV) { const q = i * (NV + 1) + j; idx.push(q, q + 1, q + NV + 1, q + 1, q + NV + 2, q + NV + 1); }
      }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
    const pouch = add(sling, g, cloth); pouch.name = 'pouch';

    /* bound edge and a line of stitches just inside it */
    const rim = [];
    for (let i = 0; i <= NS; i += 3) rim.push(grid[i][0]);
    for (let j = 3; j < NV; j += 3) rim.push(grid[NS][j]);
    for (let i = NS; i >= 0; i -= 3) rim.push(grid[i][NV]);
    wire(rim, 0.0036, bind, sling, 260, true).name = 'rim';
    const stitchGeo = new THREE.CapsuleGeometry(0.0006, 0.0036, 2, 6);
    const stitches = [], line = (get, n, out) => { const c = new THREE.CatmullRomCurve3([...Array(n + 1).keys()].map(get)), L = c.getLength(), m = Math.floor(L / 0.0085); for (let i = 1; i < m; i++) stitches.push([c.getPointAt(i / m).addScaledVector(out(i / m), 0.0012), c.getTangentAt(i / m)]); };
    const normal = g.attributes.normal, nAt = (i, j) => V().fromBufferAttribute(normal, Math.round(i) * (NV + 1) + Math.round(j));
    const sgn = nAt(NS * 0.6, NV * 0.8).dot(f) > 0 ? 1 : -1;
    line((k) => grid[8 + Math.round(k * (NS - 12) / 40)][NV - 5], 40, (t) => nAt(8 + t * (NS - 12), NV - 5).multiplyScalar(sgn));
    line((k) => grid[NS - 4][NV - 5 - Math.round(k * 28 / 28)], 28, (t) => nAt(NS - 4, NV - 5 - t * 28).multiplyScalar(sgn));
    const st = new THREE.InstancedMesh(stitchGeo, thread, stitches.length), m4 = new THREE.Matrix4();
    stitches.forEach(([p, d], i) => st.setMatrixAt(i, m4.compose(p, Q().setFromUnitVectors(UP, d), V(1, 1, 1)))); sling.add(st);

    /* strap: a taut string pulled around the neck, pushed out of the hoodie until it rests on it */
    const start = at(0.226, -outline(0.226)[3] - 0.0135 - 0.013, 0.026); pushOut(torso, start, 0.0045);
    /* at the elbow the strap comes over the front edge and is sewn flat on the outside of the pouch */
    const TAB = 0.02, tabAt = (v, off) => point(TAB, v).addScaledVector(f, off), over = tabAt(1, 0.0085).addScaledVector(u, 0.004), tail = [0.96, 0.92, 0.88, 0.84].map((v) => tabAt(v, 0.0075));
    const ends = [start, over];
    /* near the pouch the strap runs flat behind the back panel, where it is sewn on, behind the neck it stands on edge between neck and hood */
    const nape = (k) => smooth(k, 0.32, 0.42) * (1 - smooth(k, 0.58, 0.68)), tuck = (k) => 1 - smooth(k, 0.1, 0.2);
    const N = 72, neck = pos('Neck'), n0 = (x, y, z) => neck.clone().add(body(x, y, z));
    const guide = new THREE.CatmullRomCurve3([ends[0], n0(-0.09, -0.08, 0.2), n0(-0.125, 0.05, 0.07), n0(-0.1, 0.07, -0.07), n0(0, 0.06, -0.15), n0(0.1, 0.07, -0.07), n0(0.125, 0.05, 0.07), n0(0.17, -0.08, 0.2), ends[1]]);
    const S = guide.getSpacedPoints(N);
    for (let round = 0; round < 90; round++) {
      for (let k = 0; k < 2; k++) for (let i = 1; i < N; i++) S[i].lerp(S[i - 1].clone().add(S[i + 1]).multiplyScalar(0.5), 0.6);
      for (let i = 1; i < N; i++) { const k = i / N; pushOut(hoodie, S[i], 0.0065 - 0.002 * tuck(k) + 0.0195 * nape(k)); pushOut(skin, S[i], 0.0125); }
    }
    S.push(...tail);
    /* ribbon: lay the width of the strap on the surface under each point */
    const spine = new THREE.CatmullRomCurve3(S), M = 150, W = 0.034, T = 0.0028, across = 7, rows = [], normals = [];
    for (let i = 0; i <= M; i++) { const c = spine.getPointAt(i / M), k = i / M, h = (nape(k) > 0.4 ? skin : all).near(c, 0.2); normals.push(h ? h.dir.clone() : FWD.clone()); }
    const lay = (k) => smooth(k, 0.8, 0.93); // turn flat onto the pouch at the elbow end
    for (let r = 0; r < 70; r++) for (let i = 1; i < M; i++) normals[i].add(normals[i - 1]).add(normals[i + 1]).normalize();
    normals.forEach((n, i) => n.lerp(f, lay(i / M)).normalize());
    for (let i = 0; i <= M; i++) {
      const p = spine.getPointAt(i / M), t = spine.getTangentAt(i / M), n = normals[i].clone().addScaledVector(t, -normals[i].dot(t)).normalize(), b = t.clone().cross(n), row = [];
      for (let j = 0; j < across; j++) { const o = (j / (across - 1) - 0.5) * W, q = p.clone().addScaledVector(b, o); let lift = 0; for (let k = 0; k < 8; k++) { const h = all.near(q.clone().addScaledVector(n, lift), 0.06); if (h && h.d < 0.006 && lift < 0.02) lift += Math.min(0.004, 0.0063 - h.d); else break; } row.push(lift); }
      rows.push({ p, n, b, row });
    }
    /* the fabric bridges dips: widest lift nearby, then averaged, so it never sinks below what the surface needs */
    const need = rows.map((w) => { const e = Math.max(...w.row); return w.row.map((v, j) => Math.max(v, e * 0.6, (w.row[Math.max(0, j - 1)] + w.row[Math.min(across - 1, j + 1)]) / 2)); }), REACH_ROWS = 6;
    const wide = need.map((_, i) => need[i].map((_, j) => { let m = 0; for (let k = -REACH_ROWS; k <= REACH_ROWS; k++) m = Math.max(m, need[Math.min(M, Math.max(0, i + k))][j]); return m; }));
    rows.forEach((w, i) => w.row.forEach((_, j) => { let sum = 0, n = 0; for (let k = -REACH_ROWS; k <= REACH_ROWS; k++) { sum += wide[Math.min(M, Math.max(0, i + k))][j]; n++; } w.row[j] = sum / n; }));
    const RP = [], RU = [], RI = [], ringN = across * 2;
    rows.forEach((w, i) => {
      for (let k = 0; k < ringN; k++) {
        const topSide = k < across, j = topSide ? k : ringN - 1 - k, o = (j / (across - 1) - 0.5) * W, edge = j === 0 || j === across - 1;
        const q = w.p.clone().addScaledVector(w.b, o).addScaledVector(w.n, w.row[j] + (topSide ? (edge ? T * 0.55 : T) : (edge ? T * 0.25 : 0)));
        RP.push(q.x, q.y, q.z); RU.push(i / M * 12, k / ringN);
        if (i < M) { const A = i * ringN + k, B = i * ringN + (k + 1) % ringN; RI.push(A, B, A + ringN, B, B + ringN, A + ringN); }
      }
    });
    const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.Float32BufferAttribute(RP, 3)); rg.setAttribute('uv', new THREE.Float32BufferAttribute(RU, 2)); rg.setIndex(RI); rg.computeVertexNormals();
    const strapMat = std(0x3a557d, { roughness: 0.88, bumpMap: tile(weave(8, 0.22), 8, 8), bumpScale: 0.3, envMapIntensity: 0.45 });
    const strap = add(sling, rg, strapMat); strap.name = 'strap'; strap.receiveShadow = false; // even tone along the whole band

    /* box of stitches that holds the strap end */
    const box4 = [[M - 1, 1], [M - 1, across - 2], [M - 9, across - 2], [M - 9, 1], [M - 1, 1]].map(([i, j]) => { const w = rows[i]; return w.p.clone().addScaledVector(w.b, (j / (across - 1) - 0.5) * W).addScaledVector(w.n, w.row[j] + T + 0.0004); });
    const sewn = []; for (let i = 0; i < 4; i++) { const n = Math.round(box4[i].distanceTo(box4[i + 1]) / 0.0055), d = box4[i + 1].clone().sub(box4[i]).normalize(); for (let k = 0; k < n; k++) sewn.push([box4[i].clone().lerp(box4[i + 1], (k + 0.5) / n), d]); }
    const sm = new THREE.InstancedMesh(stitchGeo, thread, sewn.length); sewn.forEach(([p, d], i) => sm.setMatrixAt(i, m4.compose(p, Q().setFromUnitVectors(UP, d), V(1, 0.8, 1)))); sling.add(sm);

    /* adjuster on the front of the strap */
    const w = rows[Math.round(M * 0.13)], buckle = new THREE.Group(); buckle.position.copy(w.p).addScaledVector(w.n, Math.max(...w.row) + T + 0.0016);
    const t = w.n.clone().cross(w.b); buckle.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(w.b, w.n, w.b.clone().cross(w.n)));
    const plastic = std(0x1f2937, { roughness: 0.35, envMapIntensity: 0.9 });
    for (const z of [-0.012, 0, 0.012]) box(buckle, plastic, W + 0.008, 0.0036, 0.0045, 0, 0, z);
    for (const x of [-1, 1]) box(buckle, plastic, 0.0045, 0.0036, 0.0285, x * (W / 2 + 0.003), 0, 0);
    sling.add(buckle);

    sling.updateMatrixWorld(true); bones.Chest.attach(sling);
    api._near = () => ({ hoodie: bodySurface(leftHand, /^Purple/, true), skin: bodySurface(leftHand, /^Skin/) });
    api._check = () => { // how far every sling vertex is from the hoodie right now, in millimetres
      const now = bodySurface(/^(LowerArmL|HandL|(Index|Middle|Ring|Pinky|Thumb)\dL|UpperArmL)/), withArm = bodySurface(leftHand, undefined, true), out = {};
      sling.traverse((o) => { if (!o.isMesh || o.isInstancedMesh || !o.name) return; let min = 9, under = 0; const q = o.geometry.attributes.position; for (let i = 0; i < q.count; i += 2) { const h = (o.name === 'strap' ? withArm : now).near(o.localToWorld(V().fromBufferAttribute(q, i)), 0.05); if (h) { min = Math.min(min, h.d); if (h.d < 0) under++; } } out[o.name] = [+(min * 1000).toFixed(2), under]; });
      return out;
    };
  }

  /* ---------- the story: which set is on and how far each small animation has come ----------
     set: 0 home before the fall (no cast), 3 the fall on the porch steps, 1 the ER (splint, no sling),
     2 home after it (cast in the sling, papers on the desk).
     fall, smile, wince, splint and up run from 0 to 1. Everything is a plain function of these, so it can run backwards. */
  const story = { set: 2, fall: 0, smile: 0, wince: 0, splint: 1, up: 0 };
  let dressed = -1;
  function dress() { // swap sets. The page hides this behind a dip to dark
    if (dressed === story.set) return;
    dressed = story.set;
    const inER = dressed === 1, after = dressed === 2, outside = dressed === 3;
    home.visible = !inER && !outside; er.visible = inER; porch.visible = outside; papers.visible = after; sitterPen.visible = after; slingGroup.visible = after;
    for (const o of face.eyes) o.mat.roughness = inER || outside ? 0.95 : 0.35; // no window glint in the eyes under the clinic lamps or the sun
    front.environment = inER || outside ? coolMap : envMap; setMood(outside ? 2 : inER ? 1 : 0);
    for (const s of sleeves) s.mesh.geometry = inER || after ? s.cut : s.whole;
    if (!inER && !after) { for (const m of castParts) m.visible = false; bareArm.visible = false; } else wrapCast(1);
  }

  /* ---------- beats ---------- */
  const KEYS = ['px', 'py', 'pz', 'tx', 'ty', 'tz', 'span', 'look', 'lean', 'side', 'tilt', 'phone', 'blur'];
  const view = (px, py, pz, tx, ty, tz, span) => ({ px, py, pz, tx, ty, tz, span });
  /* the shots without a paper to read: face on for the opening, and the exam bed */
  const FACE = { tall: view(0.12, 1.6, 3.1, 0.0, 1.5, 0.16), wide: view(0.12, 1.6, 3.1, 0.0, 1.5, 0.16) };
  const CLINIC = { tall: view(-0.02, 1.62, 3.4, -0.09, 1.38, 0.1), wide: view(0.1, 1.62, 3.3, -0.05, 1.38, 0.1) };
  /* the porch is seen from his left, in front of the steps. The camera sinks with him */
  const PORCH = [view(3.2, 1.7, 2.75, 0, 1.36, 0.1), view(2.95, 1.35, 3.0, 0, 0.6, 0.7)];
  /* on narrow screens the frame follows him to the left while he pitches forward onto his hand, and is back once he sits.
     pan: share of the width, wide: how much more is seen. The tallest phones need more of both */
  const FOLLOW = { pan: () => mix(0.2, 0.16, smooth(aspect, 0.45, 0.55)), wide: () => mix(0.28, 0.13, smooth(aspect, 0.45, 0.55)) };
  const follow = (p) => smooth(p, 0.44, 0.6) * (1 - smooth(p, 0.67, 0.83)) * (1 - smooth(aspect, 0.62, 1.1));
  const BEATS = [ // span is the height in metres seen at the target
    { tall: view(0.13, 1.95, 3.6, 0.072, 1.41, 0.1, 2.52), wide: view(0.12, 1.8, 3.2, 0.02, 1.45, 0.1, 1.5), look: 0.55, lean: 0, side: 0, tilt: 0.02, phone: 0, blur: 0.8 },
    { tall: view(0.14, 1.82, 2.2, -0.015, 1.32, 0.25, 1.44), wide: view(0.3, 1.72, 2.0, 0.06, 1.36, 0.2, 0.95), look: 1, lean: 0.75, side: -0.05, tilt: 0.04, phone: 0, blur: 1.3 },
    { tall: view(-0.22, 1.84, 2.4, -0.1, 1.34, 0.25, 1.52), wide: view(-0.25, 1.75, 2.2, -0.08, 1.38, 0.2, 1.05), look: 0.8, lean: 0.35, side: -0.5, tilt: -0.02, phone: 1, blur: 1.2 },
    { tall: view(0.16, 1.85, 3.0, 0.02, 1.4, 0.1, 1.95), wide: view(0.2, 1.75, 2.8, 0.04, 1.42, 0.1, 1.25), look: 0.12, lean: -0.15, side: 0.06, tilt: 0.0, phone: 0, blur: 1 }];
  const state = {}, goal = {};
  let beat = 0, progress = 0, aspect = 1;
  function aimState() {
    const a = BEATS[beat], b = BEATS[Math.min(3, beat + 1)], k = smooth(progress, 0, 1), w = smooth(aspect, 0.55, 1.35);
    const get = (s, n) => (n in s.tall ? mix(s.tall[n], s.wide[n], w) : s[n]);
    for (const n of KEYS) goal[n] = mix(get(a, n), get(b, n), k);
  }
  const snap = () => { aimState(); Object.assign(state, goal); };
  function damp(dt) { aimState(); const k = 1 - Math.exp(-dt * 2.6); for (const n of KEYS) state[n] += (goal[n] - state[n]) * k; }

  /* ---------- drawing ---------- */
  let targets, quad, quadScene, quadCam, shift = null, lens = null, roomKey = '';
  function buildBlur() {
    const opt = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
    targets = [new THREE.WebGLRenderTarget(4, 4, { ...opt, samples: 4 }), new THREE.WebGLRenderTarget(4, 4, { ...opt, depthBuffer: false }), new THREE.WebGLRenderTarget(4, 4, { ...opt, depthBuffer: false })];
    const vertexShader = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
    const base = { vertexShader, depthTest: false, depthWrite: false };
    quad = {
      blur: new THREE.ShaderMaterial({ ...base, toneMapped: false, uniforms: { map: { value: null }, step: { value: new THREE.Vector2() } }, fragmentShader: `
        uniform sampler2D map; uniform vec2 step; varying vec2 vUv;
        void main(){ vec3 c = vec3(0.0); float t = 0.0;
          for (int i = -6; i <= 6; i++) { float x = float(i), w = exp(-x * x / 14.0); vec3 s = texture2D(map, vUv + step * x).rgb;
            if (any(isnan(s))) s = vec3(0.0); // one broken or endlessly bright pixel must not become a white square
            c += min(s, vec3(8.0)) * w; t += w; }
          gl_FragColor = vec4(c / t, 1.0); }` }),
      show: new THREE.ShaderMaterial({ ...base, uniforms: { map: { value: null } }, fragmentShader: `
        uniform sampler2D map; varying vec2 vUv;
        void main(){ vec2 d = vUv - 0.5; gl_FragColor = vec4(texture2D(map, vUv).rgb * (1.0 - dot(d, d) * 0.5), 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }` })
    };
    quadScene = new THREE.Scene(); quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    quad.mesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), quad.show); quad.mesh.frustumCulled = false; quadScene.add(quad.mesh);
  }
  function pass(material, from, to) { quad.mesh.material = material; material.uniforms.map.value = from.texture; renderer.setRenderTarget(to); renderer.render(quadScene, quadCam); }
  function draw() {
    const s = state;
    let px = s.px, py = s.py, pz = s.pz, tx = s.tx, ty = s.ty, tz = s.tz;
    if (story.set === 3) {
      const k = smooth(story.fall, 0.22, 0.72);
      [px, py, pz, tx, ty, tz] = ['px', 'py', 'pz', 'tx', 'ty', 'tz'].map((n) => mix(PORCH[0][n], PORCH[1][n], k));
    } else if (story.set < 2) {
      const w = smooth(aspect, 0.55, 1.35), v = story.set ? CLINIC : FACE, o = (n) => mix(v.tall[n], v.wide[n], w);
      [px, py, pz, tx, ty, tz] = ['px', 'py', 'pz', 'tx', 'ty', 'tz'].map(o);
    }
    camera.position.set(px, py, pz); camera.lookAt(tx, ty, tz);
    camera.fov = 2 * Math.atan(s.span / 2 / camera.position.distanceTo(V(tx, ty, tz))) * 180 / Math.PI;
    const f = story.set === 3 ? follow(story.fall) : 0;
    if (lens) camera.fov = 2 * Math.atan(lens.span * (1 + f * FOLLOW.wide()) / camera.aspect / 2 / camera.position.distanceTo(V(tx, ty, tz))) * 180 / Math.PI;
    if (shift) shift(camera);
    camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    if (lens) { // moved in the projection, so the perspective stays natural
      camera.projectionMatrix.elements[8] = 1 - (lens.ax + f * FOLLOW.pan()) * 2; camera.projectionMatrix.elements[9] = lens.ay * 2 - 1;
      camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    }
    /* nothing in the room moves, so its blurred picture is kept until the camera, the blur or the size changes */
    const key = [story.set, ...camera.matrixWorld.elements, ...camera.projectionMatrix.elements, s.blur, targets[0].width, targets[0].height].join();
    if (key !== roomKey) {
      roomKey = key;
      renderer.setRenderTarget(targets[0]); renderer.render([room, erRoom, room, yard][story.set], camera);
      const texel = s.blur * 0.00115;
      quad.blur.uniforms.step.value.set(texel / camera.aspect, 0); pass(quad.blur, targets[0], targets[1]);
      quad.blur.uniforms.step.value.set(0, texel); pass(quad.blur, targets[1], targets[2]);
    }
    pass(quad.show, targets[2], null);
    renderer.autoClear = false; renderer.clearDepth(); renderer.render(front, camera); renderer.autoClear = true;
  }

  /* ---------- time ---------- */
  let clock = 0, last = null, running = true, still = false;
  function idle(t) {
    const breath = 0.5 - 0.5 * Math.cos(t * Math.PI * 2 / 4.2);
    const c = t % 7.4, glance = smooth(c, 2.0, 2.9) * (1 - smooth(c, 3.9, 4.9)); // looks up from the bill, then back
    const write = 1 - Math.max(glance, smooth(c, 5.6, 6) * (1 - smooth(c, 6.6, 7)));
    const scribble = V(Math.sin(t * 5.1) * 0.0045 * write + Math.sin(t * 0.8) * 0.011, (1 - write) * 0.007 + Math.abs(Math.sin(t * 5.1)) * 0.0012 * write, Math.sin(t * 7.3 + 1) * 0.003 * write);
    return { breath, glance, scribble };
  }
  function frame(t, dt, show = true) {
    if (!api.ready) return;
    damp(dt);
    if (!show) return;
    const i = idle(still ? 0 : t);
    dress();
    if (story.set === 2) {
      const up = story.up; // the last beat: the head comes up from the desk and the pen rests
      if (up) i.scribble.multiplyScalar(1 - up);
      pose(up ? { ...state, look: state.look - up * 0.2, side: state.side * (1 - up) } : state, i.breath, i.glance * (1 - state.phone) * 0.8 * (1 - up), i.scribble);
    } else if (story.set === 3) poseFall(story.fall, i.breath);
    else poseFree(i.breath);
    if (story.set === 1) wrapCast(story.splint);
    setFace(story.smile, story.wince);
    api._screen.emissiveIntensity = 0.4 + state.phone * 1.6;
    draw();
  }
  function loop(ms) {
    requestAnimationFrame(loop);
    if (!running || document.hidden) { last = null; return; }
    const dt = last === null ? 0 : Math.min(0.1, (ms - last) / 1000);
    last = ms; clock += dt; frame(clock, dt);
  }

  api.setBeat = (i, p = 0, now = false) => { beat = Math.min(3, Math.max(0, i | 0)); progress = Math.min(1, Math.max(0, p)); if (now) snap(); };
  api.setLens = (l) => { lens = l; };
  api.setStory = (o) => { for (const n in story) if (o[n] !== undefined) story[n] = o[n]; };
  api.snap = snap;
  api.pause = () => { running = false; };
  api.play = () => { running = true; last = null; };
  api.setTime = (t) => { running = false; const dt = Math.max(0, t - clock); clock = t; frame(t, dt); };
  api.step = (dt, show = true) => { running = false; clock += dt; frame(clock, dt, show); }; // advance by dt, optionally without drawing
  api.resize = () => {
    if (!renderer) return;
    const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight, r = Math.min(devicePixelRatio || 1, 2);
    renderer.setPixelRatio(r); renderer.setSize(w, h, false);
    roomKey = '';
    const k = Math.min(1, 900 / (h * r)); for (const t of targets) t.setSize(Math.round(w * r * k), Math.round(h * r * k));
    const first = aspect !== w / h; aspect = camera.aspect = w / h; if (first) snap();
    if (api.ready && !running) frame(clock, 0);
  };

  function mainBone(o) {
    const count = {}, g = o.geometry.attributes;
    for (let i = 0; i < g.skinIndex.count; i++) { let b = 0; for (let k = 1; k < 4; k++) if (g.skinWeight.getComponent(i, k) > g.skinWeight.getComponent(i, b)) b = k; const n = o.skeleton.bones[g.skinIndex.getComponent(i, b)].name; count[n] = (count[n] || 0) + 1; }
    return Object.keys(count).sort((x, y) => count[y] - count[x])[0];
  }
  function buildPerson(gltf) {
    person = gltf.scene; person.quaternion.premultiply(turnQ); front.add(person);
    person.traverse((o) => {
      if (o.isBone) bones[o.name.replace(/([a-z0-9])([LR])$/, '$1.$2')] = o;
      if (!o.isMesh) return;
      const m = o.material, name = m.name;
      o.castShadow = o.receiveShadow = true; o.frustumCulled = false;
      if (name === 'Eyebrows') { relaxBrows(o.geometry); m.color.set('#3f2416'); }
      const shin = name.startsWith('Skin') && /^LowerLeg/.test(mainBone(o));
      if (name !== 'Eye') o.geometry = soften(o.geometry, name === 'Hair' ? 0.6 : shin ? 3.2 : name === 'Purple' ? 1.5 : 1.05);
      m.metalness = 0; m.roughness = name === 'Eye' ? 0.35 : name.startsWith('Skin') ? 0.7 : 0.92; m.envMapIntensity = 0.4;
      if (name.startsWith('Skin')) m.color.multiply(new THREE.Color(1.1, 0.92, 0.88));
      if (name === 'Eyebrows' || name === 'Eye') keepFace(o);
      if (name === 'Purple') m.color.set('#78392a');
      if (name === 'LightBlue') m.color.set('#3b4a5c');
      if (shin) { o.material = m.clone(); o.material.name = 'Trousers'; o.material.color.set('#3b4a5c'); o.material.roughness = 0.92; const p = o.geometry.attributes.position, n = o.geometry.attributes.normal; for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) + n.getX(i) * 0.00013, p.getY(i) + n.getY(i) * 0.00013, p.getZ(i) + n.getZ(i) * 0.00013); }
    });
    person.updateMatrixWorld(true);
    for (const n in bones) {
      const b = bones[n], kid = b.children.find((c) => c.isBone), along = kid ? kid.getWorldPosition(V()).sub(pos(n)) : V(0, 1, 0);
      rest[n] = { local: b.quaternion.clone(), world: b.getWorldQuaternion(Q()), len: along.length(), dir: along.normalize() };
    }
    hipsHome.copy(bones.Hips.position);
    addMouth(); addCast(); freezePose(); addSling(); solveArms();
  }

  api.init = (el, options = {}) => {
    if (renderer) return;
    canvas = el; still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const fail = (e) => options.onfail && options.onfail(String((e && e.message) || e));
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
      renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.95;
      renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      camera = new THREE.PerspectiveCamera(30, 1, 0.1, 20);
      envMap = buildEnvironment(); coolMap = buildEnvironment(true); buildRoom(); buildDesk(); buildClinicRoom(); buildClinic(); buildYard(); buildPorch(); buildBlur(); api.resize();
      canvas.addEventListener('webglcontextrestored', () => { roomKey = ''; });
    } catch (e) { fail(e); return; }
    new THREE_GLTF.GLTFLoader().load(options.glb, (gltf) => {
      try {
        buildPerson(gltf); api.ready = true; snap();
        for (const set of [1, 2, 3, 0]) { story.set = set; frame(0, 0); } // draw every set once now, so no scroll has to wait for one if (options.manual) running = false; else frame(clock, 0);
        if (window.ResizeObserver) new ResizeObserver(() => api.resize()).observe(canvas); else addEventListener('resize', api.resize);
        if (!options.manual) requestAnimationFrame(loop);
        if (options.onready) options.onready();
      } catch (e) { api.ready = false; fail(e); }
    }, undefined, fail);
  };
  api._debug = { state, goal, bones, get front() { return front; }, pos, setCamera(p, t, span) { shift = (c) => { c.position.set(...p); c.lookAt(...t); c.fov = 2 * Math.atan(span / 2 / c.position.distanceTo(V(...t))) * 180 / Math.PI; }; }, freeCamera() { shift = null; } };

  return api;
})();
