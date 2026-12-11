// The whole short as one three.js scene with six sets around the origin, one shown per shot: the sky above a cloud
// sea, the Ottawa fuel ramp, the cockpit, a kirana shop (the aata analogy), the Gimli airfield turned race track, and
// a desert storage lot. update(id, f, camera) poses everything for shot `id` at frame f (pure function of id + f).
import * as THREE from "three";
import { Batch, boxGeo, V, lam, Kit } from "./build";
import { ctex, grassHD, cloudHD, beam, stoneHD } from "./paint";
import { LIGHTS, LOOK, LightPreset } from "./lights";
import { TONE, CHAR, twoTone, untone } from "./shade";
import { NOINK } from "./ink";
import { Pool, Actor, Fx, stage } from "./cast";
import { makeJet, poseJet, fanAngle, Jet } from "./plane";
import {
  FPS, SHOTS, ShotDef, SetId, camAt, V3, GH, TRUCK, SCALE, PODIUM, PILOT_L, PILOT_R, fanAt, screensAt, warnAt, beamAt, sinkAt, jetAt, NOSE_DOWN, slidesAt,
} from "./story";

// ---------------- assets ----------------
export const loadKit = () => Promise.resolve({} as Kit); // everything is procedural in this short

const discTex = () => ctex("sunDisc", 128, 128, (g) => {
  const gr = g.createRadialGradient(64, 64, 58, 64, 64, 64); gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
});
const haloTex = () => ctex("sunHalo", 256, 256, (g) => {
  const im = g.createImageData(256, 256);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
    const u = Math.hypot(x - 127.5, y - 127.5) / 128;
    const a = (0.55 * Math.exp(-((u / 0.25) ** 2)) + 0.35 * Math.exp(-((u / 0.6) ** 2))) * (1 - Math.min(1, Math.max(0, (u - 0.8) / 0.2)));
    const i = (y * 256 + x) * 4; im.data[i] = im.data[i + 1] = im.data[i + 2] = 255; im.data[i + 3] = Math.round(255 * Math.min(1, a));
  }
  g.putImageData(im, 0, 0);
});
/** cloud sea seen from above: soft white heaps with lavender shade pockets */
const cloudSeaTex = () => ctex("cloudSea", 1024, 1024, (g, r) => {
  g.fillStyle = "#e9eef8"; g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 260; i++) {
    const x = r() * 1024, y = r() * 1024, rad = 30 + r() * 90;
    for (const [dx, dy] of [[0, 0], [1024, 0], [-1024, 0], [0, 1024], [0, -1024]]) {
      const gr = g.createRadialGradient(x + dx, y + dy, rad * 0.2, x + dx, y + dy, rad);
      const shadeK = r() < 0.35;
      gr.addColorStop(0, shadeK ? "rgba(196,204,232,.55)" : "rgba(255,255,255,.95)"); gr.addColorStop(1, "rgba(255,255,255,0)");
      g.fillStyle = gr; g.beginPath(); g.arc(x + dx, y + dy, rad, 0, 7); g.fill();
    }
  }
});
const concreteTex = (key: string, base: string, joint: number) => ctex(key, 1024, 1024, (g, r) => {
  g.fillStyle = base; g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 2600; i++) { g.fillStyle = r() < 0.5 ? "rgba(255,255,255,.05)" : "rgba(0,0,0,.06)"; g.fillRect(r() * 1024, r() * 1024, 2 + r() * 7, 2 + r() * 7); }
  g.strokeStyle = "rgba(40,36,40,.35)"; g.lineWidth = 4;
  for (let k = 0; k <= 1024; k += 1024 / joint) { g.beginPath(); g.moveTo(k, 0); g.lineTo(k, 1024); g.stroke(); g.beginPath(); g.moveTo(0, k); g.lineTo(1024, k); g.stroke(); }
  for (let i = 0; i < 14; i++) { g.fillStyle = "rgba(30,28,32,.12)"; g.beginPath(); g.ellipse(r() * 1024, r() * 1024, 30 + r() * 80, 12 + r() * 30, r() * 3, 0, 7); g.fill(); }
});
/** runway: 46 m wide, tiles every 40 m along z: centre dashes, edge stripes, rubber marks */
const runwayTex = () => ctex("runway", 512, 512, (g, r) => {
  g.fillStyle = "#9a9a98"; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 1600; i++) { g.fillStyle = r() < 0.5 ? "rgba(255,255,255,.05)" : "rgba(0,0,0,.07)"; g.fillRect(r() * 512, r() * 512, 2 + r() * 5, 2 + r() * 5); }
  g.fillStyle = "rgba(40,38,42,.25)"; g.fillRect(200, 0, 112, 512);
  g.fillStyle = "#f1eee2"; g.fillRect(250, 40, 12, 230); g.fillRect(14, 0, 8, 512); g.fillRect(490, 0, 8, 512);
  g.strokeStyle = "rgba(40,36,40,.3)"; g.lineWidth = 3; g.beginPath(); g.moveTo(0, 2); g.lineTo(512, 2); g.stroke();
});
const sandTex = () => ctex("sand", 1024, 1024, (g, r) => {
  g.fillStyle = "#dccaa8"; g.fillRect(0, 0, 1024, 1024);
  for (let i = 0; i < 3200; i++) { g.fillStyle = r() < 0.5 ? "rgba(255,240,210,.14)" : "rgba(140,96,60,.1)"; g.fillRect(r() * 1024, r() * 1024, 2 + r() * 6, 2 + r() * 4); }
  g.strokeStyle = "rgba(170,126,80,.25)"; g.lineWidth = 5;
  for (let i = 0; i < 26; i++) { const y = r() * 1024; g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(300, y - 30, 700, y + 30, 1024, y); g.stroke(); }
});
const terminalTex = () => ctex("terminal", 1024, 256, (g) => {
  g.fillStyle = "#d9d2c2"; g.fillRect(0, 0, 1024, 256);
  g.fillStyle = "#3a4a62"; g.fillRect(0, 70, 1024, 70);
  g.fillStyle = "rgba(160,200,240,.35)"; for (let x = 0; x < 1024; x += 64) g.fillRect(x + 6, 76, 22, 58);
  g.fillStyle = "#b9ae98"; g.fillRect(0, 200, 1024, 56);
});
const shopWallTex = (key: string, col: string) => ctex(key, 512, 512, (g, r) => {
  g.fillStyle = col; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 900; i++) { g.fillStyle = r() < 0.5 ? "rgba(255,255,255,.06)" : "rgba(0,0,0,.07)"; g.fillRect(r() * 512, r() * 512, 3 + r() * 8, 3 + r() * 8); }
  g.fillStyle = "rgba(0,0,0,.12)"; g.fillRect(0, 470, 512, 42);
});
const awningTex = () => ctex("awning", 512, 256, (g) => {
  for (let x = 0; x < 512; x += 64) { g.fillStyle = (x / 64) % 2 ? "#f4f1ea" : "#2f9a7a"; g.fillRect(x, 0, 64, 256); }
});
/** EFIS displays: 0 attitude (sky/ground), 1 map arcs, 2 engine dials */
const screenTex = (k: number) => ctex("efis" + k, 256, 256, (g) => {
  g.fillStyle = "#0b0d14"; g.fillRect(0, 0, 256, 256);
  if (k === 0) {
    g.fillStyle = "#3a8ee6"; g.fillRect(20, 20, 216, 108); g.fillStyle = "#a8682e"; g.fillRect(20, 128, 216, 108);
    g.strokeStyle = "#ffffff"; g.lineWidth = 4; g.beginPath(); g.moveTo(20, 128); g.lineTo(236, 128); g.stroke();
    g.strokeStyle = "#ffd84a"; g.lineWidth = 8; g.beginPath(); g.moveTo(70, 128); g.lineTo(110, 128); g.lineTo(128, 146); g.lineTo(146, 128); g.lineTo(186, 128); g.stroke();
  } else if (k === 1) {
    g.strokeStyle = "#e8e8f0"; g.lineWidth = 3; for (const rr of [60, 110, 160]) { g.beginPath(); g.arc(128, 236, rr, Math.PI * 1.15, Math.PI * 1.85); g.stroke(); }
    g.strokeStyle = "#e05ad8"; g.lineWidth = 5; g.beginPath(); g.moveTo(128, 236); g.lineTo(150, 120); g.lineTo(170, 40); g.stroke();
    g.fillStyle = "#ffffff"; g.beginPath(); g.moveTo(128, 214); g.lineTo(116, 238); g.lineTo(140, 238); g.closePath(); g.fill();
  } else {
    for (const [x, y] of [[74, 80], [182, 80], [74, 180], [182, 180]]) {
      g.strokeStyle = "#e8e8f0"; g.lineWidth = 4; g.beginPath(); g.arc(x, y, 38, Math.PI * 0.8, Math.PI * 2.2); g.stroke();
      g.strokeStyle = "#5ae07a"; g.lineWidth = 6; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 30 * Math.cos(-0.6), y + 30 * Math.sin(-0.6)); g.stroke();
    }
  }
});
const gaugeTex = () => ctex("gauge", 128, 128, (g) => {
  g.fillStyle = "#111318"; g.fillRect(0, 0, 128, 128);
  g.fillStyle = "#f2efe6"; g.beginPath(); g.arc(64, 64, 52, 0, 7); g.fill();
  g.strokeStyle = "#111318"; g.lineWidth = 4; for (let k = 0; k < 12; k++) { const a = (k / 12) * Math.PI * 2; g.beginPath(); g.moveTo(64 + 40 * Math.cos(a), 64 + 40 * Math.sin(a)); g.lineTo(64 + 50 * Math.cos(a), 64 + 50 * Math.sin(a)); g.stroke(); }
  g.lineWidth = 6; g.beginPath(); g.moveTo(64, 64); g.lineTo(96, 40); g.stroke();
});

/** horizontal quad facing up at height y covering x0..x1, z0..z1 with uv repeats u, v */
function quadUp(x0: number, x1: number, z0: number, z1: number, u: number, v: number, y = 0) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([x0, y, z1, x1, y, z1, x1, y, z0, x0, y, z1, x1, y, z0, x0, y, z0], 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, u, 0, u, v, 0, 0, u, v, 0, v], 2));
  return g;
}
const rep = (t: THREE.Texture) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 16; t.needsUpdate = true; return t; };

/** per-set fog override (near, far); undefined = the light preset's */
const FOG: Partial<Record<SetId, [number, number]>> = { sky: [400, 5000], cock: [400, 5000], gimli: [150, 2000], desert: [160, 2200] };

type Car = { g: THREE.Group; x: number; z0: number; sp: number; park: V3 };

export class World {
  root = new THREE.Group();
  private pool = new Pool();
  private actors: Actor[] = [];
  private fxs: Fx[] = [];
  private hemi: THREE.HemisphereLight; private sun: THREE.DirectionalLight;
  private sky: THREE.Mesh; private skyMat: THREE.ShaderMaterial;
  private fog = new THREE.Fog("#bccbec", 25, 420);
  private sunDisc: THREE.Sprite; private sunHalo: THREE.Sprite;
  private sunCache = new Map<number, THREE.Vector3>();
  private cloudMaps: Record<"day" | "golden", THREE.Texture[]>;
  private clouds: THREE.Mesh[] = [];
  private frustum = new THREE.Frustum();
  private m4 = new THREE.Matrix4(); private v = new THREE.Vector3(); private sph = new THREE.Sphere();
  private sets: Record<SetId, THREE.Group> = { sky: new THREE.Group(), ramp: new THREE.Group(), cock: new THREE.Group(), shop: new THREE.Group(), gimli: new THREE.Group(), desert: new THREE.Group() };
  // sky
  private seaGroup = new THREE.Group(); private seaTex!: THREE.Texture; private puffs: { m: THREE.Mesh; p: V3; s: number }[] = [];
  private jets: Record<"sky" | "ramp" | "gimli" | "desert", Jet>;
  // cockpit
  private screens: { m: THREE.Mesh; on: THREE.Material; group: 0 | 1 }[] = []; private warn: THREE.MeshBasicMaterial[] = []; private offMat = new THREE.MeshBasicMaterial({ color: "#07080c" });
  // shop
  private beamG = new THREE.Group(); private panL = new THREE.Group(); private panR = new THREE.Group();
  // gimli
  private cars: Car[] = [];

  constructor(_kit: Kit) {
    const R = this.root;
    // ---- sky + light (template) ----
    this.skyMat = new THREE.ShaderMaterial({
      uniforms: { c0: { value: new THREE.Color() }, c1: { value: new THREE.Color() }, c2: { value: new THREE.Color() },
        c3: { value: new THREE.Color() }, c4: { value: new THREE.Color() }, e: { value: new THREE.Vector4() } },
      vertexShader: "varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: `uniform vec3 c0, c1, c2, c3, c4; uniform vec4 e; varying vec3 vP;
        void main(){ float el = asin(clamp(normalize(vP).y, -1.0, 1.0));
          vec3 c = mix(c0, c1, smoothstep(0.0, e.x, el));
          c = mix(c, c2, smoothstep(e.x, e.y, el));
          c = mix(c, c3, smoothstep(e.y, e.z, el));
          c = mix(c, c4, smoothstep(e.z, e.w, el));
          gl_FragColor = vec4(c, 1.0); }`,
      side: THREE.BackSide, depthWrite: false, fog: false,
    });
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(4500, 48, 24), this.skyMat);
    this.sky.renderOrder = -1; this.sky.frustumCulled = false; this.sky.layers.set(NOINK);
    R.add(this.sky);
    this.sunDisc = new THREE.Sprite(new THREE.SpriteMaterial({ map: discTex(), color: new THREE.Color(6.0, 4.4, 2.4), fog: false, depthWrite: false }));
    this.sunHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex(), color: new THREE.Color(1, 1, 1), fog: false, depthWrite: false, depthTest: true,
      transparent: true, blending: THREE.AdditiveBlending }));
    this.sunDisc.renderOrder = -0.5; this.sunHalo.renderOrder = 5;
    for (const m of [this.sunDisc, this.sunHalo]) { m.frustumCulled = false; m.layers.set(NOINK); R.add(m); }
    this.hemi = new THREE.HemisphereLight("#cfe6ff", "#6c5c8c", 1.1);
    this.sun = new THREE.DirectionalLight("#fff0d6", 2.6);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    R.add(this.hemi, this.sun, this.sun.target);
    this.cloudMaps = { day: [0, 1, 2, 3].map((k) => cloudHD(k, LOOK.day.cloud)), golden: [0, 1, 2, 3].map((k) => cloudHD(k, LOOK.golden.cloud)) };
    for (let i = 0; i < 9; i++) {
      const a = (i / 9) * Math.PI * 2 + 0.3, d = 1500 + (i % 3) * 150;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: this.cloudMaps.day[i % 4], color: new THREE.Color(1.1, 1.1, 1.1), transparent: true, depthWrite: false, fog: false }));
      const w = 330 + (i % 4) * 70;
      m.position.set(Math.cos(a) * d, 260 + (i % 4) * 90, Math.sin(a) * d); m.scale.set(w, w / 2, 1);
      m.layers.set(NOINK);
      this.clouds.push(m); R.add(m);
    }
    for (const k of Object.keys(this.sets) as SetId[]) R.add(this.sets[k]);
    this.jets = { sky: makeJet(), ramp: makeJet(), gimli: makeJet(), desert: makeJet() };
    this.buildSky(); this.buildRamp(); this.buildCockpit(); this.buildShop(); this.buildGimli(); this.buildDesert();
  }

  // ---------------- sets ----------------
  private buildSky() {
    const S = this.sets.sky;
    S.add(this.jets.sky.g);
    // the cloud sea far below (shared with the cockpit windows)
    this.seaTex = rep(cloudSeaTex());
    const sea = new THREE.Mesh(quadUp(-6000, 6000, -6000, 6000, 40, 40), new THREE.MeshBasicMaterial({ map: this.seaTex, color: new THREE.Color(1, 1, 1), fog: true }));
    sea.layers.set(NOINK);
    this.seaGroup.add(sea);
    this.root.add(this.seaGroup);
    // drifting puffs around flight level (parallax in the glide)
    for (let i = 0; i < 22; i++) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: this.cloudMaps.day[i % 4], transparent: true, depthWrite: false, fog: true }));
      m.layers.set(NOINK);
      const a = i * 2.39, r = 90 + (i % 7) * 55;
      const p: V3 = [Math.cos(a) * r, -70 + (i % 5) * 22, Math.sin(a) * r * 1.6];
      this.puffs.push({ m, p, s: 60 + (i % 4) * 30 });
      S.add(m);
    }
  }

  private buildRamp() {
    const S = this.sets.ramp, b = new Batch();
    S.add(this.jets.ramp.g);
    const apron = lam("apron", () => ({ map: rep(concreteTex("apronTex", "#a7a6a1", 4)) }));
    b.add(quadUp(-700, 700, -700, 700, 70, 70), apron);
    const grass = lam("grassHD", () => ({ map: grassHD() }));
    b.add(quadUp(-1600, 1600, -1600, -160, 160, 72, -0.02), grass);
    // terminal + control tower (our own simple massing)
    const term = lam("terminal", () => ({ map: terminalTex() }));
    b.add(boxGeo(V(-180, 0, -128), V(150, 13, -100)), term);
    b.add(boxGeo(V(-181, 13, -129), V(151, 14, -99)), lam("termRoof", () => ({ color: "#8e8a84" })));
    b.add(new THREE.CylinderGeometry(3.2, 3.8, 34, 16).translate(-95, 17, -140), lam("towerC", () => ({ color: "#d9d2c2" })));
    b.add(new THREE.CylinderGeometry(6.5, 5.0, 5, 12).translate(-95, 36.5, -140), lam("towerCab", () => ({ color: "#3a4a62" })));
    // fuel truck: cab + tank + chassis + wheels, hose to the wing underside
    const [tx, , tz] = TRUCK;
    const red = lam("truckRed", () => ({ color: "#d23b30" })), silver = lam("truckTank", () => ({ color: "#d8dbe0" })), tyre = lam("tyre", () => ({ color: "#222024" }));
    b.add(boxGeo(V(tx - 1.25, 0.7, tz + 3.0), V(tx + 1.25, 3.1, tz + 5.4)), red);
    b.add(new THREE.CylinderGeometry(1.25, 1.25, 7.2, 24).rotateX(Math.PI / 2).translate(tx, 2.2, tz - 0.8), silver);
    b.add(boxGeo(V(tx - 1.2, 0.55, tz - 4.6), V(tx + 1.2, 0.95, tz + 5.4)), lam("jetDark", () => ({ color: "#33363e" })));
    for (const z of [tz - 3.3, tz - 1.6, tz + 4.3]) for (const s of [-1, 1]) b.add(new THREE.CylinderGeometry(0.55, 0.55, 0.4, 16).rotateZ(Math.PI / 2).translate(tx + s * 1.15, 0.55, z), tyre);
    const hose = new THREE.TubeGeometry(new THREE.CatmullRomCurve3([V(tx - 1.2, 1.4, tz - 2), V(tx - 3.0, 0.15, tz - 1.4), V(13.5, 0.15, 1.6), V(12.6, GH - 2.2, 0.8)]), 40, 0.07, 8);
    b.add(hose, lam("hose", () => ({ color: "#2a2a30" })));
    // cones, a baggage tug, carts
    const cone = lam("cone", () => ({ color: "#f08a2c" }));
    for (const [x, z] of [[-6, 26], [6, 27], [24, 14], [-24, 12]]) b.add(new THREE.ConeGeometry(0.25, 0.7, 12).translate(x, 0.35, z), cone);
    for (let k = 0; k < 4; k++) b.add(boxGeo(V(-34 + k * 3.2, 0.45, 18), V(-31.6 + k * 3.2, 1.6, 20)), lam("cart", () => ({ color: "#5d7a9a" })));
    b.build(S);
  }

  private buildCockpit() {
    const S = this.sets.cock, b = new Batch();
    const wall = lam("ckWall", () => ({ color: "#c9c6bd" })), panel = lam("ckPanel", () => ({ color: "#3b3f48" })), floor = lam("ckFloor", () => ({ color: "#4a4d55" }));
    const seat = lam("ckSeat", () => ({ color: "#5a3b2a" })), frame = lam("ckFrame", () => ({ color: "#d6d3ca" }));
    b.add(boxGeo(V(-1.9, -0.1, -1.6), V(1.9, 0, 2.3)), floor);
    for (const s of [-1, 1]) b.add(boxGeo(V(s > 0 ? 1.8 : -1.9, 0, -1.6), V(s > 0 ? 1.9 : -1.8, 1.25, 2.3)), wall);
    b.add(boxGeo(V(-1.9, 0, -1.7), V(1.9, 2.3, -1.6)), wall); // rear wall
    b.add(boxGeo(V(-0.45, 0.05, -1.62), V(0.45, 1.95, -1.58)), lam("ckDoor", () => ({ color: "#a9a59a" })));
    // ceiling with an overhead switch panel (covers the sky strip)
    b.add(boxGeo(V(-1.9, 2.12, -1.7), V(1.9, 2.3, 1.25)), wall);
    b.add(boxGeo(V(-0.7, 1.98, -0.2), V(0.7, 2.12, 1.1)), panel);
    for (let k = 0; k < 10; k++) b.add(boxGeo(V(-0.6 + k * 0.13, 1.96, 0.2), V(-0.55 + k * 0.13, 1.98, 0.3)), lam("ckLever", () => ({ color: "#e8e4da" })));
    // main panel, glareshield, pedestal
    b.add(boxGeo(V(-1.6, 0.6, 1.35), V(1.6, 1.15, 1.95)), panel);
    b.add(boxGeo(V(-1.6, 1.15, 1.25), V(1.6, 1.28, 1.95)), lam("ckGlare", () => ({ color: "#2a2c33" })));
    b.add(boxGeo(V(-0.1, 0.0, 0.25), V(0.1, 0.78, 1.35)), panel);
    for (let k = 0; k < 3; k++) b.add(boxGeo(V(-0.08 + k * 0.06, 0.78, 0.6), V(-0.05 + k * 0.06, 0.98, 0.66)), lam("ckLever", () => ({ color: "#e8e4da" })));
    // seats (backs behind the pilots)
    for (const x of [PILOT_L[0], PILOT_R[0]]) { b.add(boxGeo(V(x - 0.24, 0.3, -0.5), V(x + 0.24, 0.42, 0.15)), seat); b.add(boxGeo(V(x - 0.25, 0.42, -0.6), V(x + 0.25, 1.4, -0.45)), seat); }
    // window frames: sill, roof and posts around the windscreen openings (sky outside)
    b.add(boxGeo(V(-1.9, 1.28, 1.95), V(1.9, 1.32, 2.3)), frame);
    b.add(boxGeo(V(-1.9, 2.0, 1.2), V(1.9, 2.12, 2.3)), frame);
    for (const x of [-1.85, -0.55, 0.55, 1.85]) b.add(boxGeo(V(x - 0.06, 1.3, 2.12), V(x + 0.06, 2.02, 2.2)), frame);
    b.build(S, false);
    // screens (face the pilots = -z): two per side + centre, standby gauges
    // [x, y, display kind, dark group]: a 2 x 2 block in the middle (upper row dies first) + outer screens
    const scr: [number, number, number, 0 | 1][] = [[-0.2, 1.0, 0, 0], [0.2, 1.0, 1, 0], [-0.2, 0.72, 2, 1], [0.2, 0.72, 2, 1], [-0.75, 0.9, 0, 0], [0.75, 0.9, 1, 1], [-1.2, 0.9, 2, 1], [1.2, 0.9, 0, 0]];
    for (const [x, y, k, grp] of scr) {
      const on = new THREE.MeshBasicMaterial({ map: screenTex(k), color: new THREE.Color(1.25, 1.25, 1.25) });
      const m = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.26), on);
      m.position.set(x, y, 1.348); m.rotation.y = Math.PI;
      m.layers.set(NOINK);
      S.add(m); this.screens.push({ m, on, group: grp });
    }
    for (const [x, y] of [[0, 0.86], [-0.45, 0.72], [0.45, 0.72]]) {
      const m = new THREE.Mesh(new THREE.CircleGeometry(0.045, 24), new THREE.MeshBasicMaterial({ map: gaugeTex(), color: new THREE.Color(1.1, 1.1, 1.1) }));
      m.position.set(x, y, 1.347); m.rotation.y = Math.PI; m.layers.set(NOINK); S.add(m);
    }
    for (const x of [-0.42, 0.42]) {
      const mt = new THREE.MeshBasicMaterial({ color: "#5a1410" });
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.06, 0.02), mt);
      m.position.set(x, 1.2, 1.24); m.layers.set(NOINK); S.add(m); this.warn.push(mt);
    }
  }

  private buildShop() {
    const S = this.sets.shop, b = new Batch();
    b.add(quadUp(-60, 60, -60, 60, 12, 12), lam("shopStreet", () => ({ map: rep(concreteTex("dust", "#cdb594", 2)) })));
    const wallM = lam("shopWall", () => ({ map: shopWallTex("shopWallT", "#e9c46a") }));
    b.add(boxGeo(V(-2.1, 0, -1.9), V(2.1, 3.0, -1.7)), wallM);
    for (const s of [-1, 1]) b.add(boxGeo(V(s > 0 ? 1.9 : -2.1, 0, -1.9), V(s > 0 ? 2.1 : -1.9, 3.0, 0.4)), wallM);
    b.add(boxGeo(V(-2.2, 3.0, -2.0), V(2.2, 3.2, 0.5)), lam("shopRoof", () => ({ color: "#8a5a3a" })));
    // awning (sloped, striped)
    const aw = new THREE.PlaneGeometry(4.4, 1.3).rotateX(-Math.PI / 2 + 0.45).translate(0, 2.85, 1.0);
    b.add(aw, lam("awning", () => ({ map: awningTex(), side: THREE.DoubleSide })));
    // counter + shelves with jars and sacks
    const wood = lam("wood", () => ({ map: beam() }));
    b.add(boxGeo(V(-1.5, 0, -0.25), V(1.6, 1.0, 0.35)), wood);
    for (const y of [1.1, 1.7, 2.3]) b.add(boxGeo(V(-1.85, y, -1.7), V(1.85, y + 0.05, -1.35)), wood);
    const jarCols = ["#d2453c", "#e8b23a", "#2f9a7a", "#7b5ac9", "#f08a2c", "#3f6fb5"];
    for (let k = 0; k < 18; k++) {
      const y = [1.15, 1.75, 2.35][k % 3], x = -1.65 + Math.floor(k / 3) * 0.6 + (k % 3) * 0.08;
      b.add(new THREE.CylinderGeometry(0.11, 0.11, 0.32, 14).translate(x, y + 0.16, -1.52), lam("jar" + (k % 6), () => ({ color: jarCols[k % 6] })));
    }
    const sackM = lam("sack", () => ({ color: "#efe3c4" }));
    for (const [x, z] of [[-1.7, 0.0], [-1.45, -0.6], [1.75, -0.3]]) b.add(new THREE.SphereGeometry(0.35, 14, 10).scale(1, 1.25, 1).translate(x, 0.42, z), sackM);
    // neighbouring shop fronts and a lamp post
    b.add(boxGeo(V(-6.6, 0, -2.2), V(-2.2, 3.6, 0.4)), lam("shopNb1", () => ({ map: shopWallTex("nb1", "#7bb6c9") })));
    b.add(boxGeo(V(2.2, 0, -2.2), V(6.8, 3.4, 0.4)), lam("shopNb2", () => ({ map: shopWallTex("nb2", "#e59a8a") })));
    b.add(boxGeo(V(-12, 0, -4), V(12, 7, -2.3)), lam("shopBack", () => ({ map: shopWallTex("nb3", "#d9c9a8") })));
    b.build(S);
    // balance: post on the counter, beam (tilts), two hanging pans; an iron weight on the left pan
    const iron = lam("ironW", () => ({ color: "#3a3d44" })), brass = lam("brass", () => ({ color: "#c9a227" }));
    const [sx, sy, sz] = SCALE;
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.04, 0.62, 10).translate(sx, sy + 0.31, sz), brass);
    S.add(post);
    this.beamG.position.set(sx, sy + 0.62, sz);
    this.beamG.add(new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.035, 0.04), brass));
    S.add(this.beamG);
    for (const [pan, side] of [[this.panL, -1], [this.panR, 1]] as const) {
      pan.add(new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.12, 0.04, 20).translate(0, 0, 0), brass));
      for (const a of [0, 2.1, 4.2]) pan.add(new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.3, 4).translate(0.1 * Math.cos(a), 0.15, 0.1 * Math.sin(a)), iron));
      if (side < 0) pan.add(new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 0.16, 6).translate(0, 0.1, 0), iron));
      S.add(pan);
    }
  }

  private buildGimli() {
    const S = this.sets.gimli, b = new Batch();
    S.add(this.jets.gimli.g);
    const grass = lam("grassHD", () => ({ map: grassHD() }));
    b.add(quadUp(-1800, 1800, -1800, 1800, 900, 900, -0.03), grass);
    b.add(quadUp(-23, 23, -1000, 1000, 1, 50, 0.0), lam("runway", () => ({ map: rep(runwayTex()) })));
    // the race: tyre-stack barrier on the right half of the runway, start gantry
    const tyre = lam("tyreStack", () => ({ color: "#26252a" })), tw = lam("tyreWhite", () => ({ color: "#f1eee2" }));
    for (let z = -200; z <= 160; z += 1.4) for (let k = 0; k < 3; k++) b.add(new THREE.CylinderGeometry(0.42, 0.42, 0.26, 12).translate(25.5, 0.13 + k * 0.27, z), k === 1 ? tw : tyre);
    // tents, campers and flags on the grass beside the runway
    const tentC = ["#d23b30", "#f2c230", "#3f6fb5", "#2f9a7a", "#f08a2c"];
    for (let i = 0; i < 16; i++) {
      const x = 40 + (i % 4) * 9 + (i % 3) * 2, z = -150 + Math.floor(i / 4) * 55 + (i % 2) * 14;
      if (i % 3 === 0) {
        b.add(boxGeo(V(x - 1.2, 0.35, z - 3), V(x + 1.2, 2.7, z + 3)), lam("camper", () => ({ color: "#f1eee2" })));
        b.add(boxGeo(V(x - 1.21, 1.3, z - 3.01), V(x + 1.21, 1.6, z + 3.01)), lam("camperStripe", () => ({ color: "#c9473c" })));
      } else b.add(new THREE.ConeGeometry(4.2, 4.6, 6).translate(x, 2.3, z), lam("tent" + (i % 5), () => ({ color: tentC[i % 5] })));
    }
    for (let z = -150; z < 150; z += 24) {
      b.add(new THREE.CylinderGeometry(0.05, 0.05, 5, 6).translate(33, 2.5, z), tw);
      b.add(new THREE.PlaneGeometry(1.4, 0.8).translate(33.7, 4.5, z), lam("flag" + (Math.abs(z) % 5), () => ({ color: tentC[Math.abs(z / 24) % 5 | 0], side: THREE.DoubleSide })));
    }
    // old base: quonset hangars, a squat tower, tree line
    const han = lam("hangar", () => ({ color: "#a9adb5" }));
    for (let k = 0; k < 3; k++) b.add(new THREE.CylinderGeometry(12, 12, 40, 20, 1, false, 0, Math.PI).rotateZ(Math.PI / 2).rotateY(Math.PI / 2).translate(-120, 0, -120 + k * 70), han);
    b.add(boxGeo(V(-80, 0, 20), V(-72, 12, 28)), lam("oldTower", () => ({ color: "#d9cdb0" })));
    b.add(boxGeo(V(-81, 12, 19), V(-71, 15, 29)), lam("towerCab", () => ({ color: "#3a4a62" })));
    const leaf = lam("treeLeaf", () => ({ color: "#4f8f45" })), trunk = lam("trunk", () => ({ color: "#7a4f33" }));
    // dense tree lines (spruce cones on the ground: read as a wall of trees, not lollipops in the haze)
    const tb = new Batch();
    for (let i = 0; i < 160; i++) {
      const side = i % 2 ? -1 : 1, x = side > 0 ? 170 + (i % 7) * 6 : -280 - (i % 5) * 7, z = -700 + (i >> 1) * 18 + (i % 3) * 4;
      const h = 13 + (i % 4) * 3;
      tb.add(new THREE.ConeGeometry(h * 0.32, h, 8).translate(x, h / 2 + 1.2, z), leaf);
      tb.add(new THREE.CylinderGeometry(0.5, 0.6, 1.6, 6).translate(x, 0.8, z), trunk);
    }
    tb.build(S, false); // no long cone shadows across the grass
    // race kerbs (red/white) along both edges of the race lane, chequered start line
    const kR = lam("kerbR", () => ({ color: "#d23b30" })), kW = lam("kerbW", () => ({ color: "#f4f1ea" }));
    for (let z = -200, k = 0; z < 160; z += 3, k++) for (const x of [5.2, 22.4]) b.add(boxGeo(V(x - 0.6, 0, z), V(x + 0.6, 0.12, z + 3)), k % 2 ? kR : kW);
    const chq = lam("chequer", () => ({ map: ctex("chequer", 256, 64, (g) => { for (let i = 0; i < 16; i++) for (let j = 0; j < 4; j++) { g.fillStyle = (i + j) % 2 ? "#151418" : "#f4f1ea"; g.fillRect(i * 16, j * 16, 16, 16); } }) }));
    b.add(quadUp(5.8, 21.8, -13.0, -11.0, 1, 1, 0.02), chq);
    b.build(S);
    // race cars (low, bright, no numbers)
    const cols = ["#d23b30", "#f2c230", "#2f6fb5", "#ffffff", "#2f9a7a", "#f08a2c"];
    cols.forEach((c, i) => {
      const g = new THREE.Group(), vb = new Batch();
      vb.add(boxGeo(V(-0.9, 0.25, -2.1), V(0.9, 0.85, 2.1)), lam("car" + i, () => ({ color: c })));
      vb.add(boxGeo(V(-0.55, 0.85, -0.6), V(0.55, 1.25, 0.7)), lam("carCab", () => ({ color: "#2c3446" })));
      vb.add(boxGeo(V(-1.0, 0.9, -2.3), V(1.0, 1.0, -1.9)), lam("carWing", () => ({ color: "#26252a" })));
      for (const [x, z] of [[-0.95, -1.4], [0.95, -1.4], [-0.95, 1.4], [0.95, 1.4]]) vb.add(new THREE.CylinderGeometry(0.34, 0.34, 0.3, 14).rotateZ(Math.PI / 2).translate(x, 0.34, z), lam("tyre", () => ({ color: "#222024" })));
      vb.build(g);
      S.add(g);
      this.cars.push({ g, x: 9 + (i % 3) * 4, z0: 38.75 + i * 0.34, sp: 30 + (i % 3) * 3, park: [17 + (i % 2) * 3, 0, -60 - i * 9] });
    });
  }

  private buildDesert() {
    const S = this.sets.desert, b = new Batch();
    S.add(this.jets.desert.g);
    b.add(quadUp(-2400, 2400, -2400, 2400, 300, 300), lam("sand", () => ({ map: rep(sandTex()) })));
    // far mesas (flat tops, irregular) instead of peaks
    const mt = ["#b98a6a", "#a97c6a", "#c69a78"];
    for (let i = 0; i < 16; i++) {
      const a = -1.3 + i * 0.18, d = 800 + (i % 3) * 170, r = 70 + ((i * 37) % 5) * 28, h = 40 + ((i * 53) % 4) * 22;
      b.add(new THREE.CylinderGeometry(r * 0.72, r, h, 7).scale(1.6, 1, 0.7).translate(Math.sin(a) * d - 150, h / 2, -Math.cos(a) * d), lam("mtn" + (i % 3), () => ({ color: mt[i % 3] })));
    }
    // saguaro-style cacti
    const cac = lam("cactus", () => ({ color: "#5d8a4a" }));
    for (let i = 0; i < 26; i++) {
      const x = -120 + ((i * 71) % 240), z = -90 + ((i * 43) % 160);
      if (Math.hypot(x, z) < 40 || (x < -5 && x > -40 && z > 15 && z < 60)) continue;
      const h = 3 + (i % 3);
      b.add(new THREE.CylinderGeometry(0.32, 0.38, h, 8).translate(x, h / 2, z), cac);
      b.add(new THREE.CylinderGeometry(0.22, 0.22, 1.4, 8).translate(x + 0.7, h * 0.55 + 0.6, z), cac);
      b.add(new THREE.CylinderGeometry(0.22, 0.22, 0.6, 8).rotateZ(Math.PI / 2).translate(x + 0.4, h * 0.55, z), cac);
    }
    // podium + small table, scrubby bushes, fence posts
    const wood = lam("wood", () => ({ map: beam() }));
    b.add(boxGeo(V(PODIUM[0] - 0.5, 0, PODIUM[2] - 0.65), V(PODIUM[0] + 0.5, 0.35, PODIUM[2] + 0.35)), wood);
    b.add(boxGeo(V(PODIUM[0] - 0.35, 0.35, PODIUM[2] + 0.05), V(PODIUM[0] + 0.35, 1.25, PODIUM[2] + 0.35)), wood);
    const bush = lam("bush", () => ({ color: "#8f9a5a" }));
    for (let i = 0; i < 40; i++) { const x = -260 + (i * 53) % 520, z = -200 + ((i * 97) % 400); if (Math.hypot(x, z) > 45) b.add(new THREE.DodecahedronGeometry(0.6 + (i % 3) * 0.3, 0).translate(x, 0.4, z), bush); }
    for (let x = -120; x <= 120; x += 6) b.add(boxGeo(V(x - 0.06, 0, 90), V(x + 0.06, 1.3, 90.12)), lam("fence", () => ({ color: "#7a5a3a" })));
    b.build(S);
  }

  private shotSun(id: number, s: ShotDef, L: LightPreset) {
    let v = this.sunCache.get(id);
    if (v) return v;
    let fx = 0, fz = 0;
    for (let f = s.a; f < s.b; f += 3) {
      const c = camAt(id, f), x = c.look[0] - c.pos[0], z = c.look[2] - c.pos[2], n = Math.hypot(x, z) || 1;
      fx += x / n; fz += z / n;
    }
    const n = Math.hypot(fx, fz) || 1; fx /= n; fz /= n;
    const az = THREE.MathUtils.degToRad(s.sunAz ?? L.az), el = THREE.MathUtils.degToRad(s.sunEl ?? L.el);
    const hx = fx * Math.cos(az) - fz * Math.sin(az), hz = fz * Math.cos(az) + fx * Math.sin(az);
    v = new THREE.Vector3(hx * Math.cos(el), Math.sin(el), hz * Math.cos(el)).normalize();
    this.sunCache.set(id, v);
    return v;
  }

  private actor(i: number) { while (this.actors.length <= i) this.actors.push(new Actor(this.root)); return this.actors[i]; }
  private fx(i: number) { while (this.fxs.length <= i) this.fxs.push(new Fx(this.root)); return this.fxs[i]; }

  update(id: number, f: number, cam: THREE.PerspectiveCamera, scene: THREE.Scene) {
    const t = f / FPS, s = SHOTS[id - 1], L = LIGHTS[s.light];
    const c = camAt(id, f);
    cam.position.set(...c.pos); cam.up.set(0, 1, 0); cam.lookAt(...c.look); cam.rotateZ(c.roll);
    cam.fov = c.fov; cam.near = s.set === "cock" || s.set === "shop" ? 0.03 : 0.1; cam.far = 9000; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    const focus = V(...c.look), dist = cam.position.distanceTo(focus);
    cam.layers.enable(NOINK);
    for (const k of Object.keys(this.sets) as SetId[]) this.sets[k].visible = k === s.set;
    this.seaGroup.visible = s.set === "sky" || s.set === "cock";
    // ---- light rig ----
    const K = LOOK[s.light], sunDir = this.shotSun(id, s, L);
    this.hemi.color.set(L.sky); this.hemi.groundColor.set(L.ground); this.hemi.intensity = L.hemiI;
    this.sun.color.set(L.sunCol); this.sun.intensity = L.sunI;
    let Rr = THREE.MathUtils.clamp(dist * 1.15 + 3, 2.5, 160);
    if (s.set === "sky") Rr = Math.max(Rr, 40);
    if (s.set === "gimli" || s.set === "desert" || s.set === "ramp") Rr = Math.max(Rr, 45);
    this.sun.position.copy(focus).addScaledVector(sunDir, 300); this.sun.target.position.copy(focus);
    const sc = this.sun.shadow.camera;
    sc.left = -Rr; sc.right = Rr; sc.top = Rr; sc.bottom = -Rr; sc.near = 20; sc.far = 640; sc.updateProjectionMatrix();
    this.sun.shadow.bias = L.bias; this.sun.shadow.normalBias = L.normalBias * (Rr / 12);
    TONE.uLitCol.value.set(...L.lit); TONE.uShadeCol.value.set(...L.shade); TONE.uShadeLift.value.set(...L.lift);
    TONE.uLambert.value = L.lambert; TONE.uSideK.value = L.sideK; TONE.uTerm.value = L.term; TONE.uBounce.value.set(...K.bounce); TONE.uSat.value = K.sat;
    CHAR.uCharTint.value.set(...L.charTint); CHAR.uCharShade.value = L.charShade; CHAR.uGrad.value = L.charGrad;
    CHAR.uBodyGrad.value = L.bodyGrad; CHAR.uSideTint.value.set(...L.sideTint);
    if (s.set === "cock") { TONE.uShadeCol.value.set(0.62, 0.6, 0.7); } // open-top cockpit: soft fill, no black interior
    // ---- sky, fog, sun disc, clouds ----
    const su = this.skyMat.uniforms;
    K.sky.c.forEach((h, i) => untone(h, su["c" + i].value));
    const e = K.sky.e.map((deg) => THREE.MathUtils.degToRad(deg));
    su.e.value.set(e[1], e[2], e[3], e[4]);
    this.sky.position.copy(cam.position);
    untone(L.fog, this.fog.color);
    const fo = FOG[s.set];
    this.fog.near = fo ? fo[0] : L.fogNear; this.fog.far = fo ? fo[1] : L.fogFar;
    scene.fog = this.fog; scene.background = null;
    const showSun = s.light === "golden";
    this.sunDisc.visible = this.sunHalo.visible = showSun;
    if (showSun) {
      this.sunDisc.position.copy(cam.position).addScaledVector(sunDir, 4000);
      this.sunDisc.scale.setScalar(2 * 4000 * Math.tan(THREE.MathUtils.degToRad(1.7)));
      this.sunHalo.position.copy(this.sunDisc.position); this.sunHalo.scale.setScalar(2 * 4000 * Math.tan(THREE.MathUtils.degToRad(24)));
      (this.sunHalo.material as THREE.SpriteMaterial).color.set(L.sunDisc).multiplyScalar(1.3);
    }
    for (let i = 0; i < this.clouds.length; i++) {
      const m = this.clouds[i], mat = m.material as THREE.MeshBasicMaterial;
      m.lookAt(cam.position.x, m.position.y, cam.position.z);
      mat.map = this.cloudMaps[s.light][i % 4];
      m.visible = s.set !== "sky" && s.set !== "cock";
    }

    // ---- set dressing per frame ----
    if (s.set === "sky" || s.set === "cock") {
      const sink = id === 12 ? sinkAt(t) : 0;
      this.seaGroup.position.set(0, -150 + sink * 2.2, 0);
      this.seaTex.offset.set(0, -(t * 0.012) % 1);
      for (let i = 0; i < this.puffs.length; i++) {
        const P = this.puffs[i], span = 900;
        const z = ((((P.p[2] - 60 * t) + span / 2) % span) + span) % span - span / 2;
        P.m.position.set(P.p[0], P.p[1] + sink * 2.0, z);
        P.m.scale.set(P.s, P.s / 2, 1);
        P.m.lookAt(cam.position);
        (P.m.material as THREE.MeshBasicMaterial).map = this.cloudMaps[s.light][i % 4];
        P.m.visible = s.set === "sky";
      }
      const sp = (side: 1 | -1) => (k: number) => fanAt(id, side, k / FPS);
      const fR = fanAt(id, 1, t), fL = fanAt(id, -1, t);
      poseJet(this.jets.sky, { p: [0, 0, 0], pitch: id === 12 ? -0.035 : 0.02, roll: id === 1 ? 0.04 : 0, gear: false,
        fan: [fR, fL], spin: [fanAngle(sp(1), s.a - 40, f), fanAngle(sp(-1), s.a - 40, f)] });
      const [g0, g1] = screensAt(id, t);
      for (const S of this.screens) S.m.material = (S.group === 0 ? g0 : g1) > 0.5 ? S.on : this.offMat;
      const w = warnAt(t);
      for (const m of this.warn) m.color.setRGB(0.35 + 2.4 * w, 0.08 + 0.2 * w, 0.06);
    }
    if (s.set === "ramp") poseJet(this.jets.ramp, { p: [0, GH, 0], gear: true, fan: [0, 0], spin: [0.3, 1.1] });
    if (s.set === "desert") poseJet(this.jets.desert, { p: [0, GH, 0], yaw: 0.25, gear: true, fan: [0, 0], spin: [0.7, 2.1] });
    if (s.set === "gimli") {
      const j = jetAt(t);
      poseJet(this.jets.gimli, { p: j.p, pitch: j.pitch, roll: j.roll, yaw: j.yaw, gear: true, nose: t < NOSE_DOWN + 0.05, fan: [0.04, 0.04],
        spin: [t * 1.1, t * 0.9], slides: slidesAt(t) });
      for (const car of this.cars) {
        if (t < 40.6) { car.g.position.set(car.x, 0, -20 + car.sp * (car.z0 - t)); car.g.rotation.y = Math.PI; } // each passes the low camera (z -20) at its z0 time
        else { car.g.position.set(...car.park); car.g.rotation.y = 0.5; }
      }
    }
    let beamInfo = [0, 0, 0];
    if (s.set === "shop") {
      const a = beamAt(t), [sx, sy, sz] = SCALE, by = sy + 0.62;
      this.beamG.rotation.z = a; // + = left (weight) side down
      const lx = sx - 0.34 * Math.cos(a), ly = by - 0.34 * Math.sin(a) - 0.3, rx = sx + 0.34 * Math.cos(a), ry = by + 0.34 * Math.sin(a) - 0.3;
      this.panL.position.set(lx, ly, sz); this.panR.position.set(rx, ry, sz);
      beamInfo = [ly, ry, rx];
    }

    // ---- cast + effects ----
    const right = V(0, 0, 0).setFromMatrixColumn(cam.matrixWorld, 0);
    const st = stage(id, t, { pos: cam.position, right }, sunDir, beamInfo);
    this.frustum.setFromProjectionMatrix(this.m4.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    let ai = 0;
    const used: Actor[] = [];
    for (const p of st.places) {
      const sc2 = p.scale ?? 1;
      if (!this.frustum.intersectsSphere(this.sph.set(this.v.set(p.x, p.y + 1.1 * sc2, p.z), 3.5))) continue;
      const a = this.actor(ai++);
      const [w, h, k] = p.size ?? [300, 500, 0.5];
      a.r = this.pool.req(p.key, w, h, k, p.draw);
      a.mesh.visible = true;
      a.mesh.position.set(p.x, p.y, p.z);
      a.mesh.rotation.set(0, p.yaw ?? Math.atan2(cam.position.x - p.x, cam.position.z - p.z), p.roll ?? 0);
      a.mesh.scale.set(p.mirror ? -sc2 : sc2, sc2, sc2);
      a.mesh.castShadow = L.actorShadow && s.set !== "cock";
      used.push(a);
    }
    for (let i = ai; i < this.actors.length; i++) this.actors[i].mesh.visible = false;
    let fi = 0;
    const fused: Fx[] = [];
    for (const p of st.fx) {
      if (!this.frustum.intersectsSphere(this.sph.set(this.v.set(p.x, p.y, p.z), Math.max(p.w, p.h)))) continue;
      const e2 = this.fx(fi++);
      e2.r = this.pool.req(p.key, p.cw, p.ch, 1, p.draw);
      e2.use(!!p.soft, !!p.lit);
      e2.mesh.visible = true;
      e2.mesh.position.set(p.x, p.y, p.z);
      e2.mesh.rotation.order = "XYZ";
      if (p.flat) e2.mesh.rotation.set(-Math.PI / 2, 0, p.rot ?? 0);
      else if (p.yaw !== undefined) { e2.mesh.rotation.order = "YXZ"; e2.mesh.rotation.set(p.tilt ?? 0, p.yaw, p.rot ?? 0); }
      else { e2.mesh.quaternion.copy(cam.quaternion); e2.mesh.rotateZ(p.rot ?? 0); }
      e2.mesh.scale.set(p.w, p.h, 1);
      fused.push(e2);
    }
    if ((globalThis as any).DBGW) console.warn("DBG", id, "places", st.places.length, "drawn", ai, "fx", st.fx.length, "drawn", fi, "cam", cam.position.toArray().map((v) => v.toFixed(2)).join(","));
    for (let i = fi; i < this.fxs.length; i++) this.fxs[i].mesh.visible = false;
    this.pool.flush();
    for (const a of used) a.bind();
    for (const e3 of fused) e3.bind();
    return focus;
  }
}
