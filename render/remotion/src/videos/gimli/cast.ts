// Gimli cast as lit flat sprites in the 3D world (pool / Actor / Fx machinery from the bridge template) plus this
// short's own text-free effect cards (window faces, clipboard, fuel-tank gauge, thought bubble, aata sack, sparks).
// Cards, effects and blobs live on the NOINK layer so the world ink pass never outlines their quads.
import * as THREE from "three";
import { Pen, INK, bodyFront, bodySide, fxBurst, fxShadow, fxContact, fxGlow, fxPuff, Outfit, Expr, FrontOpts, SideOpts, SKINS, DESI, SCHOOLKID, shade, mix } from "./toon";
import {
  FPS, SHOTS, V3, FUELER, CHECKER, TANKCARD, PILOT_L, PILOT_R, SHOPKEEPER, KIDPOS, PODIUM, smooth, clamp01, fuelAt, jetAt, slidesAt,
  noseOnGround, noseZ, NOSE_DOWN, STOP, warnAt,
} from "./story";
import { WIN_PHI, WIN_Z } from "./plane";
/** window face cards lie on the hull (radius 2.5 + 3 cm), tilted with its normal */
const WIN_N: [number, number] = [Math.sin(WIN_PHI) * 2.64, -Math.cos(WIN_PHI) * 2.64];
const WIN_TILT = Math.asin(-Math.cos(WIN_PHI));
import { NOINK } from "./ink";
import { cardShade, blobMaterial, CARD_K } from "./cardshade";

// ---------------- canvas pool ----------------
type Entry = { cv: HTMLCanvasElement; tex: THREE.CanvasTexture; w: number; h: number };
export type Req = { key: string; w: number; h: number; k: number; draw: (p: Pen) => void; tex?: THREE.CanvasTexture };
const makeEntry = (w: number, h: number): Entry => {
  const cv = document.createElement("canvas");
  cv.width = w; cv.height = h;
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return { cv, tex, w, h };
};
export class Pool {
  private live = new Map<string, Entry>();
  private free: Entry[] = [];
  private reqs: Req[] = [];
  req(key: string, w: number, h: number, k: number, draw: (p: Pen) => void) {
    const r: Req = { key: `${w}x${h}|${key}`, w, h, k, draw };
    this.reqs.push(r);
    return r;
  }
  flush() {
    const want = new Map<string, Req[]>();
    for (const r of this.reqs) { const l = want.get(r.key); if (l) l.push(r); else want.set(r.key, [r]); }
    for (const [key, e] of this.live) if (!want.has(key)) { this.live.delete(key); this.free.push(e); }
    for (const [key, rs] of want) {
      let e = this.live.get(key);
      if (!e) {
        const r = rs[0], i = this.free.findIndex((x) => x.w === r.w && x.h === r.h);
        e = i >= 0 ? this.free.splice(i, 1)[0] : makeEntry(r.w, r.h);
        const g = e.cv.getContext("2d")!;
        g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, e.w, e.h); g.setTransform(r.k, 0, 0, r.k, 0, 0);
        r.draw(new Pen(g));
        e.tex.needsUpdate = true;
        this.live.set(key, e);
      }
      for (const r of rs) r.tex = e.tex;
    }
    this.reqs = [];
  }
}

// ---------------- sprite meshes ----------------
const blank = (() => { const c = document.createElement("canvas"); c.width = c.height = 2; return new THREE.CanvasTexture(c); })();
export const SU = 0.00216; // metres per design unit: 1000 units = 2.16 m
const BODY = (() => { const g = new THREE.PlaneGeometry(600 * SU, 1000 * SU); g.translate(0, (975 - 500) * SU, 0); return g; })();
const CARD = new THREE.PlaneGeometry(1, 1);
const ROOTS = new Set<THREE.Object3D>();

export class Actor {
  mesh: THREE.Mesh; mat: THREE.MeshLambertMaterial; dmat: THREE.MeshDepthMaterial; r: Req | null = null;
  constructor(parent: THREE.Object3D, geo: THREE.BufferGeometry = BODY) {
    this.mat = cardShade(new THREE.MeshLambertMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide }));
    this.mat.alphaToCoverage = false;
    this.dmat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: blank, alphaTest: 0.5, side: THREE.DoubleSide });
    this.mesh = new THREE.Mesh(geo, this.mat);
    this.mesh.customDepthMaterial = this.dmat;
    this.mesh.onBeforeRender = (r) => { const rt = r.getRenderTarget(); CARD_K.uPx.value = (rt ? rt.height : r.domElement.height) / 1920; };
    this.mesh.castShadow = false; this.mesh.receiveShadow = true; this.mesh.visible = false;
    this.mesh.rotation.order = "YXZ"; this.mesh.renderOrder = 1; this.mesh.layers.set(NOINK);
    parent.add(this.mesh);
    ROOTS.add(parent);
  }
  bind() { const t = this.r?.tex; if (t) { this.mat.map = t; this.dmat.map = t; } }
}
export class Fx {
  mesh: THREE.Mesh; mat: THREE.MeshBasicMaterial; soft: THREE.MeshBasicMaterial; blob: THREE.MeshBasicMaterial; lit: THREE.MeshLambertMaterial; r: Req | null = null;
  constructor(parent: THREE.Object3D) {
    this.mat = new THREE.MeshBasicMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide });
    this.mat.alphaToCoverage = false;
    this.soft = new THREE.MeshBasicMaterial({ map: blank, transparent: true, depthWrite: false, side: THREE.DoubleSide });
    this.blob = blobMaterial(blank);
    this.lit = cardShade(new THREE.MeshLambertMaterial({ map: blank, alphaTest: 0.5, side: THREE.DoubleSide }));
    this.mesh = new THREE.Mesh(CARD, this.mat);
    this.mesh.visible = false; this.mesh.layers.set(NOINK);
    this.mesh.onBeforeRender = (r) => { const rt = r.getRenderTarget(); CARD_K.uPx.value = (rt ? rt.height : r.domElement.height) / 1920; };
    parent.add(this.mesh);
  }
  use(soft: boolean, lit = false) { this.mesh.material = lit ? this.lit : soft ? this.soft : this.mat; }
  bind() {
    const t = this.r?.tex;
    if (!t) return;
    if (this.r!.key.includes("|blob|")) {
      if (t.generateMipmaps) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; t.needsUpdate = true; }
      this.blob.map = t; this.mesh.material = this.blob; this.mesh.renderOrder = 0.5;
    }
    else { this.mat.map = t; this.soft.map = t; this.lit.map = t; this.mesh.renderOrder = 0; }
  }
}

// ---------------- placements ----------------
export type Place = {
  key: string; draw: (p: Pen) => void; x: number; y: number; z: number;
  scale?: number; mirror?: boolean; yaw?: number; roll?: number; size?: [number, number, number];
};
/** fx card: billboard by default; flat = lying on the ground; yaw = upright card turned to a fixed world yaw; lit = shaded like a character */
export type FxPlace = { key: string; cw: number; ch: number; draw: (p: Pen) => void; x: number; y: number; z: number; w: number; h: number; flat?: boolean; rot?: number; soft?: boolean; yaw?: number; tilt?: number; lit?: boolean };
export type CamInfo = { pos: THREE.Vector3; right: THREE.Vector3; sun?: THREE.Vector3 };

const hh = (i: number, s = 0) => { const v = Math.sin(i * 127.1 + s * 311.7) * 43758.5453; return v - Math.floor(v); };
const q = (v: number, n = 120) => Math.round(v * n) / n;
const seedOf = (i: number) => ((i * 5 + 3) % 7) + 1;
const tier = (d: number): [number, number, number] =>
  d < 3.2 ? [1800, 3000, 3.0] : d < 6.5 ? [1080, 1800, 1.8] : d < 16 ? [480, 800, 0.8] : [240, 400, 0.4];

// ---------------- light ----------------
const SUN = new THREE.Vector3(0.5, 0.75, -0.4).normalize();
const tmp = new THREE.Vector3();
let LNAME: "day" | "golden" = "day";
const light2D = (cam: CamInfo, mirror: boolean) => {
  const sx = SUN.dot(cam.right) * (mirror ? -1 : 1), sy = -SUN.y;
  return Math.round(Math.atan2(sy, sx) / (Math.PI / 4)) * (Math.PI / 4);
};
const viewOf = (cam: CamInfo, x: number, z: number, dx: number, dz: number) => {
  const tx = cam.pos.x - x, tz = cam.pos.z - z, tl = Math.hypot(tx, tz) || 1;
  const c = (tx * dx + tz * dz) / tl;
  return { side: Math.abs(c) < 0.57, mirror: dx * cam.right.x + dz * cam.right.z < 0, fs: Math.round(Math.sqrt(Math.max(0, 1 - c * c)) * 20) / 20 };
};
const FRONT = { side: false, mirror: false };

// ---------------- life ----------------
const LEAD = 2 / FPS;
const LID = [0.5, 1, 1, 0.5];
const lidAt = (t: number, i: number, swaps: number[] = []) => {
  const f = Math.round(t * FPS);
  for (const ts of swaps) { const k = f - Math.round((ts - LEAD) * FPS) + 1; if (k >= 0 && k < 4) return LID[k]; }
  let s = Math.round(-60 * hh(i, 9));
  for (let n = 0; s <= f && n < 400; n++) {
    const k = f - s;
    if (k >= 0 && k < 4) return LID[k];
    s += Math.round(15 + 54 * hh(i * 31 + n, 13));
  }
  return 0;
};
const fkey = (o: object) => JSON.stringify(o, (_k, v) => (typeof v === "number" ? q(v) : v));

type Who = { i: number; o: Outfit; okey: string };
const person = (cam: CamInfo, who: Who, x: number, y: number, z: number, view: { side: boolean; mirror: boolean }, fo: FrontOpts, so: SideOpts, scale = 1): Place => {
  const d = cam.pos.distanceTo(tmp.set(x, y + 1.2 * scale, z)) / scale;
  const [w, h, k] = tier(d);
  const mirror = view.side && view.mirror, light = light2D(cam, mirror), seed = seedOf(who.i);
  const f2: FrontOpts = { ...fo, light, seed }, s2: SideOpts = { ...so, light, seed };
  const key = view.side ? `S|${who.okey}|${fkey(s2)}` : `F|${who.okey}|${fkey(f2)}`;
  return { key, x, y, z, scale, mirror, draw: (p) => (view.side ? bodySide(p, who.o, s2) : bodyFront(p, who.o, f2)), size: [w, h, k] };
};

const CONTACT: Record<"day" | "golden", [number, number, number]> = { day: [0.2, 0.21, 0.33], golden: [0.24, 0.2, 0.33] };
const TAIL: [number, number, number] = [0.42, 0.44, 0.62];
const toSrgb = (v: number) => { const c = clamp01(v); return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055; };
const hexOf = (c: [number, number, number], k: number) => "#" + c.map((v) => Math.round(255 * toSrgb(1 - (1 - v) * k)).toString(16).padStart(2, "0")).join("");
const blob = (out: Stage, x: number, y: number, z: number, sc = 1, k = 1) => {
  const hl = Math.hypot(SUN.x, SUN.z) || 1, ox = -SUN.x / hl, oz = -SUN.z / hl, rot = Math.atan2(-ox, -oz);
  if (LNAME === "day") {
    const el = Math.asin(Math.min(0.99, Math.max(0.1, SUN.y)));
    const len = Math.min(2.4, Math.max(0.5, 1.6 / Math.tan(el))) * sc, h = len + 0.55 * sc, c = 0.3 * h;
    const tc = hexOf(TAIL, k);
    out.fx.push({ key: `blob|shadow|${tc}`, cw: 128, ch: 256, draw: (p) => fxShadow(p, tc), x: x + ox * c, y: y + 0.018, z: z + oz * c, w: 0.72 * sc, h, flat: true, rot });
  }
  const cc = hexOf(CONTACT[LNAME], k);
  out.fx.push({ key: `blob|contact|${cc}`, cw: 128, ch: 128, draw: (p) => fxContact(p, cc), x: x + ox * 0.03 * sc, y: y + 0.022, z: z + oz * 0.03 * sc, w: 0.52 * sc, h: 0.4 * sc, flat: true, rot });
};

export type Stage = { places: Place[]; fx: FxPlace[] };

// ---------------- our cast (original designs) ----------------
const NAVY = "#1f2a44";
export const CAPTAIN: Outfit = { jacket: "#f4f2ec", pants: NAVY, boots: "#1d1b22", hat: "cap", cap: NAVY, skin: SKINS[1], moustache: "#6b5444", belt: null };
export const FIRST_OFF: Outfit = { jacket: "#f4f2ec", pants: NAVY, boots: "#1d1b22", hat: "hair", hair: "#5a3b2a", skin: SKINS[0], belt: null };
const FUEL_MAN: Outfit = { jacket: "#e8792c", pants: "#3b3f52", boots: "#3a2a22", hat: "cap", cap: "#2f6fb5", skin: SKINS[2], moustache: "#4a3426" };
const CHECK_MAN: Outfit = { jacket: "#2f6fb5", pants: "#3b3f52", boots: "#3a2a22", hat: "cap", cap: "#e8792c", skin: SKINS[3] };
const SHOPWALA: Outfit = { jacket: "#f2eee2", pants: "#f1ecdf", boots: "#6b4630", skin: DESI[1], hat: "topi", cap: "#fbf8f0", moustache: "#2a1e1a", build: "stout" };
const AUCTIONEER: Outfit = { jacket: "#6a3b2e", pants: "#3b3f52", boots: "#2a2228", skin: SKINS[1], hat: "hair", hair: "#9a9aa2", moustache: "#8a8a90", build: "stout" };
/** passengers, race fans, bidders: 1983 casual colours */
const folk = (v = 0): Outfit => {
  const skin = SKINS[v % 4], hair = ["#5a3b2a", "#2a201a", "#c99a4a", "#8a5a3a", "#3a2a22"][v % 5];
  if (v % 3 === 1) return { jacket: ["#e8457a", "#f0b13a", "#3aa58f", "#7b5ac9", "#e07a3c"][v % 5], pants: "#3b3f52", boots: "#5a3b2a", skin, hat: "hair", hair,
    dress: ["#2f9a7a", "#d2453c", "#f08a2c", "#3f6fb5", "#c9a227"][(v >> 1) % 5] };
  return { jacket: ["#3f6fb5", "#e07a3c", "#5d9a4a", "#c03a4a", "#f2eee2", "#7b5ac9", "#c9a227"][v % 7], pants: ["#2c3550", "#4a4f5a", "#c9b48a"][v % 3], boots: "#3a2a22",
    skin, hat: v % 5 === 3 ? "cap" : "hair", cap: ["#d23b30", "#2f6fb5", "#f2c230"][v % 3], hair, moustache: v % 4 === 1 ? "#4a3426" : undefined };
};

// ---------------- effect cards (text-free) ----------------
type P2 = [number, number];
const rr = (x0: number, y0: number, x1: number, y1: number, r: number, n = 6): P2[] => {
  const pts: P2[] = [];
  for (const [cx, cy, a] of [[x1 - r, y0 + r, -90], [x1 - r, y1 - r, 0], [x0 + r, y1 - r, 90], [x0 + r, y0 + r, 180]])
    for (let i = 0; i <= n; i++) { const b = ((a + (90 * i) / n) * Math.PI) / 180; pts.push([cx + r * Math.cos(b), cy + r * Math.sin(b)]); }
  return pts;
};
/** a face in an airliner window on a 300 x 380 canvas */
const fxWindowFace = (p: Pen, v: number, worried: boolean, blink: number) => {
  const skin = SKINS[v % 4], hair = ["#5a3b2a", "#2a201a", "#c99a4a", "#8a5a3a", "#3a2a22"][v % 5];
  p.ell(150, 190, 132, 170, "#e7e9ee", 10);               // window bezel
  p.clip(rr(40, 50, 260, 330, 90).map(([x, y]) => [x, y] as P2), () => {
    p.g.fillStyle = "#3a4255"; p.g.fillRect(0, 0, 300, 380);   // cabin interior
    p.ell(150, 360, 120, 90, ["#3f6fb5", "#e07a3c", "#5d9a4a", "#c03a4a", "#7b5ac9"][v % 5], 8); // shoulders
    p.ell(150, 215, 64, 72, skin, 8);                          // bean head
    p.ell(150, 160, 66, 34, hair, 0, 180, 360);                // hair cap
    const ey = 210, lid = blink > 0.5;
    for (const s of [-1, 1]) {
      if (lid) p.stroke([[150 + s * 22 - 9, ey], [150 + s * 22 + 9, ey]], 7);
      else p.dot(150 + s * 22, ey, worried ? 8 : 6.5);
      if (worried) p.stroke([[150 + s * 12, ey - 26 + 4], [150 + s * 34, ey - 34 + 8]], 6);
    }
    if (worried) p.ell(150, 248, 9, 11, "#5a1e28", 5); else p.stroke([[136, 250], [164, 250]], 6);
  });
  p.poly(rr(40, 50, 260, 330, 90), null, 10);
};
/** clipboard with scribbled figures (no text) on a 300 x 400 canvas */
const fxClipboard = (p: Pen, done: number) => {
  p.poly(rr(30, 30, 270, 380, 18), "#a8744a", 9);
  p.poly(rr(50, 70, 250, 360, 6), "#fbf8f0", 6);
  p.poly(rr(110, 18, 190, 60, 10), "#9aa0aa", 6);
  const n = Math.round(5 * done);
  for (let i = 0; i < 5; i++) {
    const y = 110 + i * 48, w = i < n ? 150 : 0;
    if (w) p.stroke([[70, y], [90, y - 10], [110, y + 4], [130, y - 8], [150, y + 2], [70 + w * 0.9, y - 4]], 5, "#2f3a6a");
  }
  if (n >= 5) p.ell(196, 330, 34, 18, null, 6, 0, 360, -10); // circled total
};
/** fuel tank gauge: amber fuel at `fill`, dashed "needed" line at the top, on a 600 x 420 canvas */
const fxTank = (p: Pen, fill: number) => {
  const x0 = 60, x1 = 540, y0 = 60, y1 = 360;
  p.poly(rr(x0, y0, x1, y1, 46), "#eef1f5", 12);
  const fy = y1 - (y1 - y0 - 24) * fill - 12;
  p.clip(rr(x0, y0, x1, y1, 46), () => {
    const g = p.g;
    g.fillStyle = "#f2a531"; g.fillRect(0, fy, 600, 420);
    g.fillStyle = "#ffd27a"; g.fillRect(0, fy, 600, 12);
  });
  p.poly(rr(x0, y0, x1, y1, 46), null, 12);
  for (let x = x0 + 30; x < x1 - 30; x += 46) p.stroke([[x, y0 + 30], [x + 26, y0 + 30]], 9, "#2f9a5a"); // needed level
  // down arrow on the gap
  if (fill < 0.9) p.poly([[300, fy - 20], [340, fy - 70], [318, fy - 70], [318, y0 + 50], [282, y0 + 50], [282, fy - 70], [260, fy - 70]], "#d23b30", 8);
};
/** thought bubble with a little airfield (runway, hangars, grass) on a 640 x 520 canvas */
const fxThought = (p: Pen, k: number) => {
  const s = 0.6 + 0.4 * k;
  p.g.save(); p.g.translate(320 * (1 - s), 230 * (1 - s)); p.g.scale(s, s);
  const blobs: [number, number, number][] = [[170, 210, 110], [300, 150, 130], [440, 190, 115], [480, 300, 95], [330, 320, 120], [180, 320, 95]];
  for (const [x, y, r] of blobs) p.ell(x, y, r, r * 0.85, "#ffffff", 12);
  for (const [x, y, r] of blobs) p.ell(x, y, r - 6, r * 0.85 - 6, "#ffffff", 0);
  p.clip(rr(150, 130, 490, 350, 70), () => {
    const g = p.g; g.fillStyle = "#7cbf5a"; g.fillRect(0, 0, 640, 520);
    p.poly([[190, 330], [270, 150], [330, 150], [300, 330]], "#a9adb5", 6);
    for (let i = 0; i < 4; i++) { const y = 170 + i * 42, x = 300 - (y - 150) * 0.12; p.stroke([[x - 4, y], [x - 8, y + 20]], 6, "#ffffff"); }
    for (const [x, y] of [[390, 230], [430, 280]]) { p.poly([[x - 40, y + 30], [x - 40, y], [x, y - 26], [x + 40, y], [x + 40, y + 30]], "#c9b48a", 6); }
  });
  p.g.restore();
  for (const [x, y, r] of [[120, 430, 30], [80, 480, 18], [52, 510, 10]] as [number, number, number][]) p.ell(x, y, r, r, "#ffffff", 8);
};
/** cloth aata sack on a 300 x 300 canvas, fullness 0..1 */
const fxSack = (p: Pen, full: number) => {
  const h = 110 + 110 * full, top = 280 - h;
  p.poly([[70, 280], [60, 220], [80, top + 40], [120, top + 10], [150, top - 10], [180, top + 10], [220, top + 40], [240, 220], [230, 280]], "#efe3c4", 10);
  p.stroke([[120, top + 16], [180, top + 16]], 10, "#a8744a");
  p.stroke([[100, 250], [200, 250]], 5, shade("#efe3c4", 0.8));
};
/** spark streaks spraying back from a scrape point (left of canvas) on a 700 x 300 canvas */
const fxSparks = (p: Pen, t: number) => {
  for (let i = 0; i < 16; i++) {
    const a = -0.5 + hh(i, 3) * 0.9, L = 120 + 420 * hh(i, 4), u = (t + hh(i, 5)) % 1, x0 = 60 + u * L * 0.6;
    const x1 = x0 + 50 + 70 * hh(i, 6), y0 = 230 - Math.sin(a) * (x0 - 60) - 60 * u * u, y1 = 230 - Math.sin(a) * (x1 - 60) - 60 * u * u;
    p.stroke([[x0, y0], [x1, y1]], 10 * (1 - u) + 3, i % 3 ? "#ffd84a" : "#ff8a2a");
  }
  p.ell(70, 235, 46, 26, "#fff3b0", 0);
};

const glow = (out: Stage, x: number, y: number, z: number, s: number, a: number, col = "#ff9a3c") =>
  out.fx.push({ key: `glow${col}${q(a, 20)}`, cw: 256, ch: 256, draw: (p) => fxGlow(p, col, q(a, 20)), x, y, z, w: s, h: s, soft: true });

// ---------------- per-set casting ----------------
const windowFaces = (cam: CamInfo, t: number, out: Stage, worried: boolean) => {
  for (const s of [1, -1]) for (let i = 0; i < WIN_Z.length; i++) {
    if (hh(i, s + 7) < 0.18) continue; // a few empty seats
    const z = WIN_Z[i], v = (i * 7 + (s > 0 ? 3 : 11)) % 23, bl = q(lidAt(t, 200 + i + (s > 0 ? 0 : 40)), 2);
    out.fx.push({ key: `win${v}|${worried ? 1 : 0}|${bl}`, cw: 300, ch: 380, draw: (p) => fxWindowFace(p, v, worried, bl), x: s * WIN_N[0], y: WIN_N[1], z, w: 0.5, h: 0.63, yaw: s * Math.PI / 2, tilt: WIN_TILT, lit: true });
  }
};

const ramp = (id: number, cam: CamInfo, t: number, out: Stage) => {
  // fueler writing on his clipboard (shot 5) / holding the hose at the wing (shot 10)
  const writing = id <= 5;
  const [fx_, , fz] = writing ? FUELER : [12.3, 0, 5.2];
  const fexpr: Expr = writing ? (t > 9.9 - LEAD ? "smile_closed" : "neutral") : t > 23.77 - LEAD ? "nervous" : "neutral";
  out.places.push(person(cam, { i: 11, o: FUEL_MAN, okey: "fuel" }, fx_, 0, fz, FRONT, { mode: "stand", expr: fexpr, blink: lidAt(t, 11), look: writing ? 1 : -1, facing: writing ? 1 : -1, headTilt: writing ? 8 : 0 }, {}));
  blob(out, fx_, 0, fz);
  if (writing) {
    const done = clamp01((t - 8.2) / 2.2);
    out.fx.push({ key: `clip${q(done, 10)}`, cw: 300, ch: 400, draw: (p) => fxClipboard(p, q(done, 10)), x: fx_ + 0.16, y: 1.05, z: fz + 0.22, w: 0.24, h: 0.32, lit: true });
  }
  // the checker at the wing with his dripstick (not in the tank-card shot)
  if (writing) out.places.push(person(cam, { i: 12, o: CHECK_MAN, okey: "check" }, CHECKER[0], 0, CHECKER[2], FRONT, { mode: "stand", expr: "neutral", blink: lidAt(t, 12), prop: "spanner", look: -1 }, {}));
  if (writing) blob(out, CHECKER[0], 0, CHECKER[2]);
  // the captain strolls past and nods (shot 5b)
  if (id === 5 && t > 10.6) {
    const u = (t - 10.6) / 1.6, x = 16.5 - 4.2 * u, z = 12.6;
    const view = viewOf(cam, x, z, -1, 0), ph = q(((t * 1.3) / 1.4) % 1, 60);
    out.places.push(person(cam, { i: 13, o: CAPTAIN, okey: "capt" }, x, 0, z, view, { mode: "stroll", phase: ph, expr: "smile", blink: lidAt(t, 13) }, { mode: "march", phase: ph, expr: "smile", stomp: 0.5, stride: 0.8 * view.fs, blink: lidAt(t, 13) }));
    blob(out, x, 0, z);
  }
  if (id === 10) {
    const f = q(fuelAt(t), 40);
    out.fx.push({ key: `tank${f}`, cw: 600, ch: 420, draw: (p) => fxTank(p, f), x: TANKCARD[0], y: TANKCARD[1], z: TANKCARD[2], w: 2.4, h: 1.68 });
  }
};

const cockpit = (id: number, cam: CamInfo, t: number, out: Stage) => {
  let ce: Expr = "neutral", fe: Expr = "neutral", cl = 0, fl = 0;
  if (id === 7) { ce = t > 16.42 - LEAD ? "shock" : "nervous"; fe = t > 16.42 - LEAD ? "shock" : "nervous"; cl = 1; fl = -1; }
  if (id === 8) { ce = "shock"; fe = "shock"; }
  if (id === 9) { ce = t > 20.6 - LEAD ? "nervous" : "stern"; fe = t > 19.9 - LEAD ? "nervous" : "shock"; cl = t > 20.3 ? 1 : 0; fl = t > 20.0 ? -1 : 0; }
  if (id === 13) { ce = "stern"; fe = t > 33.9 - LEAD ? "grin" : "nervous"; cl = 1; fl = t > 33.9 ? 0 : -1; }
  const sw = (ts: number[]) => ts;
  out.places.push(person(cam, { i: 1, o: CAPTAIN, okey: "capt" }, PILOT_L[0], 0.42, PILOT_L[2], FRONT, { mode: "sit", expr: ce, look: cl, blink: lidAt(t, 1, sw([16.42])), facing: 1 }, {}, 0.86));
  out.places.push(person(cam, { i: 2, o: FIRST_OFF, okey: "fo" }, PILOT_R[0], 0.42, PILOT_R[2], FRONT, { mode: "sit", expr: fe, look: fl, blink: lidAt(t, 2, sw([16.42, 33.9])), facing: -1 }, {}, 0.86));
  const w = warnAt(t);
  if (w > 0 && id <= 9) for (const x of [-0.42, 0.42]) glow(out, x, 1.2, 1.35, 0.42, 0.75 * w, "#ff3a2a");
  if (id === 13) {
    const k = smooth((t - 33.1) / 0.6);
    if (k > 0.01) out.fx.push({ key: `thought${q(k, 20)}`, cw: 640, ch: 520, draw: (p) => fxThought(p, q(k, 20)), x: PILOT_R[0] - 0.22, y: 1.7, z: PILOT_R[2] + 0.1, w: 0.7, h: 0.57 });
  }
};

const shop = (cam: CamInfo, t: number, out: Stage, beamY: number[]) => {
  const ke: Expr = t < 27.52 - LEAD ? "smile" : "shock", se: Expr = t < 27.52 - LEAD ? "smile_closed" : "nervous";
  out.places.push(person(cam, { i: 21, o: SHOPWALA, okey: "shop" }, SHOPKEEPER[0], 0, SHOPKEEPER[2], FRONT, { mode: "stand", expr: se, blink: lidAt(t, 21, [27.52]), look: -1, facing: -1 }, {}));
  out.places.push(person(cam, { i: 22, o: SCHOOLKID, okey: "kid" }, KIDPOS[0], 0, KIDPOS[2], FRONT, { mode: "stand", expr: ke, blink: lidAt(t, 22, [27.52]), look: 1, facing: 1 }, {}, 0.72));
  blob(out, KIDPOS[0], 0, KIDPOS[2], 0.72);
  // the sack on the right pan (beamY = [left pan y, right pan y, right pan x])
  out.fx.push({ key: `sack45`, cw: 300, ch: 300, draw: (p) => fxSack(p, 0.45), x: beamY[2], y: beamY[1] + 0.12, z: 0.05, w: 0.3, h: 0.3, lit: true });
};

const gimli = (id: number, cam: CamInfo, t: number, out: Stage) => {
  // race fans behind the tyre barrier (x 27..31) and on the grass
  const exprs: Expr[] = id >= 16 ? ["shock", "relief_open", "shock", "nervous"] : ["smile", "grin", "smile_closed", "neutral"];
  for (let i = 0; i < (id === 14 ? 0 : 34); i++) {
    const x = 28 + 3.5 * hh(i, 1) + (i % 3) * 1.3, z = -130 + i * 7.5 + 2 * hh(i, 2);
    if (cam.pos.distanceTo(tmp.set(x, 1, z)) > 160) continue;
    const v = (i * 7 + 1) % 29, wave = id === 18 && i % 3 === 0 ? q(Math.sin(t * 9 + i), 20) : undefined;
    const e = exprs[i % exprs.length];
    out.places.push(person(cam, { i: 40 + i, o: folk(v), okey: `g${v}` }, x, 0, z, FRONT, { mode: "stand", expr: e, blink: lidAt(t, 40 + i), look: q(Math.sin(i * 1.7), 2), wave }, {}));
    blob(out, x, 0, z);
  }
  // passengers sliding down the left slide and walking clear (shots 18-19)
  if (id >= 18) {
    const j = jetAt(STOP), door: V3 = [-2.6, 2.3, j.p[2] - 17.2], foot: V3 = [-6.7, 0, j.p[2] - 17.2];
    for (let i = 0; i < 9; i++) {
      const t0 = 44.6 + i * 0.42, u = (t - t0) / 0.8;
      if (u < 0) continue;
      const v = (i * 5 + 2) % 23;
      if (u < 1) {
        const x = door[0] + (foot[0] - door[0]) * u, y = door[1] + (foot[1] - door[1]) * u;
        out.places.push(person(cam, { i: 90 + i, o: folk(v), okey: `p${v}` }, x, y - 0.15, door[2], FRONT, { mode: "sit", expr: "shock", blink: 0 }, {}, 1.25));
      } else {
        const w = (t - t0 - 0.8) * 1.6, x = foot[0] - 1.2 - w * 0.8, z = foot[2] - 1.5 - w * 0.6;
        const view = viewOf(cam, x, z, -0.8, -0.6), ph = q((w / 1.4) % 1, 60);
        out.places.push(person(cam, { i: 90 + i, o: folk(v), okey: `p${v}` }, x, 0, z, view, { mode: "stroll", phase: ph, expr: "relief_open", blink: lidAt(t, 90 + i) }, { mode: "march", phase: ph, expr: "relief_open", stomp: 0.6, stride: 0.9 * view.fs, blink: lidAt(t, 90 + i) }, 1.25));
        blob(out, x, 0, z);
      }
    }
  }
  // sparks and dust under the nose while it scrapes
  if (noseOnGround(t) && t < STOP - 0.3) {
    const nz = noseZ(t), u = q((t * 3.3) % 1, 30), a = clamp01(1 - (t - 44.2) / 0.5);
    out.fx.push({ key: `sparks${u}`, cw: 700, ch: 300, draw: (p) => fxSparks(p, u), x: -2.2, y: 0.55, z: nz + 3.4, w: 8.5 * (0.6 + 0.4 * a), h: 3.6 * (0.6 + 0.4 * a), yaw: -Math.PI / 2 });
    out.fx.push({ key: `glowG${q(a, 20)}`, cw: 256, ch: 256, draw: (p) => fxGlow(p, "#ffb347", q(0.8 * a + 0.2, 20)), x: -1.0, y: 0.06, z: nz + 1.5, w: 5, h: 7, soft: true, flat: true });
    const pu = q(((t - NOSE_DOWN) * 1.7) % 1, 20);
    out.fx.push({ key: `puff${pu}`, cw: 300, ch: 300, draw: (p) => fxPuff(p, pu), x: -1.5, y: 0.6, z: nz + 4, w: 3, h: 3, soft: true });
  }
  if (t >= 42.89 && t < 42.89 + 7 / FPS) {
    const u = q((t - 42.89) / (7 / FPS), 30);
    out.fx.push({ key: `burst${u}`, cw: 500, ch: 500, draw: (p) => fxBurst(p, u, "#ffe08a"), x: -0.8, y: 0.6, z: noseZ(t), w: 3.2, h: 3.2 });
  }
};

const desert = (id: number, cam: CamInfo, t: number, out: Stage) => {
  if (id !== 21) return;
  // gavel: raised, then struck on "nahi" (53.2)
  let k = 0.15;
  const n = (t - 53.2) * FPS;
  if (n >= -9 && n < -3) k = 0.15 - 0.15 * smooth((n + 9) / 6); else if (n >= -3 && n < 6) k = 1;
  const ae: Expr = t < 52.4 ? "grin" : t < 53.2 - LEAD ? "nervous" : "stern";
  out.places.push(person(cam, { i: 61, o: AUCTIONEER, okey: "auct" }, PODIUM[0], 0.35, PODIUM[2] - 0.3, FRONT, { mode: "stand", expr: ae, blink: lidAt(t, 61, [52.4]), prop: ["hammer", q(k, 30)], facing: 1 }, {}));
  if (t >= 53.2 && t < 53.2 + 6 / FPS) { const u = q((t - 53.2) / (6 / FPS), 30); out.fx.push({ key: `burst${u}`, cw: 500, ch: 500, draw: (p) => fxBurst(p, u, "#fff3b0"), x: PODIUM[0] + 0.55, y: 1.55, z: PODIUM[2] - 0.2, w: 0.7, h: 0.7 }); }
  // four bidders in the foreground (two each side of the podium line): listen, shrug, walk off
  const BID: [number, number][] = [[-19.58, 35.88], [-18.16, 37.3], [-16.38, 35.44], [-18.93, 33.36]];
  for (let i = 0; i < 4; i++) {
    const [x0, z0] = BID[i], leave = 52.35 + i * 0.18;
    const v = (i * 9 + 4) % 29;
    if (t < leave) {
      out.places.push(person(cam, { i: 70 + i, o: folk(v), okey: `b${v}` }, x0, 0, z0, FRONT, { mode: "stand", expr: t < 51.2 ? "neutral" : "nervous", blink: lidAt(t, 70 + i), look: -1 }, {}));
      blob(out, x0, 0, z0);
    } else {
      const w = (t - leave) * 1.35, x = x0 + w * 0.87, z = z0 + w * 0.5;
      const view = viewOf(cam, x, z, 0.87, 0.5), ph = q((w / 1.4) % 1, 60);
      out.places.push(person(cam, { i: 70 + i, o: folk(v), okey: `b${v}` }, x, 0, z, view, { mode: "stroll", phase: ph, expr: "neutral", blink: lidAt(t, 70 + i) }, { mode: "march", phase: ph, expr: "neutral", stomp: 0.5, stride: 0.85 * view.fs, blink: lidAt(t, 70 + i) }));
      blob(out, x, 0, z);
    }
  }
};

/** everything with a face (and the 2D effects) in shot `id` at time t; beam = shop balance state from world.ts */
export const stage = (id: number, t: number, cam: CamInfo, sun: THREE.Vector3, beam: number[]): Stage => {
  const out: Stage = { places: [], fx: [] };
  const s = SHOTS[id - 1];
  LNAME = s.light;
  SUN.copy(sun).normalize();
  if (id === 3) windowFaces(cam, t, out, true);
  if (s.set === "ramp") ramp(id, cam, t, out);
  if (s.set === "cock") cockpit(id, cam, t, out);
  if (s.set === "shop") shop(cam, t, out, beam);
  if (s.set === "gimli") gimli(id, cam, t, out);
  if (s.set === "desert") desert(id, cam, t, out);
  return out;
};
export { INK, mix };
