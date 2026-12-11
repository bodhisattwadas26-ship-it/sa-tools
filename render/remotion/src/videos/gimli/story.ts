// Timeline of "Kilo vs Pound" (the Gimli Glider, 1983): shots timed to the voice (gimli-short/voice/words.json,
// edit_log.json), story state (fans, screens, fuel, the landing) and the template's camera grammar: smootherstep
// glides, creeping push-ins on every hold, cuts on big reframes, 7-frame flip kicks on impacts.
// Every set is built around its own origin (sky, ramp, cockpit, shop, gimli, desert); only the shot's set is shown.
export const FPS = 30;
export const TOTAL = 1722; // voice 57.37 s
export const D0 = 0; // ground level (build.ts helpers)
export type V3 = [number, number, number];

export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (x: number) => { const u = clamp01(x); return u * u * (3 - 2 * u); };
export const easeOut = (u: number) => 1 - (1 - clamp01(u)) ** 4;
export const lin = (pts: [number, number][], x: number) => {
  if (x <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) if (x <= pts[i][0]) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
    return y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
  }
  return pts[pts.length - 1][1];
};

// ---------------- airliner (plane-local metres, nose +z, fuselage axis at y = 0) ----------------
export const ENG: V3 = [8.2, -2.75, 6.4]; // right-hand engine fan centre (left = -x)
export const GH = 5.05; // fuselage axis height above the ground with the gear down
export const NOSE_Z = 24.5;

// ---------------- sets ----------------
export type SetId = "sky" | "ramp" | "cock" | "shop" | "gimli" | "desert";
export const FUELER: V3 = [13.6, 0, 9.0];
export const CHECKER: V3 = [11.6, 0, 6.4];
export const TRUCK: V3 = [17.5, 0, 3.0];
export const TANKCARD: V3 = [13.2, 3.9, 1.2];
export const PILOT_L: V3 = [-0.36, 0, 0.0]; // captain (left seat; seats pulled in for the vertical frame)
export const PILOT_R: V3 = [0.36, 0, 0.0]; // first officer
export const SHOPKEEPER: V3 = [0.55, 0, -0.75];
export const KIDPOS: V3 = [-0.5, 0, 1.0];
export const SCALE: V3 = [-0.05, 1.0, 0.05]; // balance post foot on the counter top
export const PODIUM: V3 = [-15, 0, 30];
export const NOSE_FWD = 21; // nose contact point ahead of the fuselage reference (m)

// ---------------- story state ----------------
/** fan speed 1 (cruise) .. 0 (windmilling stop) per side, by set + time. Right engine stops first (it did). */
export const fanAt = (id: number, side: 1 | -1, t: number) => {
  if (id === 2) return lin([[2.3, 1], [3.5, 0.05]], t);
  if (id === 3) return 0.05;
  if (id === 6) return side > 0 ? lin([[12.5, 1], [13.6, 0.04]], t) : lin([[13.85, 1], [14.55, 0.04]], t);
  if (id === 12) return 0.04;
  if (id === 20) return 1;
  return 0;
};
/** cockpit screens: 1 = lit, 0 = dark; standby gauges always lit */
export const screensAt = (id: number, t: number): [number, number] => {
  if (id === 7) return [1, 1];
  if (id === 8) return [t < 17.45 ? 1 : 0, t < 17.95 ? 1 : 0];
  return [0, 0];
};
/** master-warning lights during the "bong" */
export const warnAt = (t: number) => (t > 16.4 && t < 21.0 ? 0.6 + 0.4 * Math.sign(Math.sin((t - 16.4) * 9)) : 0);
/** fuel in the tank card: fraction of what was needed (shot 10) */
export const fuelAt = (t: number) => lin([[21.6, 0.08], [24.6, 0.45]], t);
/** shop balance beam tilt (rad, + = the weight side goes down) */
export const beamAt = (t: number) => lin([[25.0, 0], [27.45, 0.04], [27.6, 0.32], [28.0, 0.27]], t);
/** glide: the cloud deck comes up toward the plane (the plane sinks) */
export const sinkAt = (t: number) => 26 * smooth((t - 28.0) / 4.5);

// ---- the landing at Gimli (shots 15-19): runway along z, the jet rolls toward -z ----
export const TD = 41.12; // touchdown ("zameen")
export const NOSE_DOWN = 42.6; // nose gear collapses, nose on the runway by 42.9 ("toota")
export const STOP = 45.0;
/** jet pose at Gimli: position of the fuselage axis below the wing root, pitch (+ = nose up), roll, yaw */
export const jetAt = (t: number): { p: V3; pitch: number; roll: number; yaw: number; gear: number } => {
  if (t < TD) {
    const u = clamp01((t - 37.6) / (TD - 37.6)); // approach (forward slip: banked, crabbed)
    const z = 300 + 560 * (1 - u), y = GH + 52 * (1 - u) ** 1.6;
    const slip = 1 - smooth((t - 40.3) / 0.8);
    return { p: [0, y, z], pitch: 0.035, roll: -0.21 * slip, yaw: Math.PI + 0.16 * slip, gear: 1 };
  }
  const u = clamp01((t - TD) / (STOP - TD)), z = 300 - 240 * (1 - (1 - u) ** 2);
  const k = smooth((t - NOSE_DOWN) / 0.3); // 0 = on the mains (flare), 1 = nose on the runway
  return { p: [0, GH, z], pitch: 0.03 * (1 - k) - 0.128 * k, roll: 0, yaw: Math.PI, gear: 1 };
};
/** world z of the nose contact point (the jet faces -z at Gimli) */
export const noseZ = (t: number) => jetAt(t).p[2] - NOSE_FWD;
export const noseOnGround = (t: number) => t > NOSE_DOWN + 0.25;
/** escape slides 0 (packed) .. 1 (inflated) */
export const slidesAt = (t: number) => smooth((t - 44.35) / 0.5);

// ---------------- shots ----------------
export type Light = "day" | "golden";
export type ShotDef = { id: number; a: number; b: number; light: Light; set: SetId; sunAz?: number; sunEl?: number };
export const SHOTS: ShotDef[] = [
  { id: 1, a: 0, b: 66, light: "day", set: "sky", sunAz: 100, sunEl: 35 },
  { id: 2, a: 66, b: 108, light: "day", set: "sky" },
  { id: 3, a: 108, b: 180, light: "day", set: "sky", sunAz: 120, sunEl: 40 },
  { id: 4, a: 180, b: 240, light: "day", set: "ramp" },
  { id: 5, a: 240, b: 366, light: "day", set: "ramp" },
  { id: 6, a: 366, b: 438, light: "day", set: "sky", sunAz: 110, sunEl: 40 },
  { id: 7, a: 438, b: 508, light: "day", set: "cock", sunAz: 160, sunEl: 30 },
  { id: 8, a: 508, b: 558, light: "day", set: "cock", sunAz: 20, sunEl: 25 },
  { id: 9, a: 558, b: 638, light: "day", set: "cock", sunAz: 160, sunEl: 30 },
  { id: 10, a: 638, b: 748, light: "day", set: "ramp" },
  { id: 11, a: 748, b: 843, light: "day", set: "shop" },
  { id: 12, a: 843, b: 975, light: "day", set: "sky", sunAz: 70, sunEl: 30 },
  { id: 13, a: 975, b: 1045, light: "golden", set: "cock", sunAz: 150, sunEl: 12 },
  { id: 14, a: 1045, b: 1160, light: "golden", set: "gimli" },
  { id: 15, a: 1160, b: 1218, light: "golden", set: "gimli", sunAz: 30, sunEl: 8 },
  { id: 16, a: 1218, b: 1300, light: "golden", set: "gimli", sunAz: 60, sunEl: 9 },
  { id: 17, a: 1300, b: 1330, light: "golden", set: "gimli", sunAz: 150, sunEl: 12 },
  { id: 18, a: 1330, b: 1386, light: "golden", set: "gimli" },
  { id: 19, a: 1386, b: 1450, light: "golden", set: "gimli", sunAz: 4, sunEl: 7 },
  { id: 20, a: 1450, b: 1526, light: "day", set: "sky", sunAz: 95, sunEl: 40 },
  { id: 21, a: 1526, b: 1608, light: "golden", set: "desert", sunAz: 35, sunEl: 10 },
  { id: 22, a: 1608, b: TOTAL, light: "golden", set: "desert" },
];
/** crossfades (frames) at place/time changes; a white 4-frame flash after the hook */
export const XFADE: Record<number, number> = { 10: 8, 11: 8, 12: 10, 13: 8, 14: 10, 20: 10, 21: 10 };
export const FLASH_AT = 180;

export const shotAt = (f: number) => SHOTS.find((s) => f >= s.a && f < s.b) ?? SHOTS[SHOTS.length - 1];
export const layersAt = (f: number): { id: number; alpha: number }[] => {
  for (const s of SHOTS) {
    const x = XFADE[s.id];
    if (x && f >= s.a - x / 2 && f < s.a + x / 2) return [{ id: s.id - 1, alpha: 1 }, { id: s.id, alpha: (f - (s.a - x / 2) + 1) / (x + 1) }];
  }
  return [{ id: shotAt(f).id, alpha: 1 }];
};

// ---------------- camera ----------------
export type Cam = { pos: V3; look: V3; fov: number; roll: number };
type Shot = Partial<Cam> & { pos: V3; look: V3 };
type Key = { f: number; dur?: number; cut?: boolean; s: (f: number) => Shot };
export const glide = (u: number) => { const x = clamp01(u); return x * x * x * (x * (6 * x - 15) + 10); };
const mix = (a: Cam, b: Cam, k: number): Cam => ({
  pos: a.pos.map((v, i) => v + (b.pos[i] - v) * k) as V3, look: a.look.map((v, i) => v + (b.look[i] - v) * k) as V3,
  fov: a.fov + (b.fov - a.fov) * k, roll: a.roll + (b.roll - a.roll) * k,
});
const full = (c: Shot): Cam => ({ fov: 40, roll: 0, ...c });
const run = (keys: Key[], f: number) => {
  let cur = full(keys[0].s(f));
  for (let i = 1; i < keys.length; i++) {
    const k = keys[i];
    if (f < k.f) break;
    cur = k.cut ? full(k.s(f)) : mix(cur, full(k.s(f)), glide((f - k.f) / (k.dur ?? 24)));
  }
  return cur;
};
const T = (f: number) => f / FPS;
/** creeping push-in factor (1 -> smaller): rate per frame, optional punch over n frames */
const pushK = (f: number, f0: number, rate: number, punch = 0, n = 35) => {
  const x = Math.max(0, f - f0);
  let s = rate * x;
  if (punch > rate) for (let i = 0; i < Math.min(x, n); i++) s += (punch - rate) * Math.max(0, Math.min(1, (i + 0.5) / 8, (n - i - 0.5) / 8));
  return Math.exp(-s);
};
const dolly = (pos: V3, look: V3, k: number, rest: Partial<Cam> = {}): Shot =>
  ({ pos: [look[0] + (pos[0] - look[0]) * k, look[1] + (pos[1] - look[1]) * k, look[2] + (pos[2] - look[2]) * k], look, ...rest });
const zoom = (pos: V3, look: V3, fov: number, k: number, rest: Partial<Cam> = {}): Shot =>
  ({ pos, look, fov: (360 / Math.PI) * Math.atan(Math.tan((fov * Math.PI) / 360) * k), ...rest });
const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
/** a camera travelling from p0 to p1 between frames f0..f1 (smootherstep), looking from l0 to l1 */
const travel = (f: number, f0: number, f1: number, p0: V3, p1: V3, l0: V3, l1: V3, fov0: number, fov1: number): Shot => {
  const u = glide((f - f0) / (f1 - f0));
  const L = (a: V3, b: V3) => a.map((v, i) => v + (b[i] - v) * u) as V3;
  return { pos: L(p0, p1), look: L(l0, l1), fov: fov0 + (fov1 - fov0) * u };
};

const [EX, EY, EZ] = ENG;
// 1 hook: the jet alone over the cloud sea
const S1a = (f: number) => zoom([-88, 22, -104], [2, -1, 4], 36, pushK(f, 0, 0.0034), { roll: -0.03 });
// 2 right engine CU, fan running down
const S2a = (f: number) => dolly([EX + 6.0, EY + 1.1, EZ + 9.5], [EX + 0.4, EY + 0.1, EZ + 0.8], pushK(f, 64, 0.003, 0.007, 30), { fov: 38, roll: 0.035 });
// 3 along the window row: faces in the windows
const S3a = (f: number) => dolly([8.2, 1.3, 9.5], [2.4, 0.75, 3.0], pushK(f, 106, 0.003), { fov: 40, roll: -0.03 });
// 4 the ramp at Ottawa, wide
const S4a = (f: number) => zoom([44, 5.2, 58], [7, 3.2, 0], 46, pushK(f, 178, 0.0025));
// 5 the fueler with his pad; widen as the captain passes
const S5a = (f: number) => dolly([10.7, 1.7, 13.4], [13.4, 1.42, 8.8], pushK(f, 240, 0.0028, 0.007, 30), { fov: 38 });
const S5b = (f: number) => dolly([7.0, 2.0, 18.5], [12.6, 1.6, 7.6], pushK(f, 322, 0.0022), { fov: 44, roll: 0.03 });
// 6 from the cabin windows: right engine stops, cut, left engine stops
const S6a = (f: number) => dolly([3.3, -1.0, 13.5], [EX, EY, EZ], pushK(f, 366, 0.0025, 0.006, 30), { fov: 42, roll: 0.04 });
const S6b = (f: number) => dolly([-3.3, -1.0, 13.5], [-EX, EY, EZ], pushK(f, 413, 0.003, 0.007, 24), { fov: 40, roll: -0.04 });
// 7-9 cockpit: pilots from the panel, the screens, the faces
const S7a = (f: number) => dolly([0, 1.62, 2.06], [0, 1.08, -0.2], pushK(f, 436, 0.0025, 0.006, 30), { fov: 54 });
const S8a = (f: number) => dolly([0.02, 1.25, 0.35], [0, 0.88, 1.35], pushK(f, 508, 0.003), { fov: 50, roll: 0.03 });
const S9a = (f: number) => dolly([0, 1.58, 2.02], [0, 1.16, 0.0], pushK(f, 558, 0.0035), { fov: 50 });
// 10 back at the ramp: the tank card filling (not enough)
const S10a = (f: number) => dolly([8.6, 2.3, 14.0], [12.8, 2.6, 2.6], pushK(f, 636, 0.0028, 0.006, 30), { fov: 44, roll: -0.03 });
// 11 the kirana shop: aata on the balance
const S11a = (f: number) => dolly([-0.2, 1.4, 5.0], [0.0, 0.98, 0.0], pushK(f, 746, 0.0025, 0.008, 28), { fov: 44 });
// 12 the silent glide, slow orbit under the wing line
const S12a = (f: number) => {
  const a = -0.95 + 0.35 * glide((f - 840) / 135), r = 52 * pushK(f, 840, 0.0012);
  return { pos: [Math.sin(a) * r, -5 + 3 * glide((f - 840) / 135), Math.cos(a) * r] as V3, look: [0, -1, 2] as V3, fov: 42, roll: 0.03 };
};
// 13 the first officer remembers Gimli
const S13a = (f: number) => dolly([-0.12, 1.55, 1.85], [0.22, 1.35, 0.0], pushK(f, 972, 0.003), { fov: 44, roll: -0.03 });
// 14 Gimli from the air, crane down to the runway full of cars and tents
const S14a = (f: number) => travel(f, 1045, 1150, [-95, 60, 190], [-38, 14, 70], [12, 0, 0], [14, 2, -40], 44, 42);
// 15 low on the runway: race cars zip past, the jet tiny in the sky behind
const S15a = (f: number) => dolly([23.5, 1.1, -20], [8, 2.2, 80], pushK(f, 1160, 0.0025), { fov: 44, roll: 0.03 });
// 16 the touchdown, panning with the jet (look target follows it)
const S16a = (f: number): Shot => { const j = jetAt(T(f)); return { pos: [-52, 2.4, 140], look: [j.p[0], j.p[1] - 1.5, j.p[2] + 4], fov: 40 }; };
// 17 sparks under the nose, travelling with it
const S17a = (f: number): Shot => {
  const nz = noseZ(T(f));
  return { pos: [-15, 2.3, nz - 10], look: [-1.5, 0.9, nz + 4], fov: 42, roll: 0.04 };
};
// 18 wide: stopped, slides out, everybody off
const S18a = (f: number) => zoom([-40, 6.5, -6], [0, 3.0, 64], 44, pushK(f, 1330, 0.0022));
// 19 slow push on the nose resting on the runway, backlit
const S19a = (f: number) => dolly([-17, 2.3, 16], [0, 1.6, 42], pushK(f, 1386, 0.003), { fov: 40, roll: -0.025 });
// 20 twenty-five more years in the air
const S20a = (f: number) => zoom([64, 15, 78], [0, 0, 0], 40, pushK(f, 1446, 0.0025), { roll: 0.03 });
// 21 the auction in the desert lot
const S21a = (f: number) => dolly([-22, 1.9, 42], [-15, 1.7, 30], pushK(f, 1522, 0.0025, 0.006, 30), { fov: 46 });
// 22 alone: crane out to the hook's framing
const S22a = (f: number) => travel(f, 1608, 1722, [-36, 4.5, 64], [-112, 34, 170], [0, 3.5, 0], [0, 2.5, 0], 40, 38);

const CAMS: Record<number, Key[]> = {
  1: [{ f: 0, s: S1a }],
  2: [{ f: 66, s: S2a }],
  3: [{ f: 108, s: S3a }],
  4: [{ f: 180, s: S4a }],
  5: [{ f: 240, s: S5a }, { f: 322, cut: true, s: S5b }],
  6: [{ f: 366, s: S6a }, { f: 413, cut: true, s: S6b }],
  7: [{ f: 438, s: S7a }],
  8: [{ f: 508, s: S8a }],
  9: [{ f: 558, s: S9a }],
  10: [{ f: 634, s: S10a }],
  11: [{ f: 744, s: S11a }],
  12: [{ f: 838, s: S12a }],
  13: [{ f: 971, s: S13a }],
  14: [{ f: 1040, s: S14a }],
  15: [{ f: 1160, s: S15a }],
  16: [{ f: 1218, s: S16a }],
  17: [{ f: 1300, s: S17a }],
  18: [{ f: 1330, s: S18a }],
  19: [{ f: 1386, s: S19a }],
  20: [{ f: 1445, s: S20a }],
  21: [{ f: 1521, s: S21a }],
  22: [{ f: 1608, s: S22a }],
};

// impact kicks: second engine out, the bong, the balance drop, the nose, the sparks, the gavel
const KICKS: [number, number][] = [[13.88, 0.8], [16.42, 1.0], [23.77, 0.4], [27.52, 0.8], [42.89, 1.2], [43.48, 0.8], [53.2, 0.6]];
export const kickAt = (t: number) => {
  let a = 0;
  for (const [t0, g] of KICKS) {
    const n = Math.floor((t - t0) * FPS + 1e-6);
    if (n >= 0 && n < 7) a += g * (n % 2 ? -1 : 1) * (1 - n / 7) ** 1.5;
  }
  return a;
};
export const camAt = (id: number, f: number): Cam => {
  const c = run(CAMS[id], f), a = kickAt(T(f));
  if (!a) return c;
  const d: V3 = [c.look[0] - c.pos[0], c.look[1] - c.pos[1], c.look[2] - c.pos[2]];
  const L = Math.hypot(...d), h = Math.hypot(d[0], d[2]) || 1;
  const m = (3 / 640) * Math.tan((c.fov * Math.PI) / 360) * L * a;
  return { ...c, look: [c.look[0] - (d[2] / h) * m, c.look[1] + 0.6 * m, c.look[2] + (d[0] / h) * m], roll: c.roll + a * 0.004 };
};
export { add };

// ---------------- lens ----------------
export type Dof = { f: number; dur?: number; cInf: number; focus?: (f: number) => V3 };
export const DOF: Dof[] = [
  { f: 0, cInf: 0 }, // hook wide
  { f: 66, cInf: 13 }, // engine CU
  { f: 108, cInf: 11 }, // window faces
  { f: 180, cInf: 0 }, // ramp wide
  { f: 240, cInf: 11, focus: () => [FUELER[0], 1.6, FUELER[2]] },
  { f: 322, cInf: 8, focus: () => [FUELER[0], 1.6, FUELER[2]] },
  { f: 366, cInf: 7 }, // engine from the window
  { f: 438, cInf: 11, focus: () => [0, 1.25, 0.15] }, // pilots
  { f: 508, cInf: 12 }, // screens
  { f: 558, cInf: 13, focus: () => [0, 1.25, 0.15] },
  { f: 638, cInf: 10 }, // tank card
  { f: 748, cInf: 11 }, // shop
  { f: 843, cInf: 0 }, // glide
  { f: 975, cInf: 12, focus: () => [PILOT_R[0], 1.25, PILOT_R[2]] },
  { f: 1045, cInf: 0 }, // aerial
  { f: 1160, cInf: 6 },
  { f: 1218, cInf: 0 },
  { f: 1300, cInf: 9 },
  { f: 1330, cInf: 0 },
  { f: 1386, cInf: 7 },
  { f: 1450, cInf: 0 },
  { f: 1526, cInf: 8, focus: () => [PODIUM[0], 1.6, PODIUM[2]] },
  { f: 1608, cInf: 0 },
];
export const dofAt = (f: number) => {
  let i = 0; while (i + 1 < DOF.length && f >= DOF[i + 1].f) i++;
  const d = DOF[i], p = DOF[Math.max(0, i - 1)];
  const k = d.dur ? Math.min(1, (f - d.f) / d.dur) : 1;
  // user note (2026-11-20, Howrah): scenes looked blurry -> only a light background softening (max 3.5 px at 1080)
  return { cInf: Math.min(3.5, 0.25 * (p.cInf + (d.cInf - p.cInf) * k)), focus: d.focus };
};

/** near framing objects: none in this short (build.ts kitClone has no Kenney kit here) */
export type Fg = { a: number; b: number; kit: string; pos: V3; s?: number; yaw?: number };
export const FOREGROUND: Fg[] = [];
