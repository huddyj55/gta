// Builds merged static geometry from simple pieces. Everything carries a colour, a surface layer, shade and a seed.
import * as THREE from 'three';
import { L } from '../gfx/surface.js';
import { clamp } from '../lib/util.js';
const cc = {}; export const hex = c => typeof c === 'string' ? (cc[c] ??= [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16))) : c;
export const shade = (c, k) => hex(c).map(v => clamp(v * k, 0, 255));

export class Mesher {
  constructor(n = 512) { this.n = 0; this.m = 0; this.cap(n); this.ox = this.oy = this.oz = 0; this.c = 1; this.s = 0; this.mirror = 1; this.seed = 0; }
  cap(n) { const g = (A, o, k) => { const a = new A(n * k); if (o) a.set(o); return a; }; this.P = g(Float32Array, this.P, 3); this.N = g(Int8Array, this.N, 4); this.C = g(Uint8Array, this.C, 4); this.K = g(Uint8Array, this.K, 4); this.T = g(Int16Array, this.T, 2); this.I = this.I && this.I.length >= n * 3 ? this.I : g(Uint32Array, this.I, 3); this.max = n; }
  at(x, y, z, yaw = 0) { this.ox = x; this.oy = y; this.oz = z; this.c = Math.cos(yaw); this.s = Math.sin(yaw); if (this.e) { this.e.at(x, y, z, yaw); } return this; }
  v(x, y, z, nx, ny, nz, l, col, u, v, ao = 1, fl = 0) {
    if (this.n >= this.max - 1) this.cap(this.max * 2); const i = this.n++, a = i * 3, b = i * 4, { c, s } = this; this.P[a] = this.ox + x * c + z * s; this.P[a + 1] = this.oy + y; this.P[a + 2] = this.oz - x * s + z * c;
    this.N[b] = (nx * c + nz * s) * 127; this.N[b + 1] = ny * 127; this.N[b + 2] = (-nx * s + nz * c) * 127; this.C[b] = col[0]; this.C[b + 1] = col[1]; this.C[b + 2] = col[2]; this.C[b + 3] = 255; this.K[b] = l; this.K[b + 1] = ao * 255; this.K[b + 2] = this.seed * 255; this.K[b + 3] = fl; this.T[i * 2] = clamp(u * 128, -32767, 32767); this.T[i * 2 + 1] = clamp(v * 128, -32767, 32767); return i;
  }
  tri(a, b, c) { if (this.m > this.I.length - 3) { const o = this.I; this.I = new Uint32Array(o.length * 2); this.I.set(o); } this.I[this.m++] = a; this.I[this.m++] = b; this.I[this.m++] = c; }
  /** Four corners counter-clockwise from outside. uv in metres, or [u0,v0,u1,v1]. */
  quad(a, b, c, d, layer, col, o = {}) {
    col = hex(col); const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], wx = d[0] - a[0], wy = d[1] - a[1], wz = d[2] - a[2]; const px = c[0] - a[0], py = c[1] - a[1], pz = c[2] - a[2], qx = d[0] - b[0], qy = d[1] - b[1], qz = d[2] - b[2]; let nx = py * qz - pz * qy, ny = pz * qx - px * qz, nz = px * qy - py * qx; const q = 1 / (Math.hypot(nx, ny, nz) || 1); nx *= q; ny *= q; nz *= q; const l = L[layer], W = Math.hypot(ux, uy, uz), H = Math.hypot(wx, wy, wz), [u0, v0, u1, v1] = o.uv || [0, 0, W, H], ao = o.ao ?? 1, at = o.aoTop ?? ao, f = o.fl || 0;
    const i = this.v(...a, nx, ny, nz, l, col, u0, v0, ao, f); this.v(...b, nx, ny, nz, l, col, u1, v0, ao, f); this.v(...c, nx, ny, nz, l, col, u1, v1, at, f); this.v(...d, nx, ny, nz, l, col, u0, v1, at, f); this.tri(i, i + 1, i + 2); this.tri(i, i + 2, i + 3); return this;
  }
  /** Axis box in local space. skip: string of faces to leave out, from "xXyYzZ" (lower case is the negative side). */
  box(x0, y0, z0, x1, y1, z1, layer, col, o = {}) {
    const k = o.skip || '', q = { ao: o.ao, aoTop: o.aoTop, fl: o.fl }, top = o.top || layer, tc = o.topCol || col, h = y1 - y0, u = o.u || 0, vv = o.v ?? 0, U = (a, b, c = vv, d = vv + h) => ({ ...q, uv: [a, c, b, d] });
    if (!k.includes('Z')) this.quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], layer, col, U(u + x0, u + x1)); if (!k.includes('z')) this.quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0], layer, col, U(u - x1, u - x0)); if (!k.includes('X')) this.quad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], layer, col, U(u - z1, u - z0)); if (!k.includes('x')) this.quad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], layer, col, U(u + z0, u + z1));
    if (!k.includes('Y')) this.quad([x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0], top, tc, { ...q, ao: q.aoTop ?? q.ao, uv: [x0, z0, x1, z1] }); if (!k.includes('y')) this.quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], layer, col, { ...q, ao: (q.ao ?? 1) * .6, uv: [x0, z0, x1, z1] }); return this;
  }
  /** Turned shape around the local y axis. prof: [[radius, y], ...] bottom to top. */
  lathe(cx, cy, cz, prof, n, layer, col, o = {}) {
    col = hex(col); const l = L[layer], a0 = o.a0 || 0, a1 = o.a1 ?? Math.PI * 2, sx = o.sx || 1, sz = o.sz || 1; for (let j = 0; j < prof.length - 1; j++) { const [r0, y0] = prof[j], [r1, y1] = prof[j + 1]; if (o.flat || j === 0 || true) { const dr = r1 - r0, dy = y1 - y0, q = 1 / (Math.hypot(dr, dy) || 1), s = this.n; for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * i / n, x = Math.sin(a), z = Math.cos(a), nn = [x * dy * q / sx, -dr * q, z * dy * q / sz], u = a * Math.max(r0, r1, .2) * (o.us || 1); this.v(cx + x * r0 * sx, cy + y0, cz + z * r0 * sz, ...nn, l, col, u, y0, o.ao ?? 1, o.fl || 0); this.v(cx + x * r1 * sx, cy + y1, cz + z * r1 * sz, ...nn, l, col, u, y1 + (dy === 0 ? dr : 0), o.ao ?? 1, o.fl || 0); } for (let i = 0; i < n; i++) { const k = s + i * 2; this.tri(k, k + 2, k + 3); this.tri(k, k + 3, k + 1); } } } return this;
  }
  /** Round bar between two points. */
  rod(a, b, r, layer, col, n = 5, o = {}) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], len = Math.hypot(...d); if (len < 1e-3) return this; const z = d.map(v => v / len), h = Math.abs(z[1]) > .9 ? [1, 0, 0] : [0, 1, 0]; let x = [h[1] * z[2] - h[2] * z[1], h[2] * z[0] - h[0] * z[2], h[0] * z[1] - h[1] * z[0]]; const q = 1 / Math.hypot(...x); x = x.map(v => v * q); const y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]], s = this.n, l = L[layer]; col = hex(col); const r2 = o.r2 ?? r;
    for (let i = 0; i <= n; i++) { const t = i / n * Math.PI * 2, c = Math.cos(t), e = Math.sin(t), m = [0, 1, 2].map(k => x[k] * c + y[k] * e); this.v(a[0] + m[0] * r, a[1] + m[1] * r, a[2] + m[2] * r, ...m, l, col, t * r, 0, o.ao ?? 1, o.fl || 0); this.v(b[0] + m[0] * r2, b[1] + m[1] * r2, b[2] + m[2] * r2, ...m, l, col, t * r, len, o.ao ?? 1, o.fl || 0); } for (let i = 0; i < n; i++) { const k = s + i * 2; this.tri(k, k + 2, k + 3); this.tri(k, k + 3, k + 1); } return this;
  }
  /** Surface from a grid of points: rows[j][i] = [x,y,z]. Smooth normals. */
  sheet(rows, layer, col, o = {}) {
    const m = rows.length, n = rows[0].length, s = this.n, l = L[layer]; col = hex(col); const g = (j, i) => rows[o.closeV ? (j + m) % m : clamp(j, 0, m - 1)][o.closeU ? (i + n) % n : clamp(i, 0, n - 1)]; let vL = 0;
    for (let j = 0; j < m; j++) { let u = 0; for (let i = 0; i < n; i++) { const p = g(j, i), a = g(j, i - 1), b = g(j, i + 1), c = g(j - 1, i), d = g(j + 1, i), e = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], f = [d[0] - c[0], d[1] - c[1], d[2] - c[2]]; let N = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]]; const q = (o.flip ? -1 : 1) / (Math.hypot(...N) || 1); N = N.map(v => v * q); if (i) { const w = g(j, i - 1); u += Math.hypot(p[0] - w[0], p[1] - w[1], p[2] - w[2]); } this.v(...p, ...N, l, o.colors ? hex(o.colors(j, i)) : col, u, vL, o.ao ?? 1, o.fl || 0); } if (j < m - 1) { const p = rows[j][0], w = rows[j + 1][0]; vL += Math.hypot(p[0] - w[0], p[1] - w[1], p[2] - w[2]); } }
    for (let j = 0; j < m - 1; j++) for (let i = 0; i < n - 1; i++) { const a = s + j * n + i; if (o.flip) { this.tri(a, a + n, a + n + 1); this.tri(a, a + n + 1, a + 1); } else { this.tri(a, a + 1, a + n + 1); this.tri(a, a + n + 1, a + n); } } return this;
  }
  geometry() {
    const n = this.n, g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(this.P.slice(0, n * 3), 3)); g.setAttribute('normal', new THREE.BufferAttribute(this.N.slice(0, n * 4), 4, true)); g.setAttribute('aC', new THREE.BufferAttribute(this.C.slice(0, n * 4), 4, true)); g.setAttribute('aK', new THREE.BufferAttribute(this.K.slice(0, n * 4), 4)); const t = new Float32Array(n * 2); for (let i = 0; i < n * 2; i++) t[i] = this.T[i] / 128; g.setAttribute('aU', new THREE.BufferAttribute(t, 2)); g.setIndex(new THREE.BufferAttribute(n > 65535 ? this.I.slice(0, this.m) : Uint16Array.from(this.I.subarray(0, this.m)), 1)); g.computeBoundingSphere(); return g;
  }
}
export const kitDepth = new THREE.MeshDepthMaterial({ side: THREE.DoubleSide });
export function kitMesh(m, mat, { cast = 0, receive = true, main = true } = {}) { const o = new THREE.Mesh(m.geometry ? m.geometry() : m, mat); o.castShadow = cast > 0; o.receiveShadow = receive; o.layers.mask = (main ? 1 : 0) | cast; o.matrixAutoUpdate = false; if (cast) o.customDepthMaterial = kitDepth; return o; }
