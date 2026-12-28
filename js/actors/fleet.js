// Draws every car in town in a handful of batches. Colour, dents and lights are per car.
import * as THREE from 'three';
import { Mesher, hex, shade, kitDepth } from '../world/mesher.js';
import { putSign } from '../world/signs.js';
import { kitMaterial } from '../gfx/surface.js';
import { CARS, FL, buildCar, buildWheel } from './carmodels.js';
export { CARS };
const DMG = `attribute vec4 iDmg; varying float vDent;
vec3 crumple(vec3 p){ float n=sin(p.x*9.+p.y*13.)*.5+sin(p.z*11.-p.y*7.)*.5,m=sin(p.x*23.+p.z*17.+p.y*19.); float f=smoothstep(uLen*.16,uLen*.5,p.z)*iDmg.x,r=smoothstep(-uLen*.16,-uLen*.5,p.z)*iDmg.y; p.z-=f*(.20+.13*n); p.y+=f*(.05*m+.05*n)-f*.03; p.z+=r*(.20+.13*n); p.y+=r*(.05*m+.05*n); float l=smoothstep(-.25,-.62,p.x)*iDmg.z*smoothstep(uLen*.48,.0,abs(p.z)),q=smoothstep(.25,.62,p.x)*iDmg.w*smoothstep(uLen*.48,.0,abs(p.z)); p.x+=(l-q)*(.09+.07*n)*(1.-smoothstep(.9,1.2,p.y)*.7); vDent=clamp((f+r+l+q)*(.55+.45*n),0.,1.); return p; }`;
const LIV = {
  police: (x, y, z) => y > 1.36 || (y < .90 && z < .95 && z > -1.25 && y > .33) ? '#e7e4da' : '#4a5c76', taxi: (x, y, z) => y > 1.36 ? '#efe6d0' : '#dca43a',
};
export const TYPES = { ...Object.fromEntries(Object.keys(CARS).map(k => [k, { base: k }])), police: { base: 'brenta', liv: 'police' }, taxi: { base: 'brenta', liv: 'taxi' } };

export class Fleet {
  constructor(scene, Q, cap = 26) {
    this.scene = scene; this.Q = Q; this.cap = cap; this.types = {}; this.uLen = { value: 4.2 }; this.near = Q.carNear || 55; const mk = (m, extra) => { const base = m.onBeforeCompile; m.onBeforeCompile = (s, r) => { base.call(m, s, r); s.uniforms.uLen = this.uLen; s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nuniform float uLen; attribute vec4 iLit; varying vec4 vLit; ${DMG}`).replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed=crumple(transformed); vLit=iLit;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vLit; varying float vDent;'); extra?.(s); }; return m; };
    const TINT = 'kc*=mix(vec3(1.),vColor.rgb,step(2.985,vC.r+vC.g+vC.b)); kc*=1.-vDent*.35;'; const lit = s => { s.fragmentShader = s.fragmentShader.replace('kr=mix(kr,kr*.45,', `if(fl>9.5){ float q=fl<10.5?vLit.x:fl<11.5?vLit.y:fl<12.5?vLit.z:vLit.w; kc=vC*(fl<10.5?.75:.5); kEm=vC*q*(fl<10.5?7.:5.); kr=.12; km=0.; } else if(fl>8.5) kEm=vec3(0.); kr=mix(kr,kr*.45,`); };
    const paintBase = Q.clearcoat ? new THREE.MeshPhysicalMaterial({ roughness: .5, metalness: 0, clearcoat: 1, clearcoatRoughness: .07 }) : new THREE.MeshStandardMaterial({ roughness: .32, metalness: 0 }); const kit = kitMaterial(); const pbc = kit.onBeforeCompile;
    this.paint = mk(Object.assign(paintBase, { onBeforeCompile: pbc }), s => { s.fragmentShader = s.fragmentShader.replace('diffuseColor.rgb=kc;', 'if(ly==5) kc=vC*.94;' + TINT + `kr=mix(${Q.clearcoat ? '.52' : '.30'},.8,vDent); diffuseColor.rgb=kc;`).replace('#include <color_fragment>', '').replace('normal=bump(normal,-vViewPosition,vU,kn,1.);', ''); }); this.paint.customProgramCacheKey = () => 'car-paint' + !!Q.clearcoat;
    this.trim = mk(kitMaterial(), s => { lit(s); s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', ''); }); this.trim.customProgramCacheKey = () => 'car-trim'; this.farMat = mk(kitMaterial(), s => { lit(s); s.fragmentShader = s.fragmentShader.replace('diffuseColor.rgb=kc;', TINT + 'if(ly==5) kr=max(kr,.3); diffuseColor.rgb=kc;').replace('#include <color_fragment>', ''); }); this.farMat.customProgramCacheKey = () => 'car-far';
    this.wheelMat = kit; this.glass = mk(new THREE.MeshStandardMaterial({ color: '#1c2623', roughness: .04, metalness: 0, transparent: true, opacity: .42, depthWrite: false, side: THREE.DoubleSide }), null); this.glass.customProgramCacheKey = () => 'car-glass'; this.glass.envMapIntensity = 1.6;
    this.dm = new THREE.MeshDepthMaterial(); this.dm.side = THREE.DoubleSide; this.list = [];
  }
  addType(k) {
    const t = TYPES[k], s = CARS[t.base], n = buildCar(t.base, 0), f = buildCar(t.base, 1), liv = LIV[t.liv]; if (liv) for (const b of [n.P, f.P]) for (let i = 0; i < b.n; i++) if (b.C[i * 4] > 250 && b.C[i * 4 + 1] > 250) { const c = hex(liv(b.P[i * 3], b.P[i * 3 + 1], b.P[i * 3 + 2])); b.C[i * 4] = c[0]; b.C[i * 4 + 1] = c[1]; b.C[i * 4 + 2] = c[2]; }
    for (const b of [n.T, f.T]) { if (t.liv === 'police') { b.lathe(0, s.H - .01, -.12, [[.10, 0], [.10, .03]], 10, 'paint', '#d5d3cc', { fl: 1 }); b.lathe(0, s.H + .02, -.12, [[.085, 0], [.08, .09], [.05, .125], [0, .13]], 10, 'glass', '#3d7bff', { fl: FL.beacon }); } if (t.liv === 'taxi') { b.box(-.22, s.H - .01, -.18, .22, s.H + .13, -.08, 'glass', '#fff0c4', { fl: 5 }); } }
    const merge = (...ms) => { const m = new Mesher(2000); for (const o of ms) { const b = m.n; for (let i = 0; i < o.n; i++) { if (m.n >= m.max - 1) m.cap(m.max * 2); const q = m.n++; for (let j = 0; j < 3; j++) m.P[q * 3 + j] = o.P[i * 3 + j]; for (let j = 0; j < 4; j++) { m.N[q * 4 + j] = o.N[i * 4 + j]; m.C[q * 4 + j] = o.C[i * 4 + j]; m.K[q * 4 + j] = o.K[i * 4 + j]; } m.T[q * 2] = o.T[i * 2]; m.T[q * 2 + 1] = o.T[i * 2 + 1]; } for (let i = 0; i < o.m; i += 3) m.tri(o.I[i] + b, o.I[i + 1] + b, o.I[i + 2] + b); } return m; };
    for (let i = 0; i < f.G.n; i++) { f.G.C[i * 4] = 40; f.G.C[i * 4 + 1] = 48; f.G.C[i * 4 + 2] = 48; f.G.K[i * 4] = 5; }
    const mk = (g, mat, cast, count = this.cap, order = 0) => { const D = new Float32Array(count * 4), E = new Float32Array(count * 4), geo = g.geometry(); geo.setAttribute('iDmg', new THREE.InstancedBufferAttribute(D, 4)); geo.setAttribute('iLit', new THREE.InstancedBufferAttribute(E, 4)); const o = new THREE.InstancedMesh(geo, mat, count); o.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(count * 3).fill(1), 3); o.frustumCulled = false; o.castShadow = cast; o.receiveShadow = true; o.layers.mask = cast ? 3 : 1; if (cast) o.customDepthMaterial = this.dm; o.renderOrder = order; o.count = 0; const len = s.L; o.onBeforeRender = () => { this.uLen.value = len; mat.uniformsNeedUpdate = true; }; this.scene.add(o); return o; };
    const sp = t.base === 'levante' || t.base === 'lido'; this.types[k] = { k, s, wz: n.wz, wx: n.wx, wy: n.wy, body: mk(n.P, this.paint, true), trim: mk(n.T, this.trim, true), glass: mk(n.G, this.glass, false, this.cap, 60), far: mk(merge(f.P, f.T, f.G), this.farMat, false), wh: mk(buildWheel(s.R, 0, sp), this.wheelMat, true, this.cap * 4), whf: mk(buildWheel(s.R, 1, sp), this.wheelMat, false, this.cap * 4), n: 0, f: 0, tris: (n.P.m + n.T.m + n.G.m) / 3, trisFar: (f.P.m + f.T.m + f.G.m) / 3 }; return this.types[k];
  }
  update(cars, cam, frustum) {
    for (const k in this.types) { const t = this.types[k]; t.n = t.f = 0; } const q = _q, m = _m, w = _w; this.drawn = 0;
    for (const c of cars) {
      if (c.hidden) continue; const t = this.types[c.key], d = c.pos.distanceTo(cam.position); c.camDist = d; if (d > (this.Q.carFar || 420)) continue; _s.center.copy(c.pos); _s.radius = t.s.L * .62 + (d < 40 ? 6 : .5); if (!frustum.intersectsSphere(_s)) continue; const near = d < this.near; const i = near ? t.n : t.f; if (i >= this.cap) continue; near ? t.n++ : t.f++; this.drawn++;
      m.compose(c.pos, c.bodyQ || c.quat, _one); const put = o => { o.setMatrixAt(i, m); o.instanceColor.setXYZ(i, c.rgb.r, c.rgb.g, c.rgb.b); const D = o.geometry.attributes.iDmg, E = o.geometry.attributes.iLit; D.setXYZW(i, c.dmg.x, c.dmg.y, c.dmg.z, c.dmg.w); E.setXYZW(i, c.lit.x, c.lit.y, c.lit.z, c.lit.w); }; if (near) { put(t.body); put(t.trim); put(t.glass); } else put(t.far);
      _b.compose(c.pos, c.quat, _one); const W = near ? t.wh : t.whf; for (let j = 0; j < 4; j++) { const f = j < 2, sd = j % 2 ? 1 : -1; _p.set(sd * t.wx, t.wy + (c.susp?.[j] || 0), t.wz[f ? 0 : 1]); q.setFromAxisAngle(_Y, (f ? c.steer || 0 : 0) + (sd < 0 ? Math.PI : 0)); _q2.setFromAxisAngle(_X, (c.spin || 0) * sd); q.multiply(_q2); w.compose(_p, q, _one).premultiply(_b); W.setMatrixAt(i * 4 + j, w); }
    }
    for (const k in this.types) { const t = this.types[k]; for (const o of [t.body, t.trim, t.glass]) this.push(o, t.n); this.push(t.far, t.f); this.push(t.wh, t.n * 4); this.push(t.whf, t.f * 4); }
  }
  push(o, n) { o.count = n; o.visible = n > 0; if (!n) return; o.instanceMatrix.needsUpdate = true; o.instanceColor.needsUpdate = true; o.geometry.attributes.iDmg.needsUpdate = true; o.geometry.attributes.iLit.needsUpdate = true; }
}
const _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _m = new THREE.Matrix4(), _w = new THREE.Matrix4(), _b = new THREE.Matrix4(), _p = new THREE.Vector3(), _one = new THREE.Vector3(1, 1, 1), _Y = new THREE.Vector3(0, 1, 0), _X = new THREE.Vector3(1, 0, 0), _s = new THREE.Sphere();
