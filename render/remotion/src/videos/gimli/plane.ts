// Our own procedural twin-jet airliner (767-class proportions, generic livery: white body, grey belly, red cheatline and
// tail, no logos or text). Plane-local metres: nose +z, fuselage axis at y = 0, wing root at z ~ 0, wheels at y = -GH.
// Dynamic parts: fan rotors (+ a blur disc when spinning fast), gear, escape slides.
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { lam, quad, V } from "./build";
import { ctex } from "./paint";
import { ENG, GH, V3 } from "./story";

const R = 2.5; // fuselage radius
const Z0 = -24, Z1 = 24.5;
/** fuselage radius along z (tail cone, constant cabin, nose taper) */
const rAt = (z: number) => {
  if (z < -21) return 0.45 + (R * 0.62 - 0.45) * ((z + 24) / 3);
  if (z < -12) return R * 0.62 + R * 0.38 * Math.sin(((z + 21) / 9) * Math.PI / 2);
  if (z < 18.5) return R;
  const u = (z - 18.5) / (Z1 - 18.5);
  return R * Math.sqrt(Math.max(0, 1 - u ** 2.2));
};
/** tail cone sweeps up: axis offset (y) along z */
const yAt = (z: number) => (z < -12 ? 1.1 * ((-12 - z) / 12) ** 1.4 : 0);

export const WIN_PHI = THREE.MathUtils.degToRad(107.5);
export const WIN_X = Math.sin(WIN_PHI) * R + 0.015;
export const WIN_Y = -Math.cos(WIN_PHI) * R;
export const WIN_Z = Array.from({ length: 31 }, (_, i) => -14 + i); // passenger windows, 1 m pitch

const fuseTex = () => ctex("fuselage", 1024, 2048, (g) => {
  const W = 1024, H = 2048, zy = (z: number) => (1 - (z - Z0) / (Z1 - Z0)) * H, ux = (phi: number) => (phi / (Math.PI * 2)) * W;
  g.fillStyle = "#f3f1ea"; g.fillRect(0, 0, W, H);
  // grey belly (phi 0 = bottom)
  g.fillStyle = "#c3c7cf"; g.fillRect(0, 0, ux(0.95), H); g.fillRect(ux(Math.PI * 2 - 0.95), 0, W, H);
  // red cheatline under the windows, both sides
  for (const s of [1, -1]) {
    const c = s > 0 ? WIN_PHI : Math.PI * 2 - WIN_PHI, a = ux(c - s * 0.2), b = ux(c - s * 0.13);
    g.fillStyle = "#c8322f"; g.fillRect(Math.min(a, b), zy(19.5), Math.abs(b - a), zy(-17) - zy(19.5));
    // windows
    for (const z of WIN_Z) {
      const x = ux(c), y = zy(z);
      g.fillStyle = "#2b3140"; g.beginPath(); g.ellipse(x, y, 13, 9, 0, 0, 7); g.fill();
      g.fillStyle = "rgba(150,190,235,.35)"; g.beginPath(); g.ellipse(x - 3, y - 2, 6, 4, 0, 0, 7); g.fill();
    }
    // doors (front, over-wing, rear) as dark outlines
    for (const z of [17.2, 1.8, -13.8]) {
      g.strokeStyle = "rgba(40,40,50,.45)"; g.lineWidth = 2;
      g.strokeRect(ux(c) - 30, zy(z + 0.55), 60, zy(z - 0.55) - zy(z + 0.55));
    }
  }
  // cockpit windscreen band (upper front)
  g.fillStyle = "#232836";
  for (const [p0, p1] of [[2.05, 2.6], [2.66, 3.62], [3.68, 4.23]] as const) {
    g.beginPath(); g.moveTo(ux(p0), zy(22.6)); g.lineTo(ux(p1), zy(22.6)); g.lineTo(ux(p1 - 0.05), zy(21.6)); g.lineTo(ux(p0 + 0.05), zy(21.6)); g.closePath(); g.fill();
  }
  // panel seams
  g.strokeStyle = "rgba(60,60,70,.18)"; g.lineWidth = 2;
  for (let z = -18; z < 20; z += 3) { g.beginPath(); g.moveTo(0, zy(z)); g.lineTo(W, zy(z)); g.stroke(); }
});
const tailTex = () => ctex("tailRed", 512, 512, (g) => {
  g.fillStyle = "#c8322f"; g.fillRect(0, 0, 512, 512);
  g.fillStyle = "rgba(255,255,255,.08)"; g.fillRect(0, 0, 512, 60);
});
const fanTex = () => ctex("fanBlur", 256, 256, (g) => {
  const gr = g.createRadialGradient(128, 128, 20, 128, 128, 128);
  gr.addColorStop(0, "rgba(70,74,84,.95)"); gr.addColorStop(0.8, "rgba(90,95,106,.85)"); gr.addColorStop(1, "rgba(90,95,106,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  g.strokeStyle = "rgba(220,225,235,.25)"; g.lineWidth = 6;
  for (let k = 0; k < 3; k++) { g.beginPath(); g.arc(128, 128, 50 + 25 * k, 0.3 * k, 0.3 * k + 2.2); g.stroke(); }
});

/** closed slab between a bottom quad (4 corners) and a top quad (same order): flat-normal faces */
const slab = (b: THREE.Vector3[], t: THREE.Vector3[]) => {
  const f = [quad(t[0], t[1], t[2], t[3]), quad(b[3], b[2], b[1], b[0])];
  for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; f.push(quad(b[i], b[j], t[j], t[i])); }
  return mergeGeometries(f, false);
};
/** a tapered lifting surface: root (x0, LE z, TE z, thickness) to tip, at height y, dihedral dy over the span */
const surface = (x0: number, x1: number, rootLE: number, rootTE: number, tipLE: number, tipTE: number, y: number, dy: number, th0: number, th1: number) => {
  const b = [V(x0, y - th0 / 2, rootLE), V(x0, y - th0 / 2, rootTE), V(x1, y + dy - th1 / 2, tipTE), V(x1, y + dy - th1 / 2, tipLE)];
  const t = [V(x0, y + th0 / 2, rootLE), V(x1, y + dy + th1 / 2, tipLE), V(x1, y + dy + th1 / 2, tipTE), V(x0, y + th0 / 2, rootTE)];
  // reorder the top so both rings run the same way round
  return slab(b, [t[0], t[3], t[2], t[1]]);
};
const mirrorX = (g: THREE.BufferGeometry) => {
  const m = g.clone().applyMatrix4(new THREE.Matrix4().makeScale(-1, 1, 1));
  const p = m.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < p.count; i += 3) { const x = p.getX(i + 1), y = p.getY(i + 1), z = p.getZ(i + 1); p.setXYZ(i + 1, p.getX(i + 2), p.getY(i + 2), p.getZ(i + 2)); p.setXYZ(i + 2, x, y, z); }
  m.computeVertexNormals();
  return m;
};

export type Jet = {
  g: THREE.Group; fans: THREE.Group[]; blurs: THREE.Mesh[]; gearMain: THREE.Group; gearNose: THREE.Group; slides: THREE.Mesh[];
};

export const makeJet = (): Jet => {
  const g = new THREE.Group();
  const body = lam("fuselage", () => ({ map: fuseTex() }));
  const white = lam("jetWhite", () => ({ color: "#f1efe8" }));
  const grey = lam("jetGrey", () => ({ color: "#c5c8cf" }));
  const dark = lam("jetDark", () => ({ color: "#33363e" }));
  const red = new THREE.MeshLambertMaterial({ map: tailTex() }); // plain Lambert: stays red in golden light (two-tone shade turned it violet)
  const tyre = lam("tyreJet", () => ({ color: "#26252a" }));
  const yellow = new THREE.MeshLambertMaterial({ color: "#f2c230", emissive: "#5a3a00" });

  // fuselage: lathe along z (profile from tail to nose, ~0.5 m steps so v follows z)
  const pts: THREE.Vector2[] = [];
  for (let z = Z0; z <= Z1 + 1e-6; z += 0.5) pts.push(new THREE.Vector2(Math.max(0.001, rAt(z)), z));
  const lathe = new THREE.LatheGeometry(pts, 48);
  lathe.rotateX(Math.PI / 2);
  const pos = lathe.attributes.position as THREE.BufferAttribute;
  for (let i = 0; i < pos.count; i++) pos.setY(i, pos.getY(i) + yAt(pos.getZ(i)));
  lathe.computeVertexNormals();
  const fus = new THREE.Mesh(lathe, body);
  g.add(fus);

  const parts: [THREE.BufferGeometry, THREE.Material][] = [];
  // wings (low, swept, dihedral) + wing-root fairing
  const wing = surface(1.8, 23.9, 6.6, -3.6, -6.5, -8.7, -1.75, 2.0, 0.75, 0.22);
  parts.push([wing, white], [mirrorX(wing), white]);
  parts.push([new THREE.BoxGeometry(4.2, 1.1, 11).translate(0, -2.0, 1.4), grey]);
  // horizontal tail
  const ht = surface(0.8, 9.2, -17.2, -22.6, -21.6, -24.0, 0.9, 0.7, 0.4, 0.15);
  parts.push([ht, white], [mirrorX(ht), white]);
  // fin (red), drawn as a slab in the y-z plane
  {
    const x = 0.22, b = [V(-x, 1.6, -15.2), V(-x, 1.6, -23.6), V(-x, 11.0, -24.4), V(-x, 11.0, -21.0)];
    const t = b.map((v) => V(x, v.y, v.z));
    parts.push([slab(b, [t[0], t[3], t[2], t[1]]), red]);
  }
  // engines: nacelle (front wider), dark inlet ring, exhaust cone, pylon
  const fans: THREE.Group[] = [], blurs: THREE.Mesh[] = [];
  for (const s of [1, -1]) {
    const [ex, ey, ez] = [s * ENG[0], ENG[1], ENG[2]];
    const nac = new THREE.CylinderGeometry(1.42, 1.18, 4.8, 28, 1, true).rotateX(Math.PI / 2).translate(ex, ey, ez - 2.2);
    parts.push([nac, grey]);
    parts.push([new THREE.TorusGeometry(1.36, 0.13, 10, 32).translate(ex, ey, ez + 0.18), grey]);
    parts.push([new THREE.CylinderGeometry(1.3, 1.3, 0.5, 28, 1, true).rotateX(Math.PI / 2).translate(ex, ey, ez - 0.1), dark]);
    parts.push([new THREE.ConeGeometry(0.7, 1.6, 20).rotateX(-Math.PI / 2).translate(ex, ey, ez - 5.3), dark]);
    parts.push([new THREE.BoxGeometry(0.45, 1.4, 4.6).translate(ex, ey + 1.35, ez - 2.75), grey]);
    // rotor: dark disc + 18 blades + spinner, turning about z
    const rot = new THREE.Group();
    rot.position.set(ex, ey, ez - 0.05);
    const rb = new THREE.Mesh(new THREE.CircleGeometry(1.28, 32), dark);
    rot.add(rb);
    const blade = new THREE.BoxGeometry(0.16, 1.05, 0.05).translate(0, 0.72, 0.06);
    const bl: THREE.BufferGeometry[] = [];
    for (let k = 0; k < 18; k++) bl.push(blade.clone().rotateY(0.35).rotateZ((k / 18) * Math.PI * 2));
    rot.add(new THREE.Mesh(mergeGeometries(bl, false), lam("fanBlade", () => ({ color: "#8e939d" }))));
    const sp = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.75, 20).rotateX(Math.PI / 2).translate(0, 0, 0.3), white);
    rot.add(sp);
    g.add(rot); fans.push(rot);
    const blur = new THREE.Mesh(new THREE.CircleGeometry(1.3, 32), new THREE.MeshBasicMaterial({ map: fanTex(), transparent: true, depthWrite: false, opacity: 0 }));
    blur.position.set(ex, ey, ez + 0.12);
    g.add(blur); blurs.push(blur);
  }
  // gear (down)
  const gearMain = new THREE.Group(), gearNose = new THREE.Group();
  const leg = (x: number, z: number, y0: number, y1: number, r: number) => new THREE.CylinderGeometry(r, r, y0 - y1, 10).translate(x, (y0 + y1) / 2, z);
  const wheel = (x: number, y: number, z: number, r: number) => new THREE.CylinderGeometry(r, r, 0.42, 20).rotateZ(Math.PI / 2).translate(x, y, z);
  const gm: THREE.BufferGeometry[] = [], gw: THREE.BufferGeometry[] = [];
  for (const s of [1, -1]) {
    gm.push(leg(s * 4.7, -0.4, -1.9, -4.45, 0.17));
    gm.push(new THREE.BoxGeometry(0.3, 0.22, 2.6).translate(s * 4.7, -4.45, -0.4));
    for (const dz of [-1.0, 1.0]) for (const dx of [-0.36, 0.36]) gw.push(wheel(s * 4.7 + dx, -GH + 0.6, -0.4 + dz, 0.6));
  }
  gearMain.add(new THREE.Mesh(mergeGeometries(gm, false), grey), new THREE.Mesh(mergeGeometries(gw, false), tyre));
  gearNose.add(new THREE.Mesh(leg(0, 19.6, -2.0, -4.55, 0.13), grey),
    new THREE.Mesh(mergeGeometries([wheel(-0.3, -GH + 0.5, 19.6, 0.5), wheel(0.3, -GH + 0.5, 19.6, 0.5)], false), tyre));
  g.add(gearMain, gearNose);
  // escape slides at the front doors (scaled along their length while inflating)
  const slides: THREE.Mesh[] = [];
  for (const s of [1, -1]) {
    const geo = new THREE.BoxGeometry(1.7, 0.35, 1).translate(0, 0, 0.5); // length along +z from the door sill
    const m = new THREE.Mesh(geo, yellow);
    m.position.set(s * 2.45, -0.55, 17.2);
    m.rotation.order = "YXZ"; m.rotation.set(0.5, s * Math.PI / 2, 0);
    m.visible = false;
    g.add(m); slides.push(m);
  }
  for (const [geo, m] of parts) { const mesh = new THREE.Mesh(geo, m); mesh.castShadow = true; mesh.receiveShadow = true; g.add(mesh); }
  g.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh && m !== (blurs[0] as any) && m !== (blurs[1] as any)) { m.castShadow = true; m.receiveShadow = true; } });
  for (const b of blurs) { b.castShadow = false; b.receiveShadow = false; }
  return { g, fans, blurs, gearMain, gearNose, slides };
};

/** fan rotation angle (rad) at frame f for a fan-speed function, integrated from frame f0 */
export const fanAngle = (speed: (f: number) => number, f0: number, f: number) => {
  let a = 0;
  for (let k = f0; k < f; k++) a += 0.95 * speed(k);
  return a;
};

export type JetPose = { p: V3; pitch?: number; roll?: number; yaw?: number; gear: boolean; nose?: boolean; fan: [number, number]; spin: [number, number]; slides?: number };
export const poseJet = (j: Jet, s: JetPose) => {
  j.g.position.set(...s.p);
  j.g.rotation.order = "YXZ";
  j.g.rotation.set(-(s.pitch ?? 0), s.yaw ?? 0, s.roll ?? 0);
  j.gearMain.visible = s.gear; j.gearNose.visible = s.gear && (s.nose ?? true);
  for (let i = 0; i < 2; i++) {
    j.fans[i].rotation.z = s.spin[i] * (i ? -1 : 1);
    (j.blurs[i].material as THREE.MeshBasicMaterial).opacity = Math.min(0.85, Math.max(0, (s.fan[i] - 0.25) / 0.5));
  }
  const k = s.slides ?? 0;
  for (const m of j.slides) { m.visible = k > 0.02; m.scale.set(1, 1, Math.max(0.05, 4.9 * k)); }
};
