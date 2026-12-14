/* 舊式自製獵槍（Malivan，槍號 6095）外觀示意模型
   輪廓與比例依 DSC03668 正側面照片描出，槍托貼圖是同一張照片經透視校正後的實拍木紋與刻紋。
   全長約 1 公尺為推估值。只做外觀，不做任何內部擊發機構。
   以公分、照片方向（槍口在左、+X 朝槍托）繪製，最後翻成 +X 朝槍口並縮成公尺。 */
import * as THREE from 'three';

const TEX = 'models/oldgun/';
// 照片座標的槍管軸線略斜，用小幅剪切校正成水平
const K = .022;
const P = (x, y) => new THREE.Vector2(x, y + K * x);

// 槍托側面輪廓（照片描點，單位公分；蛇形上緣與握把之間是開放的缺口）
const OUTLINE = [
  [18.2,-1.9],[25,-2.0],[35,-2.1],[45,-2.3],[55,-2.5],[62,-2.7],[66,-2.9],[68,-3.4],[70,-5.0],
  [72,-6.4],[76,-8.1],[80,-9.8],[84,-11.6],[88,-13.3],[92,-14.9],[95,-16.1],[96.6,-16.4],[97.0,-15.6],
  [97.0,-11.4],[96.5,-10.6],[95,-10.0],[90,-9.8],[85,-9.8],[82,-9.6],[80.5,-9.0],[78.6,-8.4],[79.0,-7.8],
  [80.5,-7.6],[84,-7.3],[92,-7.3],[99.4,-7.3],[100.1,-7.7],[100.3,-9],[100.3,-15],[100.3,-20.6],[99.7,-21.4],
  [98,-21.2],[96,-20.3],[92,-18.6],[88,-17.0],[84,-15.3],[80,-13.5],[76,-11.8],[72,-10.1],[70,-9.2],
  [68,-8.3],[66,-7.8],[62,-6.9],[58,-6.5],[55,-6.1],[50,-5.4],[45,-4.9],[40,-4.8],[35,-4.6],
  [30,-4.0],[25,-3.5],[21,-3.0],[19,-2.7],[18.3,-2.3]
];

const load = url => {
  const t = new THREE.TextureLoader().load(url);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return t;
};

export function buildOldGun(){
  const gun = new THREE.Group(), nodes = {};
  const inner = new THREE.Group(); gun.add(inner);
  inner.scale.set(-.01, .01, .01);                  // 翻成 +X 朝槍口、單位公尺
  const DS = THREE.DoubleSide;                       // 翻轉後面向相反，材質一律雙面

  const blued = new THREE.MeshStandardMaterial({ color: 0x17181b, metalness: .9, roughness: .38, side: DS });
  const steel = new THREE.MeshStandardMaterial({ color: 0xb9bcc0, metalness: 1, roughness: .32, side: DS });
  const rubber = new THREE.MeshStandardMaterial({ color: 0x101010, metalness: 0, roughness: .7, side: DS });
  const leather = new THREE.MeshStandardMaterial({ color: 0x4a3326, metalness: 0, roughness: .8, side: DS });
  const brass = new THREE.MeshStandardMaterial({ color: 0xc9a457, metalness: 1, roughness: .28, side: DS });
  const lead = new THREE.MeshStandardMaterial({ color: 0x8a8d90, metalness: .6, roughness: .5, side: DS });
  const woodSide = new THREE.MeshStandardMaterial({ color: 0x6b3518, roughness: .6, side: DS });

  // ---- 槍托：照片輪廓擠出，貼實拍刻紋 ----
  const shape = new THREE.Shape(OUTLINE.map(([x, y]) => P(x, y)));
  const D = 3.2;
  const geo = new THREE.ExtrudeGeometry(shape, { depth: D, bevelEnabled: true, bevelThickness: .55, bevelSize: .45, bevelSegments: 4, curveSegments: 8 });
  geo.translate(0, 0, -D / 2);
  const pos = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++){                 // 照片範圍 X 17–103、Y -24–3（公分）
    const x = pos.getX(i), y = pos.getY(i) - K * x;
    uv.setXY(i, (103 - x) / 86, (y + 24) / 27);
  }
  // 側邊（群組 1）改用沿著輪廓的長度當 U
  const g1 = geo.groups.find(g => g.materialIndex === 1);
  if (g1){
    const idx = geo.index ? geo.index.array : null;
    for (let j = g1.start; j < g1.start + g1.count; j++){
      const i = idx ? idx[j] : j;
      uv.setXY(i, (pos.getX(i) + pos.getY(i)) / 25, (pos.getZ(i) + D) / 6);
    }
  }
  uv.needsUpdate = true;
  geo.computeVertexNormals();
  const woodFace = new THREE.MeshStandardMaterial({ map: load(TEX + 'stock.jpg'), roughness: .68, metalness: 0, side: DS });
  const sideTex = load(TEX + 'side.jpg'); sideTex.wrapS = sideTex.wrapT = THREE.RepeatWrapping;
  const woodEdge = new THREE.MeshStandardMaterial({ map: sideTex, color: 0xb08070, roughness: .7, metalness: 0, side: DS });
  // ExtrudeGeometry：群組 0 是正反兩面、群組 1 是側邊與倒角；側邊改用木紋條貼圖，避免拉出照片背景
  const stock = new THREE.Mesh(geo, [woodFace, woodEdge]);
  inner.add(stock); nodes.stock = stock;

  const padShape = new THREE.Shape([P(100.4,-7.2), P(101.3,-7.4), P(101.4,-20.6), P(100.4,-20.9)]);
  const pad = new THREE.Mesh(new THREE.ExtrudeGeometry(padShape, { depth: 3.6, bevelEnabled: false }), rubber);
  pad.position.z = -1.8; inner.add(pad);

  // ---- 名牌：掛在後桿伸出的木銷上，一面 6095、一面 Malivan ----
  const plate = new THREE.Group();
  const pc = P(93.2, -13.0); plate.position.set(pc.x, pc.y, 0); plate.rotation.z = .25 + K;
  inner.add(plate); nodes.nameplate = plate;
  const ell = new THREE.Shape(); ell.absellipse(0, 0, 3.2, 1.75, 0, Math.PI * 2);
  const plateSide = new THREE.Mesh(new THREE.ExtrudeGeometry(ell, { depth: 1.1, bevelEnabled: true, bevelThickness: .15, bevelSize: .15, bevelSegments: 2 }), woodSide);
  plateSide.position.z = -.55; plate.add(plateSide);
  const face = (img, z, flipU) => {
    const g = new THREE.ShapeGeometry(ell, 32), a = g.attributes.position, u = g.attributes.uv;
    for (let i = 0; i < a.count; i++) u.setXY(i, (flipU ? -a.getX(i) : a.getX(i)) / 6.4 + .5, a.getY(i) / 3.5 + .5);
    const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ map: load(TEX + img), roughness: .6, side: DS }));
    m.position.z = z; return m;
  };
  // 整體 X 會翻轉：+Z 面從正面看是鏡像，所以 6095 那面把 U 反過來
  plate.add(face('plate-6095.jpg', .72, true), face('plate-malivan.jpg', -.72, false));
  const pinP = P(96.9, -13.4);
  const pin = new THREE.Mesh(new THREE.CylinderGeometry(.35, .35, 2.4, 12), new THREE.MeshStandardMaterial({ color: 0xe8d9a8, roughness: .6, side: DS }));
  pin.rotation.z = Math.PI / 2; pin.position.set(pinP.x, pinP.y, 0); inner.add(pin);

  // ---- 槍管、機匣與下方細桿 ----
  const tube = (r, x0, x1, y, mat, seg = 32) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, x1 - x0, seg), mat);
    const a = P((x0 + x1) / 2, y);
    m.rotation.z = Math.PI / 2 + Math.atan(K); m.position.set(a.x, a.y, 0); inner.add(m); return m;
  };
  nodes.barrel = tube(.95, 0, 42.5, 0, blued);
  tube(1.12, 42, 68.8, -1.4, steel);
  tube(.55, 40.5, 42.5, -.5, steel, 20);
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(1.3, 1.3, 9, 32, 1, true, -Math.PI * .55, Math.PI * 1.1), rubber);
  const gp = P(51.5, -1.4); grip.rotation.z = Math.PI / 2 + Math.atan(K); grip.position.set(gp.x, gp.y, 0); inner.add(grip);
  tube(.34, 14, 52, -1.55, steel, 16);
  nodes.leather = tube(.6, 23, 28.5, -1.55, leather);
  for (let i = 0; i < 18; i++){
    const r = new THREE.Mesh(new THREE.TorusGeometry(.48, .09, 6, 18), steel);
    const c = P(15.3 + i * .27, -1.55); r.position.set(c.x, c.y, 0); r.rotation.y = Math.PI / 2 + .15; inner.add(r);
  }
  const fs = new THREE.Shape([P(.4,.8), P(5,.8), P(5,1.1), P(1.6,1.5), P(.9,2.1), P(.4,2.1)]);
  const fsm = new THREE.Mesh(new THREE.ExtrudeGeometry(fs, { depth: .7, bevelEnabled: false }), blued); fsm.position.z = -.35; inner.add(fsm);
  const rs = new THREE.Shape([P(38.4,.8), P(41.4,.8), P(41.4,2.4), P(40.6,2.4), P(40.6,1.6), P(38.4,1.4)]);
  const rsm = new THREE.Mesh(new THREE.ExtrudeGeometry(rs, { depth: 1.6, bevelEnabled: true, bevelThickness: .1, bevelSize: .1, bevelSegments: 1 }), blued); rsm.position.z = -.8; inner.add(rsm);
  const mz = new THREE.Object3D(); mz.position.set(-1, 0, 0); inner.add(mz); nodes.muzzle = mz;

  const slotP = P(64.5, -.25);
  const slot = new THREE.Mesh(new THREE.BoxGeometry(6, .3, 1.1), new THREE.MeshStandardMaterial({ color: 0x050505, roughness: 1, side: DS }));
  slot.position.set(slotP.x, slotP.y, 0); slot.rotation.z = Math.atan(K); inner.add(slot);

  // ---- 槍栓（裝喜得釘時往後拉）----
  const bolt = new THREE.Group(); bolt.rotation.z = Math.atan(K); inner.add(bolt); nodes.breech = bolt;
  const bb = new THREE.Mesh(new THREE.CylinderGeometry(.95, .95, 3.2, 28), blued); bb.rotation.z = Math.PI / 2; bolt.add(bb);
  const handle = new THREE.Group(); handle.position.set(.4, 0, 0); bolt.add(handle); nodes.handle = handle;
  const arm = new THREE.Mesh(new THREE.CylinderGeometry(.32, .32, 1.6, 12), blued); arm.rotation.x = Math.PI / 2; arm.position.z = 1.3; handle.add(arm);
  const knob = new THREE.Mesh(new THREE.CylinderGeometry(.62, .62, 1.3, 24), steel); knob.rotation.z = Math.PI / 2; knob.position.set(.2, 0, 2.2); handle.add(knob);
  const knobEnd = new THREE.Mesh(new THREE.CylinderGeometry(.45, .62, .3, 24), blued); knobEnd.rotation.z = Math.PI / 2; knobEnd.position.set(1, 0, 2.2); handle.add(knobEnd);

  // ---- 護弓板、護弓與扳機 ----
  const plateG = new THREE.Shape([P(56.4,-6.5), P(67.2,-7.4), P(67.4,-8.0), P(56.4,-7.2)]);
  const gplate = new THREE.Mesh(new THREE.ExtrudeGeometry(plateG, { depth: 1.8, bevelEnabled: true, bevelThickness: .1, bevelSize: .15, bevelSegments: 1 }), blued);
  gplate.position.z = -.9; inner.add(gplate);
  const v3 = ([x, y]) => { const q = P(x, y); return new THREE.Vector3(q.x, q.y, 0); };
  const curve = new THREE.CatmullRomCurve3([[66.4,-7.7],[67.2,-9.2],[65,-10.6],[61,-10.8],[58.3,-9.6],[57.6,-7.4]].map(v3));
  const guard = new THREE.Mesh(new THREE.TubeGeometry(curve, 48, .28, 10), blued); inner.add(guard); nodes.guard = guard;
  const tcurve = new THREE.QuadraticBezierCurve3(...[[62.6,-7.4],[62.2,-8.9],[63.6,-9.6]].map(v3));
  inner.add(new THREE.Mesh(new THREE.TubeGeometry(tcurve, 16, .22, 8), blued));
  [[36.5,-5.1],[88,-17.6]].forEach(([x, y]) => {
    const r = new THREE.Mesh(new THREE.TorusGeometry(.7, .12, 8, 20), steel); const q = P(x, y - .6); r.position.set(q.x, q.y, 0); r.rotation.y = Math.PI / 2; inner.add(r);
  });

  // ---- 彈丸與喜得釘 ----
  const pellet = new THREE.Mesh(new THREE.SphereGeometry(.72, 20, 14), lead); inner.add(pellet); nodes.pellet = pellet;
  const nail = new THREE.Group(); inner.add(nail); nodes.nail = nail;
  const caseM = new THREE.Mesh(new THREE.CylinderGeometry(.36, .38, 1.7, 20), brass); caseM.rotation.z = Math.PI / 2; nail.add(caseM);
  const tip = new THREE.Mesh(new THREE.ConeGeometry(.36, .5, 6), brass); tip.rotation.z = Math.PI / 2; tip.position.x = -1.1; nail.add(tip);
  const rim = new THREE.Mesh(new THREE.CylinderGeometry(.62, .62, .14, 24), steel); rim.rotation.z = Math.PI / 2; rim.position.x = .9; nail.add(rim);

  // 裝填動畫（0→1，只示意外觀）：塞彈丸 → 抬把手、拉槍栓 → 放入喜得釘 → 推回槍栓
  function setLoad(t){
    const k = (a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
    const p = k(0, .22);
    pellet.visible = p > 0 && p < 1;
    const pp = P(-8 + p * 10, 0); pellet.position.set(pp.x, pp.y, 0);
    handle.rotation.x = -1.2 * k(.24, .3) * (1 - k(.86, .92));
    const back = k(.3, .4) - k(.8, .86);
    const b0 = P(69.8 + back * 4.5, -1.4); bolt.position.set(b0.x, b0.y, 0);
    const n = k(.44, .72);
    nail.visible = t > .44 && t < .8;
    const np = P(80 - n * 12.6, -1.4 + (1 - n) * 3.5); nail.position.set(np.x, np.y, 0); nail.rotation.z = Math.atan(K) + (1 - n) * .5;
    return back;
  }
  setLoad(0);
  return { gun, nodes, setLoad };
}
