// The guns as objects: baked meshes with moving parts, where hands go on them, how each one is reloaded, and what falls on the floor.
import * as THREE from 'three';
import { B, basis } from '../actors/crowd.js';
import { b64, clamp, lerp, smooth } from '../lib/util.js';
const V = THREE.Vector3, M4 = THREE.Matrix4, v = (x, y, z) => new V(x, y, z), n = (x, y, z) => v(x, y, z).normalize();
/** Where a wrist sits when the palm is closed round point g, pointing along dir with the palm facing the way given. */
const hold = (g, dir, palm, o = {}) => { const d = n(...dir), q = v(...palm); q.addScaledVector(d, -q.dot(d)).normalize(); const p = v(...g).addScaledVector(d, -(o.back ?? .076)).addScaledVector(q, -(o.off ?? .030)), m = new M4(); basis(d, q, m); m.setPosition(p); return { m, inv: m.clone().invert(), c: o.c ?? .62, t: o.t ?? .55, i: o.i ?? .5 }; };
const LEFT = 1, X = v(1, 0, 0);
/** Gun space: z to the muzzle, y up, x to the shooter's left. */
export const HOLD = {
  pistol: { muz: v(0, .062, .152), port: v(-.013, .066, .012), R: hold([0, .002, -.012], [0, -.16, 1], [1, 0, 0], { c: .60, t: .42, i: .38 }), L: hold([.004, -.016, .004], [-.34, -.30, .90], [-1, 0, -.25], { c: .66, t: .35, i: .66, off: .040, back: .070 }), mag: hold([0, -.082, -.026], [-.30, .93, .20], [-.92, -.30, .0], { c: .52, t: .5, i: .30, off: .026, back: .060 }), work: hold([0, .066, -.032], [-.80, -.10, .45], [0, -1, .1], { c: .55, t: .5, i: .5, off: .020 }), rake: n(0, -1, -.325), travel: .028, light: 1 },
  smg: { muz: v(0, .058, .336), port: v(-.02, .064, .112), butt: v(0, .012, -.27), R: hold([0, -.018, -.006], [0, -.14, 1], [1, 0, 0], { c: .60, t: .45, i: .38 }), L: hold([0, -.022, .153], [0, -.12, 1], [-1, 0, 0], { c: .62, t: .5, i: .62 }), mag: hold([0, -.088, .104], [-.25, .20, .92], [-.95, .10, -.2], { c: .56, t: .5, i: .56, off: .028 }), work: hold([.040, .063, .150], [-.25, .35, .85], [-.2, -.9, .3], { c: .5, t: .4, i: .5, off: .022 }), rake: v(0, -1, 0), travel: .075, light: .8 },
  shotgun: { muz: v(0, .046, .760), port: v(0, .05, .10), butt: v(0, -.052, -.345), hinge: v(0, .018, .128), R: hold([0, .012, -.026], [0, -.42, 1], [1, -.15, 0], { c: .58, t: .5, i: .30 }), L: hold([0, .024, .182], [-.50, .10, .86], [.12, 1, 0], { c: .60, t: .62, i: .58, off: .024, back: .070 }), mag: hold([0, .052, .070], [-.40, -.25, .85], [-.15, -.95, -.2], { c: .60, t: .75, i: .42, off: .022, back: .098 }), rake: n(0, .30, -.95), travel: 0, light: 1.5 },
};
/** Left hand, by time: s support, m on the magazine or shells, h pocket, w slide or bolt. Then moments things happen. */
export const LOADS = {
  pistol: { T: 1.45, lift: .10, tilt: [.38, .40, .30], hand: [[0, 's'], [.14, 's'], [.40, 'h'], [.48, 'h'], [.78, 'm', .085], [.92, 'm', 0], [1.0, 'm', 0]], rack: [[1.10, 'w', 0], [1.20, 'w', 1], [1.24, 'w', 1.2], [1.45, 's']], drop: .14, take: .44, seat: .92, pull: [1.10, 1.21] },
  smg: { T: 1.95, lift: .04, tilt: [.30, .22, .22], hand: [[0, 's'], [.10, 's'], [.28, 'm', 0], [.32, 'm', 0], [.50, 'm', .16], [.80, 'h'], [.90, 'h'], [1.18, 'm', .10], [1.32, 'm', 0], [1.38, 'm', 0]], rack: [[1.50, 'w', 0], [1.62, 'w', 1], [1.66, 'w', 1], [1.95, 's']], drop: .52, take: .85, seat: 1.32, pull: [1.50, 1.63] },
  shotgun: { T: 2.15, lift: -.02, tilt: [.16, .30, .06], hand: [[0, 's'], [.42, 's'], [.72, 'h'], [.82, 'h'], [1.16, 'm', .075], [1.34, 'm', 0], [1.38, 'm', 0], [1.58, 's'], [2.15, 's']], rack: [], drop: 9, take: .78, seat: 1.34, open: [.16, .40], shut: [1.60, 1.74] },
};

export async function loadGuns(own, texture, small) {
  const out = {}; await Promise.all(['pistol', 'smg', 'shotgun', 'shells'].map(async k => {
    const [j, a, b] = await Promise.all([fetch(`assets/guns/${k}.json`).then(r => { if (!r.ok) throw new Error(`guns/${k} (${r.status})`); return r.json(); }), texture(`assets/guns/${k}.jpg`), texture(`assets/guns/${k}_n.jpg`)]); for (const t of [a, b]) { if (small && t.image.width > 512) { const c = document.createElement('canvas'); c.width = c.height = 512; c.getContext('2d').drawImage(t.image, 0, 0, 512, 512); t.image = c; } t.anisotropy = 4; t.needsUpdate = true; } a.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.MeshStandardMaterial({ map: a, normalMap: b }), base = THREE.Material.prototype.onBeforeCompile; m.onBeforeCompile = (s, r) => { base.call(m, s, r); s.fragmentShader = s.fragmentShader.replace('#include <roughnessmap_fragment>', 'vec4 gN=texture2D(normalMap,vNormalMapUv); float gm=step(gN.b,.5); float roughnessFactor=clamp(mix((gN.b-.56)/.44,gN.b/.44,gm),.05,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=gm*.92;').replace('#include <normal_fragment_maps>', 'vec3 mapN; mapN.xy=gN.xy*2.-1.; mapN.z=sqrt(max(.05,1.-dot(mapN.xy,mapN.xy))); normal=normalize(tbn*mapN);'); }; m.customProgramCacheKey = () => 'gun'; m.envMapIntensity = 1.5;
    const geo = (l, id) => { const P = b64(l.p, Int16Array), g = new THREE.BufferGeometry(), I = b64(l.i, Uint16Array), D = b64(l.id, Uint8Array); g.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(P, q => q / 16000), 3)); g.setAttribute('normal', new THREE.BufferAttribute(b64(l.nr, Int8Array), 3, true)); g.setAttribute('uv', new THREE.BufferAttribute(b64(l.uv, Uint16Array), 2, true)); const ix = []; for (let t = 0; t < I.length; t += 3) if (id < 0 || D[I[t]] === id) ix.push(I[t], I[t + 1], I[t + 2]); g.setIndex(ix); return g; };
    out[k] = { mat: m, parts: Object.fromEntries(j.parts.map((p, i) => [p, geo(j.lods[0], i)])), far: geo(j.lods[1], -1) };
  })); return out;
}

const a_ = new V(), b_ = new V(), m_ = new M4(), l_ = new M4(), r_ = new M4(), q_ = new THREE.Quaternion(), one = new V(1, 1, 1);
/** The hand as a frame in the world: x along the hand, z out of the palm. */
export function handFrame(p, h, out) { q_.fromArray(p.rq, B['hand' + h] * 4); basis(a_.copy(p.o.point[h]).applyQuaternion(q_), b_.copy(p.o.palm[h]).applyQuaternion(q_), out); p.bone(B['hand' + h], a_); return out.setPosition(a_); }

/** Draws every gun in sight, part by part, and lets the empties fall. */
export class Rack {
  constructor(game, guns) {
    this.game = game; this.guns = guns; this.sets = {}; const mk = (g, m, c, cast = true) => { const i = new THREE.InstancedMesh(g, m, c); i.frustumCulled = false; i.castShadow = cast; i.receiveShadow = true; i.layers.mask = 3; i.count = 0; i.visible = false; game.scene.add(i); return i; };
    for (const k of ['pistol', 'smg', 'shotgun']) { const G = guns[k], s = this.sets[k] = { far: mk(G.far, G.mat, 24) }; for (const p in G.parts) s[p] = mk(G.parts[p], G.mat, 18); }
    this.loose = { case: { m: mk(guns.shells.parts.case, guns.shells.mat, 70), l: [], h: .005 }, hull: { m: mk(guns.shells.parts.hull, guns.shells.mat, 24), l: [], h: .011 }, pistol: { m: mk(guns.pistol.parts.mag, guns.pistol.mat, 8), l: [], h: .012 }, smg: { m: mk(guns.smg.parts.mag, guns.smg.mat, 8), l: [], h: .012 } }; this.show = null;
  }
  /** Lets go of something: k is case, hull, pistol or smg (a magazine). c is its middle, so it tumbles about that. */
  toss(k, m, vel, spin, c = null) { const L = this.loose[k]; if (L.l.length >= L.m.instanceMatrix.count) L.l.shift(); const o = { p: new V(), q: new THREE.Quaternion(), v: vel, w: spin, t: 0, c, still: 0, hit: 0 }; m.decompose(o.p, o.q, a_); if (c) o.p.add(b_.copy(c).applyQuaternion(o.q)); L.l.push(o); }
  fall(dt) {
    const G = this.game; for (const k in this.loose) { const L = this.loose[k]; for (let i = L.l.length - 1; i >= 0; i--) { const o = L.l[i]; o.t += dt; if (o.t > 14) { L.l.splice(i, 1); continue; } if (o.still < .3) { o.v.y -= 9.8 * dt; o.p.addScaledVector(o.v, dt); const w = o.w.length(); if (w > .01) o.q.premultiply(q_.setFromAxisAngle(a_.copy(o.w).divideScalar(w), w * dt)).normalize(); const f = G.g.height(o.p.x, o.p.z, o.p.y + .3, .5) + L.h; if (o.p.y < f) { if (f < -.4) { L.l.splice(i, 1); continue; } o.p.y = f; if (o.v.y < -.5 && !o.hit++) G.audio?.tinkle?.(o.p, k); o.v.y *= -.36; o.v.x *= .55; o.v.z *= .55; o.w.multiplyScalar(.45); if (Math.abs(o.v.y) < .35) o.still += dt * 4; if (o.still > .15) { a_.set(0, 0, 1).applyQuaternion(o.q); b_.copy(a_).setY(0).normalize(); if (b_.lengthSq() > .1) o.q.premultiply(q_.setFromUnitVectors(a_, b_)); } } } m_.compose(o.p, o.q, one); if (o.c) m_.multiply(l_.makeTranslation(-o.c.x, -o.c.y, -o.c.z)); L.m.setMatrixAt(i, m_); } L.m.count = L.l.length; L.m.visible = L.l.length > 0; if (L.l.length) L.m.instanceMatrix.needsUpdate = true; }
  }
  /** One gun at matrix G with its parts where s says. */
  place(k, G, s, near, handM) {
    const S = this.sets[k], H = HOLD[k], put = (p, m) => { const o = S[p]; if (o.count < o.instanceMatrix.count) o.setMatrixAt(o.count++, m); }; if (!near) return put('far', G); for (const p in S) { if (p === 'far') continue; r_.copy(G);
      if (p === 'slide' || p === 'bolt') r_.multiply(l_.makeTranslation(0, 0, -(s.slide || 0) * H.travel)); else if (p === 'mag') { if (s.mag === 1) continue; if (s.mag === 2) { if (!handM) continue; r_.copy(handM).multiply(H.mag.inv); } } else if (p === 'hammer') { r_.multiply(l_.makeTranslation(0, .046, -.044)).multiply(l_.makeRotationX(-.55 * (1 - (s.slide || 0) * .2))).multiply(l_.makeTranslation(0, -.046, .044)); } else if (p === 'barrels' || p === 'shells') { if (p === 'shells' && s.mag === 1) continue; if (p === 'shells' && s.mag === 2) { if (!handM) continue; r_.copy(handM).multiply(H.mag.inv); } else if (s.open) { const c = H.hinge; r_.multiply(l_.makeTranslation(c.x, c.y, c.z)).multiply(l_.makeRotationX(s.open * .62)).multiply(l_.makeTranslation(-c.x, -c.y, -c.z)); } } put(p, r_); }
  }
  draw(list) { for (const k in this.sets) for (const p in this.sets[k]) this.sets[k][p].count = 0; for (const w of list) { if (!w.weapon || !w.gm || w.p.hidden || w.seat && !w.seat.gun || w.out || w.p.camDist > 90 || w.dead && w.p.camDist > 40) continue; const near = w.p.camDist < 15; this.place(w.weapon.id, w.gm, w.gs, near, near && w.gs.mag === 2 ? handFrame(w.p, 'L', m_h) : null); } if (this.show) this.place(this.show.k, this.show.m, {}, true); for (const k in this.sets) for (const p in this.sets[k]) { const o = this.sets[k][p]; o.visible = o.count > 0; if (o.count) o.instanceMatrix.needsUpdate = true; } }
}
const m_h = new M4();
