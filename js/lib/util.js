// Small maths helpers used everywhere.
export const TAU = Math.PI * 2;
export const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
export const lerp = (a, b, t) => a + (b - a) * t;
export const inv = (a, b, x) => clamp((x - a) / (b - a));
export const smooth = (a, b, x) => { x = inv(a, b, x); return x * x * (3 - 2 * x); };
export const damp = (a, b, rate, dt) => a + (b - a) * (1 - Math.exp(-rate * dt));
export const wrap = a => { a = (a + Math.PI) % TAU; return a < 0 ? a + Math.PI : a - Math.PI; };
export const dampAngle = (a, b, rate, dt) => a + wrap(b - a) * (1 - Math.exp(-rate * dt));
export const approach = (a, b, step) => a < b ? Math.min(a + step, b) : Math.max(a - step, b);
export const dist2 = (ax, az, bx, bz) => { const x = ax - bx, z = az - bz; return x * x + z * z; };
export function rng(seed) { let a = seed >>> 0; const f = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; f.range = (a, b) => a + (b - a) * f(); f.int = (a, b) => Math.floor(f.range(a, b + 1)); f.pick = l => l[Math.floor(f() * l.length)]; f.chance = p => f() < p; return f; }
const P = new Uint8Array(512); { const r = rng(91); const p = [...Array(256).keys()]; for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; } for (let i = 0; i < 512; i++) P[i] = p[i & 255]; }
export function noise2(x, y) { const X = Math.floor(x), Y = Math.floor(y); x -= X; y -= Y; const u = x * x * (3 - 2 * x), v = y * y * (3 - 2 * y), a = X & 255, b = Y & 255, h = (i, j) => P[P[(a + i) & 255] + ((b + j) & 255)] / 255; return lerp(lerp(h(0, 0), h(1, 0), u), lerp(h(0, 1), h(1, 1), u), v); }
export const fbm2 = (x, y, o = 4) => { let s = 0, a = .5, t = 0; for (let i = 0; i < o; i++) { s += noise2(x, y) * a; t += a; a *= .5; x = x * 2.03 + 7.1; y = y * 2.03 + 3.7; } return s / t; };
export const b64 = (s, A) => new A(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer);
export class Spring { constructor(x = 0, k = 120, c = 14) { this.x = x; this.v = 0; this.k = k; this.c = c; } step(t, dt) { const n = Math.max(1, Math.ceil(dt / .012)); dt /= n; for (let i = 0; i < n; i++) { this.v += ((t - this.x) * this.k - this.v * this.c) * dt; this.x += this.v * dt; } return this.x; } }
