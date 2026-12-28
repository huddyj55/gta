// Grass, weeds and wild fennel around the camera: a square of tufts that wraps round as you move, so nothing is ever rebuilt.
import * as THREE from 'three';
import { leafMaterial, CELL } from './leaves.js';
import { districtAt, wildAt } from './groundmesh.js';
import { inPoly } from './ground.js';
import { clamp, lerp, noise2, smooth } from '../lib/util.js';
const hash = (i, j, k) => { let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(k, 1274126177); h = Math.imul(h ^ (h >>> 13), 1103515245); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
const GREEN = [118, 124, 64], DRY = [176, 156, 98], LAWN = [110, 119, 62];
export class Meadow {
  constructor(w) {
    this.w = w; this.g = w.g; this.uR = { value: 30 }; const M = 84 * 84, q = this.geo = new THREE.InstancedBufferGeometry(); const P = [], T = [], I = []; for (const a of [0, 1.75]) { const c = Math.cos(a) * .5, s = Math.sin(a) * .5, k = P.length / 3; P.push(-c, 0, -s, c, 0, s, c, 1, s, -c, 1, -s); T.push(0, 0, 1, 0, 1, 1, 0, 1); I.push(k, k + 1, k + 2, k, k + 2, k + 3); }
    q.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); q.setAttribute('normal', new THREE.Float32BufferAttribute(P.map((_, i) => i % 3 === 1 ? 1 : 0), 3)); q.setAttribute('aU', new THREE.Float32BufferAttribute(T, 2)); q.setIndex(I);
    const at = (n, A, k, norm) => { const b = new THREE.InstancedBufferAttribute(new A(M * k), k, norm); b.setUsage(THREE.DynamicDrawUsage); q.setAttribute(n, b); return b; }; this.iP = at('iP', Float32Array, 4); this.iQ = at('iQ', Float32Array, 2); this.aK = at('aK', Uint8Array, 4); this.aC = at('aC', Uint8Array, 4, true);
    this.mat = leafMaterial(w.Q, { key: 'meadow', uniforms: { uGR: this.uR }, pars: 'attribute vec4 iP; attribute vec2 iQ; uniform float uGR;', normal: 'vec3 objectNormal=normalize(vec3(sin(iQ.x)*.10,1.,cos(iQ.x)*.10));', vertex: `{ float sc=iP.w*smoothstep(uGR,uGR*.66,distance(iP.xz,cameraPosition.xz)), c=cos(iQ.x), s=sin(iQ.x); vec3 p=vec3(position.x*iQ.y,position.y,position.z*iQ.y)*sc; p.xz=vec2(c*p.x+s*p.z,c*p.z-s*p.x); float w=aU.y*aU.y*sc*(sin(uTime*1.7+iP.x*.35+iP.z*.2)*.15+sin(uTime*4.1+iP.x*2.1+iP.z)*.05); p.x+=w; p.z+=w*.6; transformed=iP.xyz+p; vKitAO=mix(.62,1.,aU.y); }` });
    const o = this.mesh = new THREE.Mesh(q, this.mat); o.frustumCulled = false; o.receiveShadow = true; o.castShadow = false; o.layers.mask = 1; w.scene.add(o); this.set(w.Q);
  }
  set(Q) { this.n = Math.min(84, Q.grass || 0); this.st = Q.grassStep || 1; this.uR.value = this.n * this.st * .5 - .8; this.geo.instanceCount = this.n * this.n; this.mesh.visible = this.n > 0; this.I = new Int32Array(this.n * this.n).fill(1 << 30); this.J = this.I.slice(); this.ci = this.cj = 1 << 30; }
  /** How much grows here, and how tall: 0 on anything paved, short on hotel lawns, long on the hillsides. */
  cover(x, z) {
    const g = this.g, e = g.road(x, z) - (g.pave(x, z) || .4); if (e < .25 || g.coastAt(x, z) < 3 || this.w.solids.hits(x, z, .12, .12, 0)) return null; if (x > -48 && x < 86 && z > -94 && z < -16) return null; const k = districtAt(x, z)?.k, kind = g.CK[g.idx(x, z)], c = g.coastAt(x, z);
    if (kind === 1 && c < 40 && k !== 'town' && k !== 'old') return null; if (k === 'port' || kind === 0 && c < 46 && z > -46) return null;
    if (k === 'hotel' || x > 282 && x < 382 && z > -122 && z < -92) return e < 2.2 ? null : { d: .97, h: .15, lawn: 1 }; if (k === 'old' || k === 'town') { const n = noise2(x * .22 + 7, z * .22); return e < 1.6 || n < .60 ? null : { d: (n - .60) * 1.8, h: .26 }; }
    const [gr, ro, , di] = wildAt(g, x, z).map(v => v[1]), t = gr / (gr + ro + di + .001); return t < .2 ? null : { d: smooth(.10, .5, t), h: lerp(.24, .52, smooth(.3, .75, noise2(x * .045, z * .045 + 3))) * smooth(.2, 2.2, e + .8) };
  }
  fill(k, i, j) {
    const r = q => hash(i, j, q), x = (i + r(1)) * this.st, z = (j + r(2)) * this.st, c = this.cover(x, z), p = this.iP.array, q = this.iQ.array, K = this.aK.array, C = this.aC.array, u = k * 4; if (!c || r(3) > c.d) { p[u + 3] = 0; return; }
    const tall = !c.lawn && r(6) < .022, low = !c.lawn && !tall && r(10) < .62, dry = clamp(noise2(x * .05 + 40, z * .05) * 1.5 - .35 + (r(5) - .5) * .35), h = tall ? .8 + r(4) * .55 : c.h * (low ? .34 + r(4) * .26 : .60 + r(4) * .70), b = .86 + r(7) * .30, A = c.lawn ? LAWN : GREEN; p[u] = x; p[u + 1] = this.g.land(x, z) - h * .05; p[u + 2] = z; p[u + 3] = h; q[k * 2] = r(8) * 6.283; q[k * 2 + 1] = tall ? .85 : c.lawn ? 3.6 : low ? 3.4 : 1.5; K[u] = tall ? CELL.stalk : CELL.grass; K[u + 1] = 255; K[u + 2] = r(9) * 255; K[u + 3] = 0; for (let m = 0; m < 3; m++) C[u + m] = clamp(lerp(A[m], DRY[m], c.lawn ? dry * .35 : dry) * b, 0, 255); C[u + 3] = 255;
  }
  update(cam) {
    const n = this.n; if (!n) return; const ci = Math.floor(cam.x / this.st), cj = Math.floor(cam.z / this.st); if (ci === this.ci && cj === this.cj) return; if (Math.max(Math.abs(ci - this.ci), Math.abs(cj - this.cj)) < 3 && this.ci !== 1 << 30) return; this.ci = ci; this.cj = cj; const i0 = ci - (n >> 1), j0 = cj - (n >> 1), md = (a, b) => ((a % b) + b) % b, { I, J } = this; let ch = 0;
    for (let b = 0; b < n; b++) { const j = j0 + md(b - j0, n); for (let a = 0; a < n; a++) { const i = i0 + md(a - i0, n), k = b * n + a; if (I[k] === i && J[k] === j) continue; I[k] = i; J[k] = j; this.fill(k, i, j); ch++; } } if (ch) for (const [b, s] of [[this.iP, 4], [this.iQ, 2], [this.aK, 4], [this.aC, 4]]) { b.clearUpdateRanges(); b.addUpdateRange(0, n * n * s); b.needsUpdate = true; }
  }
}
