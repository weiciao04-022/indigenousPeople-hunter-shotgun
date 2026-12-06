// 3D 地形捲動敘事（參考紐時：滿版、捲動帶鏡頭、深色文字卡、細線標註、小地圖、減少動態）
// 地形：data/terrain/<name>.json/.bin（analysis/make_terrain.py 產生）
// 每一步的鏡頭與標註寫在下面 STEPS；文字在 index.html 的 .t3x-step
import * as THREE from 'three';

const CONFIG = {
  name: 'shizi',
  exaggeration: 2,      // 高度放大倍數，圖說會寫出（待暐喬決定）
  base_m: 500,          // 台座厚度（公尺，未放大）
  ramp: [               // 高度色階（公尺）：避開網站的甲式綠、乙式褐
    [0, '#e9e3d3'], [100, '#dcd6b8'], [400, '#bfc49f'], [900, '#97a487'],
    [1500, '#77867a'], [2200, '#6b6f72'], [3000, '#a9a7a2'],
  ],
  plinth: '#3a3d42',
  flyMs: 1600,
};

// 地點：只放公開機關與鄉鎮層級的概略位置，不放獵場、受訪者住處
// verified:false＝試作用概略值，上線前要換成官方地址的座標
const PLACES = {
  fangliao: { lon: 120.593, lat: 22.366, label: '枋寮分局', sub: '枋寮鄉', verified: false },
  county:   { lon: 120.488, lat: 22.683, label: '屏東縣政府、縣警察局', sub: '屏東市', verified: false },
  chiayi:   { lon: 120.441, lat: 23.479, label: '2025 年第二梯次訓練', sub: '嘉義市', verified: false },
  north:    { lon: 121.30,  lat: 24.99,  label: '2025 年第一梯次訓練', sub: '桃園市、新北市', verified: false },
};

// 鏡頭：target 為經緯度（省略＝模型中心）；az＝從哪個方位看過去（度，0＝從南往北看）；el＝仰角；d＝距離倍數
const STEPS = [
  { az: -18, el: 52, d: 1.0, ann: [] },
  { az: 0, el: 62, d: 1.9, ann: [{ edge: 'chiayi' }, { edge: 'north' }], mini: ['chiayi', 'north'] },
  { target: [120.70, 22.30], az: 40, el: 38, d: 0.55, ann: [{ edge: 'fangliao' }], mini: ['fangliao'] },
  // 三個分駐（派出）所的座標拿到後，在這一步加上 { ring: [經度, 緯度], r: 公里, label, sub }
  { target: [120.68, 22.28], az: 60, el: 30, d: 0.5, ann: [] },
  { az: 35, el: 45, d: 1.3, ann: [{ edge: 'county' }, { edge: 'fangliao' }], mini: ['county', 'fangliao'] },
  { az: -18, el: 52, d: 1.0, ann: [] },
];

const root = document.getElementById('terrain3d');
if (root) init(root);

async function init(root) {
  const stage = root.querySelector('.t3x-stage');
  const status = root.querySelector('.t3-status');
  let meta, heights;
  try {
    const base = `data/terrain/${CONFIG.name}`;
    const [m, b] = await Promise.all([fetch(`${base}.json`), fetch(`${base}.bin`)]);
    if (!m.ok || !b.ok) throw new Error('missing');
    meta = await m.json();
    heights = new Int16Array(await b.arrayBuffer());
  } catch (e) {
    status.textContent = '地形資料尚未產生：請執行 analysis/make_terrain.py。';
    return;
  }
  status.remove();

  const { width: W, height: H, step_m: STEP } = meta;
  const KM = 1 / 1000;
  const sx = (W - 1) * STEP * KM, sz = (H - 1) * STEP * KM;
  const yOf = h => h * CONFIG.exaggeration * KM;
  const xOf = c => c * STEP * KM - sx / 2;
  const zOf = r => r * STEP * KM - sz / 2;
  const hAt = (r, c) => heights[r * W + c];
  const ND = meta.nodata ?? -32768;
  const ok = (r, c) => r >= 0 && c >= 0 && r < H && c < W && heights[r * W + c] !== ND;
  const cellOk = (r, c) => r >= 0 && c >= 0 && r < H - 1 && c < W - 1 &&
    ok(r, c) && ok(r + 1, c) && ok(r, c + 1) && ok(r + 1, c + 1);
  const toGrid = makeProjector(meta);
  // 經緯度 → 場景座標（模型外的點也算得出來，用來指方向）
  function lonlat(lon, lat) {
    const g = toGrid(lon, lat);
    const r = Math.round(g.r), c = Math.round(g.c);
    const y = ok(r, c) ? yOf(hAt(r, c)) : 0;
    return new THREE.Vector3(g.c * STEP * KM - sx / 2, y, g.r * STEP * KM - sz / 2);
  }

  // ---------- 地形 ----------
  const ramp = CONFIG.ramp.map(([h, c]) => [h, new THREE.Color(c)]);
  const tmp = new THREE.Color();
  function colorFor(h) {
    if (h <= ramp[0][0]) return tmp.copy(ramp[0][1]);
    for (let i = 1; i < ramp.length; i++) if (h <= ramp[i][0]) {
      const t = (h - ramp[i - 1][0]) / (ramp[i][0] - ramp[i - 1][0]);
      return tmp.copy(ramp[i - 1][1]).lerp(ramp[i][1], t);
    }
    return tmp.copy(ramp[ramp.length - 1][1]);
  }
  const pos = [], col = [], wall = [], floorPos = [];
  const baseY = -CONFIG.base_m * CONFIG.exaggeration * KM;
  function tri(a, b, c) {
    colorFor((hAt(a[0], a[1]) + hAt(b[0], b[1]) + hAt(c[0], c[1])) / 3);
    for (const [r, cc] of [a, b, c]) { pos.push(xOf(cc), yOf(hAt(r, cc)), zOf(r)); col.push(tmp.r, tmp.g, tmp.b); }
  }
  function side(r1, c1, r2, c2) {
    const p1 = [xOf(c1), yOf(hAt(r1, c1)), zOf(r1)], p2 = [xOf(c2), yOf(hAt(r2, c2)), zOf(r2)];
    wall.push(...p1, p1[0], baseY, p1[2], ...p2, ...p2, p1[0], baseY, p1[2], p2[0], baseY, p2[2]);
  }
  for (let r = 0; r < H - 1; r++) for (let c = 0; c < W - 1; c++) {
    if (!cellOk(r, c)) continue;
    tri([r, c], [r + 1, c], [r, c + 1]);
    tri([r, c + 1], [r + 1, c], [r + 1, c + 1]);
    if (!cellOk(r - 1, c)) side(r, c, r, c + 1);
    if (!cellOk(r + 1, c)) side(r + 1, c + 1, r + 1, c);
    if (!cellOk(r, c - 1)) side(r + 1, c, r, c);
    if (!cellOk(r, c + 1)) side(r, c + 1, r + 1, c + 1);
    const xa = xOf(c), xb = xOf(c + 1), za = zOf(r), zb = zOf(r + 1);
    floorPos.push(xa, baseY, za, xb, baseY, za, xa, baseY, zb, xb, baseY, za, xb, baseY, zb, xa, baseY, zb);
  }
  const mesh = (arr, mat, colors) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3));
    if (colors) g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    g.computeVertexNormals();
    return new THREE.Mesh(g, mat);
  };
  const plinthMat = new THREE.MeshLambertMaterial({ color: CONFIG.plinth, side: THREE.DoubleSide });
  const scene = new THREE.Scene();
  scene.add(mesh(pos, new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true }), col));
  scene.add(mesh(wall, plinthMat), mesh(floorPos, plinthMat));
  scene.add(new THREE.HemisphereLight(0xfffdf8, 0x8a8170, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(-40, 60, -30);
  scene.add(sun);
  scene.fog = new THREE.Fog(0xe4e0d6, 1, 2);      // 遠處淡出，像空拍的霧氣；距離在 resize 時設定

  // ---------- 相機 ----------
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  stage.prepend(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 5000);
  const R = 0.5 * Math.hypot(sx, sz) * 1.08;
  let fitDist = R;
  function fit() {
    const vf = THREE.MathUtils.degToRad(camera.fov) / 2;
    const hf = Math.atan(Math.tan(vf) * camera.aspect);
    fitDist = R / Math.sin(Math.min(vf, hf));
    scene.fog.near = fitDist * 1.0; scene.fog.far = fitDist * 3.5;
  }
  function viewFor(s) {
    const target = s.target ? lonlat(...s.target) : new THREE.Vector3(0, 0, 0);
    const az = THREE.MathUtils.degToRad(s.az), el = THREE.MathUtils.degToRad(s.el);
    const d = fitDist * s.d;
    // az=0：相機在南邊往北看（場景的 +z 是南）
    const p = new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(d).add(target);
    return { p, t: target };
  }
  const cur = { p: new THREE.Vector3(), t: new THREE.Vector3() };
  let from = null, to = null, t0 = 0, stepIdx = 0, dirty = true;

  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // 文字卡會蓋住畫面一側：桌機把模型往右推、手機往上推
    const shiftX = w >= 900 ? Math.min(240, w * 0.17) : 0, shiftY = w < 640 ? h * 0.18 : 0;
    camera.setViewOffset(w, h, -shiftX, shiftY, w, h);
    camera.updateProjectionMatrix();
    fit();
    const v = viewFor(STEPS[stepIdx]);
    if (!to) { cur.p.copy(v.p); cur.t.copy(v.t); } else { to = v; }
    dirty = true;
  }
  new ResizeObserver(resize).observe(stage);

  // ---------- 減少動態 ----------
  const reduceBox = root.querySelector('#t3-reduce');
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) reduceBox.checked = true;
  const reduced = () => reduceBox.checked;

  function goTo(i) {
    if (i === stepIdx) return;
    stepIdx = i;
    const v = viewFor(STEPS[i]);
    if (reduced()) { cur.p.copy(v.p); cur.t.copy(v.t); from = to = null; }
    else { from = { p: cur.p.clone(), t: cur.t.clone() }; to = v; t0 = performance.now(); }
    drawMini(); dirty = true;
  }

  // ---------- 標註（SVG 疊在畫面上） ----------
  const ann = root.querySelector('.t3x-ann');
  const NS = 'http://www.w3.org/2000/svg';
  const v3 = new THREE.Vector3();
  function screen(p) {
    v3.copy(p).project(camera);
    return { x: (v3.x + 1) / 2 * stage.clientWidth, y: (1 - v3.y) / 2 * stage.clientHeight, behind: v3.z > 1 };
  }
  function svgEl(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    parent.appendChild(e); return e;
  }
  function label(g, x, y, main, sub, anchor = 'middle') {
    const t = svgEl('text', { x, y, 'text-anchor': anchor, class: 't3x-lab' }, g);
    t.textContent = main;
    if (sub) { const s = svgEl('text', { x, y: y + 17, 'text-anchor': anchor, class: 't3x-lab sub' }, g); s.textContent = sub; }
  }
  function drawAnn() {
    ann.replaceChildren();
    const w = stage.clientWidth, h = stage.clientHeight;
    ann.setAttribute('viewBox', `0 0 ${w} ${h}`);
    if (to) return;                                   // 鏡頭移動中不畫，避免標註飄動
    const g = svgEl('g', { class: 'in' }, ann);
    const narrow = w < 640;
    for (const a of STEPS[stepIdx].ann) {
      if (a.ring) {
        const c = lonlat(...a.ring);
        const e = lonlat(a.ring[0] + a.r / 102.6, a.ring[1]);     // 北緯 22 度附近，經度 1 度約 102.6 公里
        const sc = screen(c), se = screen(e);
        const rad = Math.max(24, Math.hypot(se.x - sc.x, se.y - sc.y));
        svgEl('circle', { cx: sc.x, cy: sc.y, r: rad, class: 't3x-halo' }, g);
        svgEl('circle', { cx: sc.x, cy: sc.y, r: rad, class: 't3x-line' }, g);
        label(g, sc.x, sc.y - rad - 26, a.label, a.sub);
      }
      if (a.edge) {
        const P = PLACES[a.edge];
        const c = screen(new THREE.Vector3(0, 0, 0));
        const p = screen(lonlat(P.lon, P.lat));
        // 模型外的地點：從模型中心往那個方向畫到畫面邊緣
        let dx = p.x - c.x, dy = p.y - c.y;
        if (p.behind) { dx = -dx; dy = -dy; }
        const mx = narrow ? 24 : 70, my = narrow ? 125 : 60;
        const k = Math.min(
          dx > 0 ? (w - mx - c.x) / dx : dx < 0 ? (mx - c.x) / dx : Infinity,
          dy > 0 ? (h - my - c.y) / dy : dy < 0 ? (my - c.y) / dy : Infinity, 1);
        const ex = c.x + dx * k, ey = c.y + dy * k;
        const bx = c.x + dx * k * 0.6, by = c.y + dy * k * 0.6;
        const ang = Math.atan2(ey - by, ex - bx);
        const hx = s => ex - 11 * Math.cos(ang + s), hy = s => ey - 11 * Math.sin(ang + s);
        for (const cls of ['t3x-halo', 't3x-line']) {
          svgEl('line', { x1: bx, y1: by, x2: ex, y2: ey, class: cls }, g);
          svgEl('polyline', { points: `${hx(-0.5)},${hy(-0.5)} ${ex},${ey} ${hx(0.5)},${hy(0.5)}`, class: cls }, g);
        }
        // 手機上兩個箭頭很近：往左的字靠右對齊、往右的字靠左對齊，避免重疊
        const anchor = narrow ? (dx < 0 ? 'end' : 'start') : ex < w * 0.25 ? 'start' : ex > w * 0.75 ? 'end' : 'middle';
        const ly = ey < h / 2 ? ey + 26 : ey - 30;
        label(g, ex, ly, P.label, `${P.sub}｜方向示意`, anchor);
      }
    }
  }

  // ---------- 小地圖：全台灣 ----------
  const mini = root.querySelector('.t3x-mini svg');
  const G = window.TW_GEO;
  // geo.js 的平面座標 ↔ 經緯度：用高雄、臺東、臺北、嘉義車站的位置做線性換算（只供小地圖示意）
  const geoX = lon => 167.5 + (lon - 120.3025) * 159.9;
  const geoY = lat => 467.4 - (lat - 22.6394) * 174.5;
  const md = {};
  if (G && mini) {
    const [x0, y0, x1, y1] = G.bbox;
    mini.setAttribute('viewBox', `${x0 - 10} ${y0 - 10} ${x1 - x0 + 20} ${y1 - y0 + 20}`);
    for (const [name, c] of Object.entries(G.counties)) {
      if (name === '連江縣' || name === '金門縣') continue;
      svgEl('path', { d: c.d, class: name === '屏東縣' ? 'mc hl' : 'mc' }, mini);
    }
    md.cone = svgEl('path', { class: 'mcone' }, mini);
    for (const [k, P] of Object.entries(PLACES)) md[k] = svgEl('circle', { cx: geoX(P.lon), cy: geoY(P.lat), r: 8, class: 'mplace' }, mini);
    const bb = meta.bbox_wgs84;
    md.cx = geoX((bb.west + bb.east) / 2); md.cy = geoY((bb.south + bb.north) / 2);
    md.here = svgEl('circle', { cx: md.cx, cy: md.cy, r: 10, class: 'mhere' }, mini);
  }
  function drawMini() {
    if (!md.here) return;
    const s = STEPS[stepIdx];
    for (const k of Object.keys(PLACES)) md[k].classList.toggle('on', (s.mini || []).includes(k));
    // 扇形：相機看過去的方向（az=0 往北看，順時針為正）
    const a = THREE.MathUtils.degToRad(s.az), half = 0.42, L = 130;
    const pt = ang => `${md.cx - Math.sin(ang) * L},${md.cy - Math.cos(ang) * L}`;
    md.cone.setAttribute('d', `M${md.cx},${md.cy} L${pt(a + half)} A${L},${L} 0 0 1 ${pt(a - half)} Z`);
  }

  // ---------- 捲動 ----------
  const steps = [...root.querySelectorAll('.t3x-step')];
  const io = new IntersectionObserver(es => {
    for (const e of es) if (e.isIntersecting) {
      const i = Math.min(+e.target.dataset.step, STEPS.length - 1);
      steps.forEach(s => s.classList.toggle('on', s === e.target));
      goTo(i);
    }
  }, { rootMargin: '-45% 0px -45% 0px' });
  steps.forEach(s => io.observe(s));
  reduceBox.addEventListener('change', () => {
    if (reduced() && to) { cur.p.copy(to.p); cur.t.copy(to.t); from = to = null; }
    dirty = true;
  });

  // ---------- 繪製 ----------
  let visible = false;
  new IntersectionObserver(es => { visible = es[0].isIntersecting; dirty = true; }, { threshold: 0 }).observe(stage);
  resize(); drawMini();
  const ease = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  (function loop(now) {
    requestAnimationFrame(loop);
    if (!visible) return;
    if (to) {
      const k = Math.min(1, (now - t0) / CONFIG.flyMs), e = ease(k);
      cur.p.lerpVectors(from.p, to.p, e); cur.t.lerpVectors(from.t, to.t, e);
      if (k === 1) from = to = null;
      dirty = true;
    }
    if (!dirty) return;
    camera.position.copy(cur.p); camera.lookAt(cur.t);
    renderer.render(scene, camera);
    drawAnn();
    dirty = !!to;
  })(performance.now());

  const cap = root.querySelector('.t3x-cap');
  if (cap) cap.textContent = `地形：內政部地政司 20 公尺網格數值地形模型（2025 年版），以 ${STEP} 公尺平均；高度放大 ${CONFIG.exaggeration} 倍。` +
    '模型外地點的箭頭只表示方向；地點為鄉鎮層級的概略位置，待查證。';
}

// WGS84 → TWD97 TM2（EPSG:3826）→ 網格列、欄
function makeProjector(meta) {
  const a = 6378137, f = 1 / 298.257222101, k0 = 0.9999, lon0 = 121 * Math.PI / 180, dx = 250000;
  const e2 = f * (2 - f), ep2 = e2 / (1 - e2);
  const [x0, y1] = meta.origin_top_left, S = meta.step_m;
  return (lon, lat) => {
    const φ = lat * Math.PI / 180, λ = lon * Math.PI / 180;
    const N = a / Math.sqrt(1 - e2 * Math.sin(φ) ** 2), T = Math.tan(φ) ** 2, C = ep2 * Math.cos(φ) ** 2;
    const A = (λ - lon0) * Math.cos(φ);
    const M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * φ
      - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * Math.sin(2 * φ)
      + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * Math.sin(4 * φ)
      - (35 * e2 ** 3 / 3072) * Math.sin(6 * φ));
    const x = dx + k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120);
    const y = k0 * (M + N * Math.tan(φ) * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24
      + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720));
    return { c: (x - x0) / S, r: (y1 - y) / S };
  };
}
