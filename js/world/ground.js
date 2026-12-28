// Terrain, streets and every "how high is the ground here" question.
import { clamp, lerp, smooth, fbm2, noise2 } from '../lib/util.js';
import { DOMAIN, COAST, NODES, ROADS, TYPES } from './layout.js';

const { x0, z0, cell } = DOMAIN; export const NX = (DOMAIN.x1 - x0) / cell + 1, NZ = (DOMAIN.z1 - z0) / cell + 1, NN = NX * NZ;
export const inPoly = (p, x, z) => { let r = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const a = p[i], b = p[j]; if ((a[1] > z) !== (b[1] > z) && x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]) r = !r; } return r; };

function spline(pts, step = 3) {               // centripetal Catmull-Rom through the nodes
  const out = [], at = [0], P = i => i < 0 ? [2 * pts[0][0] - pts[1][0], 2 * pts[0][1] - pts[1][1]] : i >= pts.length ? [2 * pts.at(-1)[0] - pts.at(-2)[0], 2 * pts.at(-1)[1] - pts.at(-2)[1]] : pts[i];
  for (let i = 0; i < pts.length - 1; i++) {
    const [a, b, c, d] = [P(i - 1), P(i), P(i + 1), P(i + 2)], k = (p, q) => Math.max(.001, Math.hypot(p[0] - q[0], p[1] - q[1]) ** .5), t1 = k(a, b), t2 = t1 + k(b, c), t3 = t2 + k(c, d), n = Math.max(2, Math.round(Math.hypot(c[0] - b[0], c[1] - b[1]) / step));
    for (let j = 0; j < n; j++) { const t = lerp(t1, t2, j / n), r = [0, 1].map(q => { const A1 = (t1 - t) / t1 * a[q] + t / t1 * b[q], A2 = (t2 - t) / (t2 - t1) * b[q] + (t - t1) / (t2 - t1) * c[q], A3 = (t3 - t) / (t3 - t2) * c[q] + (t - t2) / (t3 - t2) * d[q], B1 = (t2 - t) / t2 * A1 + t / t2 * A2, B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3; return (t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2; }); out.push(r); }
    at.push(out.length);
  }
  out.push(pts.at(-1).slice()); return { pts: out, at };
}

export class Ground {
  constructor() {
    this.H = new Float32Array(NN); this.D = new Float32Array(NN).fill(99); this.SW = new Float32Array(NN); this.RT = new Uint8Array(NN); this.C = new Float32Array(NN); this.CK = new Uint8Array(NN); this.platforms = [];
    this.coast(); this.roadsUp(); this.shape(); this.fine(); this.normals();
  }
  coast() {
    const land = [...COAST.map(c => [c[0], c[1]]), [1100, -3000], [-900, -3000]], K = { quay: 0, beach: 1, rock: 2 }, { C, CK } = this;
    for (let k = 0, j = 0; j < NZ; j++) for (let i = 0; i < NX; i++, k++) {
      const x = x0 + i * cell, z = z0 + j * cell; let best = 1e9, kind = 2;
      for (let s = 0; s < COAST.length - 1; s++) { const a = COAST[s], b = COAST[s + 1], dx = b[0] - a[0], dz = b[1] - a[1], t = clamp(((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz)), d = (x - a[0] - t * dx) ** 2 + (z - a[1] - t * dz) ** 2; if (d < best) { best = d; kind = K[a[2]]; } }
      C[k] = Math.sqrt(best) * (inPoly(land, x, z) ? 1 : -1); CK[k] = kind;
    }
  }
  /** Untouched land before roads are cut into it. */
  base(x, z, c, kind) {
    const g = (cx, cz, sx, sz, h) => h * Math.exp(-(((x - cx) / sx) ** 2 + ((z - cz) / sz) ** 2)), n = fbm2(x * .011 + 40, z * .011 + 9, 4) - .5;
    let h = 2.6 + smooth(20, 260, c) * 9 + g(-110, -300, 165, 135, 25) + g(420, -520, 235, 180, 74) + g(650, -390, 160, 160, 34) + g(700, 215, 105, 130, 21) + g(-560, -420, 190, 150, 46);
    h += smooth(-500, -860, z + n * 60) * 170 * (.6 + fbm2(x * .004, z * .004 + 3, 4)) + smooth(-640, -860, x + n * 40) * smooth(40, -60, z) * 90; h += n * smooth(6, 60, h) * 16;
    if (kind === 0) return c > -7 ? lerp(2.4, h, smooth(8, 60, c)) : -7;
    if (kind === 1) return c > 0 ? lerp(.1 + c * .085 + smooth(24, 38, c) * 1.3, Math.max(h, 4.7), smooth(30, 70, c)) : Math.max(-9, c * .075 - .05);
    return c > 0 ? Math.min(h, .6 + c * .85 + n * 5) : Math.max(-11, -.6 + c * .55 + n * 2);
  }
  roadsUp() {
    const key = {}; this.roads = ROADS.map((r, id) => { const s = spline(r.n.map(n => NODES[n])); return { ...r, id, T: TYPES[r.type], pts: s.pts, at: s.at, h: null }; });
    for (const r of this.roads) { r.h = r.pts.map(([x, z]) => { const i = this.idx(x, z); return this.base(x, z, this.C[i], this.CK[i]); }); r.w = r.h.slice(); r.n.forEach((n, i) => (key[n] ??= []).push([r, r.at[i]])); }
    const P = (n, h) => key[n]?.forEach(([r, i]) => { r.h[i] = h; r.pin = r.pin || {}; r.pin[i] = h; });
    for (const n of ['F1', 'F2']) P(n, 2.5); for (const n of ['K1', 'K2', 'K3', 'G1']) P(n, 2.5); for (const n of ['W1', 'W2', 'W3', 'Wb', 'I3', 'I2']) P(n, 2.9); P('L1', 3.4); for (const n of ['L2', 'L3', 'L4', 'L5', 'L6']) P(n, 4.6); P('L7', 5.4); P('I0', 3.4); P('I1', 3.2);
    for (let it = 0; it < 700; it++) {          // settle grades, keep junctions level
      for (const r of this.roads) { const h = r.h, w = r.w, m = h.length - 1, p = r.h.slice(); for (let i = 1; i < m; i++) p[i] = (h[i - 1] + h[i + 1]) * .4925 + w[i] * .015; if (!r.pin?.[0]) p[0] = lerp(h[1], w[0], .06); if (!r.pin?.[m]) p[m] = lerp(h[m - 1], w[m], .06); if (r.pin) for (const i in r.pin) p[i] = r.pin[i]; r.h = p; }
      for (const n in key) { const l = key[n]; if (l.length > 1) { let s = 0; for (const [r, i] of l) s += r.h[i]; s /= l.length; for (const [r, i] of l) r.h[i] = s; } }
    }
    this.nodeRoads = key; for (const r of this.roads) { r.s = [0]; for (let i = 1; i < r.pts.length; i++) r.s.push(r.s[i - 1] + Math.hypot(r.pts[i][0] - r.pts[i - 1][0], r.pts[i][1] - r.pts[i - 1][1])); r.len = r.s.at(-1); }
  }
  idx(x, z) { return clamp(Math.round((z - z0) / cell), 0, NZ - 1) * NX + clamp(Math.round((x - x0) / cell), 0, NX - 1); }
  shape() {
    const a = new Float32Array(NN).fill(1e9), ra = new Int16Array(NN).fill(-1), b = new Float32Array(NN).fill(1e9), ha = new Float32Array(NN), sum = new Float32Array(NN), sw = new Float32Array(NN), best = new Float32Array(NN), bestH = new Float32Array(NN), R = 34, types = Object.keys(TYPES);
    for (const r of this.roads) {
      best.fill(1e9); const touched = [];
      for (let s = 0; s < r.pts.length - 1; s++) {
        const p = r.pts[s], q = r.pts[s + 1], dx = q[0] - p[0], dz = q[1] - p[1], L = dx * dx + dz * dz, i0 = Math.max(0, Math.floor((Math.min(p[0], q[0]) - R - x0) / cell)), i1 = Math.min(NX - 1, Math.ceil((Math.max(p[0], q[0]) + R - x0) / cell)), j0 = Math.max(0, Math.floor((Math.min(p[1], q[1]) - R - z0) / cell)), j1 = Math.min(NZ - 1, Math.ceil((Math.max(p[1], q[1]) + R - z0) / cell));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { const x = x0 + i * cell, z = z0 + j * cell, t = clamp(((x - p[0]) * dx + (z - p[1]) * dz) / L), d = Math.hypot(x - p[0] - t * dx, z - p[1] - t * dz), k = j * NX + i; if (d < best[k]) { if (best[k] > 1e8) touched.push(k); best[k] = d; bestH[k] = lerp(r.h[s], r.h[s + 1], t); } }
      }
      for (const k of touched) {
        const e = best[k] - r.T.hw, out = Math.max(0, e - r.T.sw - 1), w = (e < r.T.sw + 1 ? 60 : 1) * Math.max(0, 1 - out / (R - r.T.hw - 1)) ** 2 / (1 + out * .12); sum[k] += w; ha[k] += w * bestH[k];
        if (e < a[k]) { b[k] = a[k]; a[k] = e; ra[k] = r.id; } else if (e < b[k]) b[k] = e;
      }
    }
    for (let k = 0, j = 0; j < NZ; j++) for (let i = 0; i < NX; i++, k++) {
      const x = x0 + i * cell, z = z0 + j * cell, h0 = this.base(x, z, this.C[k], this.CK[k]); let h = h0;
      if (sum[k] > 0 && this.C[k] > (this.CK[k] ? 0 : -8)) { const w = Math.min(1, sum[k] * 1.6), hr = ha[k] / sum[k]; h = lerp(h0, hr, this.CK[k] === 1 ? w * smooth(24, 34, this.C[k]) : w); }
      this.H[k] = h;
      if (ra[k] >= 0) { const T = this.roads[ra[k]].T, q = 3.6, m = Math.max(q - Math.abs(a[k] - b[k]), 0) / q; this.D[k] = b[k] < 90 ? a[k] - m * m * q * .28 : a[k]; this.SW[k] = T.sw; this.RT[k] = types.indexOf(this.roads[ra[k]].type) + 1; }
    }
    this.types = types;
  }
  /** Kerb distances on a 2 m grid close to streets, so corners come out round. */
  fine() {
    const c = 2, W = this.FX = (NX - 1) * 2 + 1, Hh = this.FZ = (NZ - 1) * 2 + 1, n = W * Hh, a = new Float32Array(n).fill(99), b = new Float32Array(n).fill(99), id = new Int16Array(n).fill(-1), best = new Float32Array(n).fill(1e9), sw = this.FS = new Float32Array(n);
    for (const r of this.roads) {
      const R = r.T.hw + r.T.sw + 5, tk = [];
      for (let s = 0; s < r.pts.length - 1; s++) { const p = r.pts[s], q = r.pts[s + 1], dx = q[0] - p[0], dz = q[1] - p[1], L = dx * dx + dz * dz, i0 = Math.max(0, Math.floor((Math.min(p[0], q[0]) - R - x0) / c)), i1 = Math.min(W - 1, Math.ceil((Math.max(p[0], q[0]) + R - x0) / c)), j0 = Math.max(0, Math.floor((Math.min(p[1], q[1]) - R - z0) / c)), j1 = Math.min(Hh - 1, Math.ceil((Math.max(p[1], q[1]) + R - z0) / c)); for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { const x = x0 + i * c, z = z0 + j * c, t = clamp(((x - p[0]) * dx + (z - p[1]) * dz) / L), d = Math.hypot(x - p[0] - t * dx, z - p[1] - t * dz), k = j * W + i; if (d < best[k]) { if (best[k] > 1e8) tk.push(k); best[k] = d; } } }
      for (const k of tk) { const e = best[k] - r.T.hw; best[k] = 1e9; if (e < a[k]) { b[k] = a[k]; a[k] = e; id[k] = r.id; } else if (e < b[k]) b[k] = e; }
    }
    const D = this.FD = a; this.FR = id; for (let k = 0; k < n; k++) { if (id[k] < 0) { const i = k % W, j = (k / W) | 0; a[k] = Math.max(6, this.D[(j >> 1) * NX + (i >> 1)]); sw[k] = this.SW[(j >> 1) * NX + (i >> 1)]; continue; } sw[k] = this.roads[id[k]].T.sw; if (b[k] < 90) { const q = 4.2, m = Math.max(q - Math.abs(a[k] - b[k]), 0) / q; a[k] -= m * m * q * .30; } }
    let u = sw.slice(), v = new Float32Array(n); for (let it = 0; it < 3; it++) { v.set(u); for (let j = 1; j < Hh - 1; j++) for (let i = 1; i < W - 1; i++) { const k = j * W + i; v[k] = (u[k] * 2 + u[k - 1] + u[k + 1] + u[k - W] + u[k + W]) / 6; } [u, v] = [v, u]; } this.FSs = u;
  }
  /** Signed distance to the edge of one particular street. */
  edgeOf(r, x, z) { let b = 1e9; for (let s = 0; s < r.pts.length - 1; s++) { const p = r.pts[s], q = r.pts[s + 1], dx = q[0] - p[0], dz = q[1] - p[1], t = clamp(((x - p[0]) * dx + (z - p[1]) * dz) / (dx * dx + dz * dz)), d = (x - p[0] - t * dx) ** 2 + (z - p[1] - t * dz) ** 2; if (d < b) b = d; } return Math.sqrt(b) - r.T.hw; }
  bilF(A, x, z) { const W = this.FX, u = clamp((x - x0) / 2, 0, W - 1.001), v = clamp((z - z0) / 2, 0, this.FZ - 1.001), i = u | 0, j = v | 0, f = u - i, g = v - j, k = j * W + i; return (A[k] * (1 - f) + A[k + 1] * f) * (1 - g) + (A[k + W] * (1 - f) + A[k + W + 1] * f) * g; }
  normals() {
    const n = this.Nm = new Float32Array(NN * 3), H = this.H; for (let j = 0; j < NZ; j++) for (let i = 0; i < NX; i++) { const k = j * NX + i, l = H[j * NX + Math.max(0, i - 1)], r = H[j * NX + Math.min(NX - 1, i + 1)], u = H[Math.max(0, j - 1) * NX + i], d = H[Math.min(NZ - 1, j + 1) * NX + i], x = (l - r) / (2 * cell), z = (u - d) / (2 * cell), q = 1 / Math.hypot(x, 1, z); n[k * 3] = x * q; n[k * 3 + 1] = q; n[k * 3 + 2] = z * q; }
  }
  bil(A, x, z) { const u = clamp((x - x0) / cell, 0, NX - 1.001), v = clamp((z - z0) / cell, 0, NZ - 1.001), i = u | 0, j = v | 0, f = u - i, g = v - j, k = j * NX + i; return (A[k] * (1 - f) + A[k + 1] * f) * (1 - g) + (A[k + NX] * (1 - f) + A[k + NX + 1] * f) * g; }
  raw(x, z) { return this.bil(this.H, x, z); }
  /** Signed distance to the nearest kerb; negative on the carriageway. */
  road(x, z) { return this.bilF(this.FD, x, z); }
  pave(x, z) { return this.FS[Math.round((z - z0) / 2) * this.FX + Math.round((x - x0) / 2)] || 0; }
  coastAt(x, z) { return this.bil(this.C, x, z); }
  land(x, z) { const k = this.idx(x, z), c = this.bil(this.C, x, z); if (this.CK[k] === 0 && c < 0) return -4; let h = this.bil(this.H, x, z); if (this.SW[k] > .5) h += .14 * smooth(-.05, .1, this.bilF(this.FD, x, z)); return h; }
  /** Highest walkable surface not above y + step. */
  height(x, z, y = 1e9, step = 1.1) { let h = this.land(x, z); for (const p of this.platforms) { if (x < p.x0 || x > p.x1 || z < p.z0 || z > p.z1) continue; const t = p.at ? p.at(x, z) : p.y; if (t !== null && t > h && t <= y + step) h = t; } return h; }
  normal(x, z, out) { const e = 1.2, a = this.raw(x - e, z) - this.raw(x + e, z), b = this.raw(x, z - e) - this.raw(x, z + e); return out.set(a, 2 * e, b).normalize(); }
  near(x, z, max = 40) {                       // nearest point on any street
    let best = max * max, R = null; for (const r of this.roads) for (let i = 0; i < r.pts.length - 1; i++) { const p = r.pts[i]; if (Math.abs(p[0] - x) > max + 4 || Math.abs(p[1] - z) > max + 4) continue; const q = r.pts[i + 1], dx = q[0] - p[0], dz = q[1] - p[1], t = clamp(((x - p[0]) * dx + (z - p[1]) * dz) / (dx * dx + dz * dz)), d = (x - p[0] - t * dx) ** 2 + (z - p[1] - t * dz) ** 2; if (d < best) { best = d; R = { road: r, i, t, x: p[0] + t * dx, z: p[1] + t * dz, dx, dz, d: Math.sqrt(d) }; } } return R;
  }
}
