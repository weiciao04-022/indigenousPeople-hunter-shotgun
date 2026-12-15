/* 獵槍捲動段落共用程式：滾動式影片＋3D 模型（邊裝彈邊螺旋靠近旋轉）＋部位標籤與真槍照片＋模擬射擊
   cfg 由各段落提供，見 index.html 底部的設定。 */
import * as THREE from 'three';

const cl = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const seg = (p, a, b) => cl((p - a) / (b - a));
const ease = x => x < .5 ? 2*x*x : 1 - (-2*x + 2) ** 2 / 2;
const lerp = (a, b, t) => a + (b - a) * t;

function blobTexture(inner, outer){
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, inner); gr.addColorStop(1, outer); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export function setupGunSection(cfg){
  const { sec, canvas: cv } = cfg;
  const tags = [...sec.querySelectorAll('[data-tag]')], photos = [...sec.querySelectorAll('[data-photo]')];

  const renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true });
  renderer.setClearColor(0x060505, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = cfg.exposure ?? 1.15;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, .01, 20);
  scene.add(new THREE.HemisphereLight(0xfff4e6, 0x2a2420, cfg.hemi ?? 1.3));
  const key = new THREE.DirectionalLight(0xffffff, 2.6); key.position.set(1.5, 2, 2.5); scene.add(key);
  const rim = new THREE.DirectionalLight(0xbcd0ff, 1.4); rim.position.set(-2, 1, -2); scene.add(rim);
  if (cfg.environment){ scene.environment = cfg.environment(renderer); scene.environmentIntensity = cfg.envIntensity ?? .6; }

  const pivot = new THREE.Group(); scene.add(pivot);
  const flash = new THREE.Sprite(new THREE.SpriteMaterial({ map: blobTexture('rgba(255,240,190,1)', 'rgba(255,140,40,0)'), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  const flashLight = new THREE.PointLight(0xffb060, 0, 1.5);
  const smokeMap = blobTexture('rgba(200,200,200,.55)', 'rgba(200,200,200,0)');
  const smoke = Array.from({ length: 10 }, (_, i) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: smokeMap, transparent: true, depthWrite: false, opacity: 0 }));
    s.userData = { dx: .04 + i * .05, dy: (i % 3) * .02, d: i * .025 }; return s;
  });
  scene.add(flash, flashLight, ...smoke);

  let model = null;
  Promise.resolve(cfg.load()).then(m => {
    model = m;
    const box = new THREE.Box3().setFromObject(m.root), c = box.getCenter(new THREE.Vector3());
    m.root.position.sub(c);
    pivot.add(m.root);
    resize(); update();
  });

  function resize(){
    const w = cv.clientWidth, h = cv.clientHeight;
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w < h ? 46 : 30;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(() => { resize(); update(); }).observe(cv);

  const center = obj => new THREE.Box3().setFromObject(obj).getCenter(new THREE.Vector3());

  function draw3d(p){
    const g = seg(p, ...cfg.gun), f = seg(p, ...cfg.fire);
    model.animate(g);
    pivot.position.set(0, 0, 0); pivot.rotation.z = 0;
    pivot.updateMatrixWorld(true);

    // 鏡頭：繞槍一圈，半徑越來越小，焦點移到 cfg.focus 指定的部位
    const e = ease(g), focus = center(model.focus);
    const r = lerp(cfg.r0 ?? 1.65, cfg.r1 ?? .32, e);
    const th = -Math.PI / 2 + e * Math.PI * 2;
    const target = new THREE.Vector3().lerpVectors(new THREE.Vector3(), focus, e);
    const camPos = new THREE.Vector3(target.x + Math.cos(th) * r, target.y + lerp(.32, .07, e), target.z - Math.sin(th) * r);
    // 特寫：在 cfg.closeup.g 的區間把鏡頭拉到指定部位旁（例如裝彈時的彈膛）
    if (cfg.closeup && model.closeupPos){
      const [a, b, c, d] = cfg.closeup.g;
      const w = ease(Math.min(seg(g, a, b), 1 - seg(g, c, d)));
      if (w > 0){
        const ct = model.closeupPos(), o = cfg.closeup.offset;
        target.lerp(ct, w);
        camPos.lerp(new THREE.Vector3(ct.x + o[0], ct.y + o[1], ct.z + o[2]), w);
      }
    }

    // 模擬射擊（只做外觀：後座、槍口閃光、煙）
    const back = ease(seg(f, 0, .35));
    if (f > 0){
      const portrait = cv.clientWidth < cv.clientHeight;
      camPos.lerp(new THREE.Vector3(.02, .2, portrait ? 2.8 : 1.95), back);
      target.lerp(new THREE.Vector3(.04, 0, 0), back);
    }
    const shot = seg(f, .45, .5), after = seg(f, .5, 1);
    const kick = shot >= 1 ? Math.exp(-after * 9) : shot;
    pivot.position.set(-.035 * kick, 0, 0); pivot.rotation.z = .07 * kick;
    pivot.updateMatrixWorld(true);
    const m = model.muzzle();
    const fl = f > .45 ? Math.max(0, 1 - (f - .45) / .08) : 0;
    flash.position.copy(m); flash.scale.setScalar(.08 + fl * .34); flash.material.opacity = fl;
    flashLight.position.copy(m); flashLight.intensity = fl * 6;
    smoke.forEach(s => {
      const k = cl((f - .47 - s.userData.d) / .45);
      s.position.set(m.x + s.userData.dx * (.3 + k), m.y + s.userData.dy + k * .08, m.z);
      s.scale.setScalar(.05 + k * .3);
      s.material.opacity = k > 0 ? .55 * (1 - k) : 0;
    });

    // 靠近時把槍推向一側，留位置給真槍照片
    const w = cv.clientWidth, h = cv.clientHeight, room = e * (1 - back);
    if (w >= h) camera.setViewOffset(w, h, w * .22 * room, 0, w, h);
    else camera.setViewOffset(w, h, 0, h * .14 * room, w, h);
    camera.position.copy(camPos); camera.lookAt(target);
    renderer.render(scene, camera);

    // 部位標籤與真槍照片
    const show = f > 0 ? null : Object.keys(cfg.parts).find(k => g >= cfg.parts[k][0] && g < cfg.parts[k][1]);
    tags.forEach(t => {
      const on = t.dataset.tag === show;
      t.classList.toggle('on', on);
      if (on){
        const v = model.partPos(t.dataset.tag).project(camera);
        t.style.transform = `translate(${(v.x * .5 + .5) * w}px, ${(-v.y * .5 + .5) * h}px)`;
      }
    });
    photos.forEach(ph => ph.classList.toggle('on', ph.dataset.photo === show));
  }

  function scrub(video, t){
    if (!video.duration) return;
    const target = cl(t) * (video.duration - .05);
    if (Math.abs(video.currentTime - target) > 1 / 60) video.currentTime = target;
  }

  let req = false;
  function update(){
    req = false;
    const r = sec.getBoundingClientRect();
    if (r.bottom < -innerHeight || r.top > innerHeight * 2) return;
    const p = cl(-r.top / Math.max(1, sec.offsetHeight - innerHeight));
    cfg.videos.forEach(v => scrub(v.el, seg(p, ...v.range)));
    // 圖層淡入淡出：[開始淡入, 淡入完成, 開始淡出, 淡出完成]
    cfg.layers.forEach(([el, a, b, c, d]) => {
      const o = (a === b ? (p >= a ? 1 : 0) : seg(p, a, b)) * (1 - (c === d ? (p >= c ? 1 : 0) : seg(p, c, d)));
      el.style.opacity = String(o);
    });
    cfg.cards.forEach(([el, a, b]) => {
      const q = seg(p, a, b);
      el.style.setProperty('--fb-y', `${85 - q * 180}vh`);
      el.style.setProperty('--fb-o', String(Math.min(1, q / .08, (1 - q) / .08)));
    });
    if (model && cv.style.opacity !== '0') draw3d(p);
    else { tags.forEach(t => t.classList.remove('on')); photos.forEach(ph => ph.classList.remove('on')); }
  }
  const ask = () => { if (!req){ req = true; requestAnimationFrame(update); } };
  addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask);
  cfg.videos.forEach(v => v.el.addEventListener('loadedmetadata', ask));
  update();
}
