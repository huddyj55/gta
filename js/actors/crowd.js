// Everyone in town is drawn from one shared bone texture: one draw call per outfit, not per person.
import * as THREE from 'three';
import { b64, clamp, lerp } from '../lib/util.js';

export const BONES = ['hips','spine','chest','neck','head','clavL','armL','foreL','handL','clavR','armR','foreR','handR','thighL','shinL','footL','toeL','thighR','shinR','footR','toeR','fingL','fingR'];
export const PARENT = [-1,0,1,2,3, 2,5,6,7, 2,9,10,11, 0,13,14,15, 0,17,18,19, 8,12];
export const B = Object.fromEntries(BONES.map((n, i) => [n, i]));
const NB = 23, W = NB * 3 + 5;                 // three texels a bone, then three tints, then how far each finger is bent
const CHILD = { armL: 'foreL', foreL: 'handL', handL: 'fingL', armR: 'foreR', foreR: 'handR', handR: 'fingR', thighL: 'shinL', shinL: 'footL', thighR: 'shinR', shinR: 'footR' };

export const qmul = (o, i, a, j, b, k) => { const ax = a[j], ay = a[j + 1], az = a[j + 2], aw = a[j + 3], bx = b[k], by = b[k + 1], bz = b[k + 2], bw = b[k + 3]; o[i] = aw * bx + ax * bw + ay * bz - az * by; o[i + 1] = aw * by - ax * bz + ay * bw + az * bx; o[i + 2] = aw * bz + ax * by - ay * bx + az * bw; o[i + 3] = aw * bw - ax * bx - ay * by - az * bz; };
const _v = new THREE.Vector3(), _u = new THREE.Vector3(), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _m = new THREE.Matrix4();

export class Clips {
  constructor(json) { this.c = {}; for (const [n, c] of Object.entries(json)) this.c[n] = { name: n, n: c.n, fps: c.fps, loop: c.loop, v: c.v, dur: c.n / c.fps, q: b64(c.q, Int16Array), h: b64(c.h, Int16Array) }; }
  get(n) { return this.c[n]; }
  /** Adds clip pose at time t with weight w into acc (normalised lerp). */
  sample(c, t, w, acc, first) {
    let f = t * c.fps; if (c.loop) { f %= c.n; if (f < 0) f += c.n; } else f = clamp(f, 0, c.n - 1.001);
    const a = Math.floor(f), b = c.loop ? (a + 1) % c.n : Math.min(a + 1, c.n - 1), k = f - a, q = c.q, S = 1 / 32767, A = a * 84, D = b * 84, o = acc.q;
    for (let i = 0; i < 84; i += 4) {
      const ax = q[A + i], ay = q[A + i + 1], az = q[A + i + 2], aw = q[A + i + 3]; let bx = q[D + i], by = q[D + i + 1], bz = q[D + i + 2], bw = q[D + i + 3];
      if (ax * bx + ay * by + az * bz + aw * bw < 0) { bx = -bx; by = -by; bz = -bz; bw = -bw; }
      let x = (ax + (bx - ax) * k) * S, y = (ay + (by - ay) * k) * S, z = (az + (bz - az) * k) * S, g = (aw + (bw - aw) * k) * S;
      if (first) { o[i] = x * w; o[i + 1] = y * w; o[i + 2] = z * w; o[i + 3] = g * w; }
      else { if (o[i] * x + o[i + 1] * y + o[i + 2] * z + o[i + 3] * g < 0) w = -Math.abs(w); else w = Math.abs(w); o[i] += x * w; o[i + 1] += y * w; o[i + 2] += z * w; o[i + 3] += g * w; w = Math.abs(w); }
    }
    const h = c.h, H = 1 / 8192; for (let i = 0; i < 3; i++) { const v = (h[a * 3 + i] + (h[b * 3 + i] - h[a * 3 + i]) * k) * H * w; if (first) acc.h[i] = v; else acc.h[i] += v; }
  }
}

export class Outfit {
  constructor(name, json) {
    this.name = name; this.J = json.joints.map(j => j.slice()); this.height = json.height; this.lods = json.lods.map(l => {
      const g = new THREE.BufferGeometry(), p = b64(l.p, Int16Array);
      g.setAttribute('position', new THREE.BufferAttribute(Float32Array.from(p, v => v / 16000), 3)); g.setAttribute('normal', new THREE.BufferAttribute(b64(l.nr, Int8Array), 3, true)); g.setAttribute('uv', new THREE.BufferAttribute(b64(l.uv, Uint16Array), 2, true));
      g.setAttribute('aJ', new THREE.BufferAttribute(b64(l.j, Uint8Array), 4)); g.setAttribute('aW', new THREE.BufferAttribute(b64(l.w, Uint8Array), 4, true)); { const ti = b64(l.ti, Uint8Array), fi = l.fi && b64(l.fi, Uint8Array), su = l.su && b64(l.su, Uint8Array), t = new Uint8Array(l.n * 4); for (let i = 0; i < l.n; i++) { t[i * 4] = ti[i * 2]; t[i * 4 + 1] = ti[i * 2 + 1]; t[i * 4 + 2] = fi ? fi[i] : 0; t[i * 4 + 3] = su ? su[i] : 0; } g.setAttribute('aT', new THREE.BufferAttribute(t, 4)); } g.setIndex(new THREE.BufferAttribute(b64(l.i, Uint16Array), 1)); g.tris = l.t; return g;
    });
    // A pose -> T pose alignment, so one set of clips fits every body
    this.leg = this.J[B.hips][1]; this.align = new Float32Array(NB * 4); for (let i = 0; i < NB; i++) this.align[i * 4 + 3] = 1;
    for (const [a, b] of Object.entries(CHILD)) { _v.fromArray(this.J[B[b]]).sub(_u.fromArray(this.J[B[a]])).normalize(); const s = a.endsWith('L') ? 1 : -1; if (/arm|fore|hand/.test(a)) _u.set(s * .9903, -.139, 0); else _u.set(0, -1, 0); _q.setFromUnitVectors(_v, _u); _q.toArray(this.align, B[a] * 4); }
    for (const s of ['L', 'R']) { const h = B['hand' + s] * 4, f = B['fing' + s] * 4; for (let i = 0; i < 4; i++) this.align[f + i] = this.align[h + i]; }
    { const f = json.face || [.03, 1.6, .1, 1.57, .02]; this.face = [new THREE.Vector4(f[0], f[1], f[2], f[3]), new THREE.Vector4(f[4], 0, 0, 0)]; }
    // Fingers: knuckle + length, direction, way of curling, ten times; then the root of each thumb and the axis it swings about. Palms face `palm`, hands point along `reach`.
    this.fg = Array.from({ length: 34 }, () => new THREE.Vector4()); this.palm = {}; this.point = {}; (json.hand || []).forEach((h, i) => { this.fg[i * 3].set(h[0], h[1], h[2], h[6]); this.fg[i * 3 + 1].set(h[3], h[4], h[5], 0); this.fg[i * 3 + 2].set(h[7], h[8], h[9], 0); });
    if (json.hand) for (const [s, o] of [['L', 0], ['R', 5]]) { const m = json.hand[o + 2], t = json.hand[o], n = new THREE.Vector3(m[7], m[8], m[9]), d = _v.fromArray(this.J[B['fing' + s]]).sub(_u.fromArray(this.J[B['hand' + s]])).normalize().clone(), ax = new THREE.Vector3(m[3], m[4], m[5]), r = new THREE.Vector3(t[0] - t[10], t[1] - t[11], t[2] - t[12]); if (_u.crossVectors(ax, r).dot(n) < 0) ax.negate(); this.palm[s] = n.addScaledVector(d, -n.dot(d)).normalize(); this.point[s] = d; const k = 30 + (s === 'R' ? 2 : 0); this.fg[k].set(t[10], t[11], t[12], 0); this.fg[k + 1].set(ax.x, ax.y, ax.z, 0); }
  }
}

const VERT_PARS = `
attribute vec4 aJ; attribute vec4 aW; attribute vec4 aT; attribute float iSlot;
uniform highp sampler2D uBones; varying vec3 vTint; varying float vRo;
mat4 boneAt(float j, int row){ int x=int(j+.5)*3; vec4 a=texelFetch(uBones,ivec2(x,row),0),b=texelFetch(uBones,ivec2(x+1,row),0),c=texelFetch(uBones,ivec2(x+2,row),0); return mat4(a.x,b.x,c.x,0.,a.y,b.y,c.y,0.,a.z,b.z,c.z,0.,a.w,b.w,c.w,1.); }
mat4 crowdM(){ int r=int(iSlot+.5); mat4 m=boneAt(aJ.x,r)*aW.x+boneAt(aJ.y,r)*aW.y;
#ifndef CROWD_FAR
m+=boneAt(aJ.z,r)*aW.z+boneAt(aJ.w,r)*aW.w;
#else
m/=max(aW.x+aW.y,.01);
#endif
return m; }
#ifndef CROWD_FAR
varying vec4 vHr; uniform vec4 uFace[2];
/* Upper lids turn about the eyeball; the chin drops from its hinge. */
void face(inout vec3 p,inout vec3 n){ int row=int(iSlot+.5); float z=aT.z; if(z<45.){ float w=(z-20.)/20., b=texelFetch(uBones,ivec2(${NB * 3},row),0).w; float t=w*b*.92, c=cos(t), s=sin(t); vec2 q=p.yz-uFace[0].yz; p.yz=uFace[0].yz+vec2(q.x*c-q.y*s,q.x*s+q.y*c); p.z+=.0007*w*b; } else { float w=(z-50.)/60., j=texelFetch(uBones,ivec2(${NB * 3 + 1},row),0).w; float t=w*j*.15, c=cos(t), s=sin(t); vec2 q=p.yz-vec2(uFace[0].w,uFace[1].x); p.yz=vec2(uFace[0].w,uFace[1].x)+vec2(q.x*c-q.y*s,q.x*s+q.y*c); } }
uniform vec4 uFg[34];
vec3 spinAt(vec3 v,vec3 a,float t){ float c=cos(t); return v*c+cross(a,v)*sin(t)+a*dot(a,v)*(1.-c); }
/* Bends one finger at its three joints, before the hand itself is moved. */
void curl(inout vec3 p,inout vec3 n){ int f=int(aT.z+.5)-1, k=f%5, r=f/5, row=int(iSlot+.5); vec4 a=texelFetch(uBones,ivec2(${NB * 3 + 3},row),0),b=texelFetch(uBones,ivec2(${NB * 3 + 4},row),0); float c=k==0?(r>0?a.w:a.z):k==1?(r>0?b.y:b.x):(r>0?a.y:a.x); vec4 K=uFg[f*3]; vec3 F=uFg[f*3+1].xyz, A=cross(F,uFg[f*3+2].xyz); float L=K.w, s=dot(p-K.xyz,F); vec3 J=k==0?vec3(0.,.52,2.)*L:vec3(0.,.44,.72)*L, G=k==0?vec3(.75,1.0,0.)*c:vec3(1.45,1.75,1.05)*c;
for(int j=2;j>=0;j--){ float w=smoothstep(-.10*L,.10*L,s-J[j]); vec3 o=K.xyz+F*J[j]; p=o+spinAt(p-o,A,G[j]*w); n=spinAt(n,A,G[j]*w); }
if(k==0){ vec3 o=uFg[30+r*2].xyz, x=uFg[31+r*2].xyz; float w=smoothstep(0.,.022,length(p-o))*c*.95; p=o+spinAt(p-o,x,w); n=spinAt(n,x,w); } }
#endif`;
export const patchVertex = s => s.replace('#include <common>', '#include <common>\n' + VERT_PARS)
  .replace('#include <beginnormal_vertex>', `mat4 cM=crowdM(); vec3 hP=position, hN=normal;
#ifndef CROWD_FAR
if(aT.z>.5&&aT.z<10.5) curl(hP,hN); else if(aT.z>19.5&&aT.z<115.) face(hP,hN); vHr=vec4(aT.w/255.,(aT.z-128.)/127.,step(127.5,aT.z),fract(uv.x*917.+uv.y*431.));
#endif
vec3 objectNormal=mat3(cM)*hN;`)
  .replace('#include <begin_vertex>', `
#ifndef USE_CM
mat4 cM=crowdM(); vec3 hP=position;
#endif
vec3 transformed=(cM*vec4(hP,1.)).xyz; vRo=aT.y/255.; vTint=aT.x<.5?vec3(1.):texelFetch(uBones,ivec2(${NB * 3 - 1}+int(aT.x+.5),int(iSlot+.5)),0).rgb;`);

// Strands are drawn on each card of hair; skin keeps its warmth at the edge of shadow; cloth catches light along its outline.
const HAIR = `
float hOn=step(.5,vHr.z), hB=0.;
float hA=1.;
if(hOn>.5){ float u=vHr.x*6.+sin(vHr.y*5.+vHr.w*40.)*.45, fu=clamp(fwidth(u),.02,2.), c=floor(u), f=fract(u)-.5, h=hs(c+vHr.w*97.), v=vHr.y/mix(.62,1.,h); float w=mix(.56,.22,smoothstep(.35,1.,v))*smoothstep(0.,.14,min(vHr.x,1.-vHr.x)+.04)*smoothstep(0.,.05,vHr.y+.012); float line=clamp((w-abs(f))/fu+.5,0.,1.), avg=smoothstep(.42,.62,w*2.); hA=mix(line,avg,smoothstep(.55,1.3,fu))*smoothstep(1.02,.94,v)*smoothstep(.04,.30,abs(dot(normalize(vNormal),normalize(vViewPosition)))); 
#ifdef A2C
if(hA<.06) discard;
#else
if(hA<.5) discard;
#endif
 hB=f/.56*smoothstep(1.2,.4,fu); diffuseColor.rgb*=mix(.62,1.10,smoothstep(.0,.55,vHr.y))*mix(1.,.72+.56*h,smoothstep(1.3,.5,fu)); }
float skO=(1.-hOn)*step(abs(vRo-.6196),.003), eyO=step(vRo,.2)*(1.-hOn); if(skO>.5){ float p=hs(dot(floor(vMapUv*1500.),vec2(12.9,78.2))); diffuseColor.rgb*=.975+.05*p; }`;
const FLESH = `{ float nv=saturate(dot(normal,geometryViewDir)), rim=pow(1.-nv,3.); if(skO>.5){ vec3 sd=normalize((viewMatrix*vec4(uSunDir,0.)).xyz); float nl=dot(normal,sd); float t=smoothstep(-.05,.18,nl)*(1.-smoothstep(.18,.55,nl)); reflectedLight.directDiffuse*=vec3(1.)+t*vec3(.14,.02,-.03); reflectedLight.indirectDiffuse*=mix(vec3(1.04,.99,.96),vec3(1.),nv); reflectedLight.indirectSpecular*=.8; } else if(hOn<.5&&eyO<.5) reflectedLight.indirectDiffuse*=1.+rim*.55; }`;
export class Crowd {
  constructor(scene, clips, max = 80) {
    this.scene = scene; this.clips = clips; this.max = max; this.data = new Float32Array(W * max * 4); this.tex = new THREE.DataTexture(this.data, W, max, THREE.RGBAFormat, THREE.FloatType); this.tex.needsUpdate = true;
    this.free = [...Array(max).keys()].reverse(); this.types = {}; this.people = new Set(); this.uBones = { value: this.tex }; this.near = 26; this.far = 170; this.shadowFar = 46;
    this._dm = new THREE.MeshDepthMaterial(); this._dm.onBeforeCompile = s => { s.uniforms.uBones = this.uBones; s.defines = { CROWD_FAR: '' }; s.vertexShader = patchVertex(s.vertexShader); }; this._dm.customProgramCacheKey = () => 'crowd-depth';
  }
  addType(o, map, nmap, rough) {
    const make = far => {
      const m = new THREE.MeshStandardMaterial({ map, normalMap: far ? null : nmap, metalness: 0, side: far ? THREE.FrontSide : THREE.DoubleSide }); if (!far && this.a2c) { m.alphaToCoverage = true; m.blending = THREE.CustomBlending; m.blendSrc = THREE.OneFactor; m.blendDst = THREE.ZeroFactor; m.blendSrcAlpha = THREE.OneFactor; m.blendDstAlpha = THREE.OneMinusSrcAlphaFactor; } const base = THREE.Material.prototype.onBeforeCompile;
      m.onBeforeCompile = (s, r) => {
        base.call(m, s, r); s.uniforms.uBones = this.uBones; s.uniforms.uFg = { value: o.fg }; s.uniforms.uFace = { value: o.face }; s.uniforms.uNm = { value: nmap }; s.defines = { ...s.defines, USE_CM: '' }; if (far) s.defines.CROWD_FAR = ''; else if (this.a2c) s.defines.A2C = ''; s.vertexShader = patchVertex(s.vertexShader);
        s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vTint; varying float vRo; uniform sampler2D uNm; ${far ? '' : 'varying vec4 vHr; float hs(float n){ return fract(sin(n*78.233)*43758.5453); }'}`)
          .replace('#include <map_fragment>', '#include <map_fragment>\nvec4 nmS=texture2D(uNm,vMapUv); diffuseColor.rgb*=mix(vec3(1.),vTint,nmS.b);' + (far ? '' : HAIR))
          .replace('#include <roughnessmap_fragment>', far ? 'float roughnessFactor=vRo;' : 'float roughnessFactor=mix(mix(vRo,.47,skO),.58,hOn); if(eyO>.5) roughnessFactor=.05;')
          .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + (far ? '' : FLESH)).replace('#include <opaque_fragment>', far || !this.a2c ? '#include <opaque_fragment>' : '#include <opaque_fragment>\ngl_FragColor.a=hOn>.5?hA:1.;')
          .replace('#include <normal_fragment_maps>', far ? '' : 'vec3 mapN; mapN.xy=nmS.xy*2.-1.; mapN.z=sqrt(max(.05,1.-dot(mapN.xy,mapN.xy))); normal=normalize(tbn*mapN); if(hOn>.5){ vec3 q0=dFdx(-vViewPosition), q1=dFdy(-vViewPosition); float s0=dFdx(vHr.x), s1=dFdy(vHr.x); vec3 Bt=q0*s0+q1*s1; float bl=dot(Bt,Bt); vec3 hn=normalize(vNormal); normal=bl>0.?normalize(hn+Bt*inversesqrt(bl)*hB*.75):hn; }');
      }; m.customProgramCacheKey = () => 'crowd' + far + !!this.a2c; return m;
    };
    const mk = (g, mat, shadow) => { const ig = new THREE.InstancedBufferGeometry(); for (const k in g.attributes) ig.setAttribute(k, g.attributes[k]); ig.setIndex(g.index); const a = new THREE.InstancedBufferAttribute(new Float32Array(this.max), 1); a.setUsage(THREE.DynamicDrawUsage); ig.setAttribute('iSlot', a); ig.instanceCount = 0; const m = new THREE.Mesh(ig, mat); m.frustumCulled = false; m.visible = false; m.castShadow = shadow; m.receiveShadow = !shadow; m.customDepthMaterial = this._dm; m.layers.set(shadow ? 1 : 0); this.scene.add(m); return { m, ig, a, n: 0, tris: g.tris }; };
    this.types[o.name] = { o, near: mk(o.lods[0], make(false), false), far: mk(o.lods[1], make(true), false), sh: mk(o.lods[1], make(true), true) };
  }
  spawn(type, tints) { if (!this.free.length) return null; const p = new Person(this, this.types[type].o, this.free.pop()); p.setTints(tints); this.people.add(p); return p; }
  remove(p) { if (this.people.delete(p)) this.free.push(p.slot); }
  /** Chooses detail levels and fills the instance lists. */
  update(cam, frustum, sphere) {
    const T = Object.values(this.types); for (const t of T) t.near.n = t.far.n = t.sh.n = 0; const c = cam.position; this.drawn = 0;
    for (const p of this.people) {
      if (p.hidden) continue; const d = Math.hypot(p.pos.x - c.x, p.pos.y - c.y, p.pos.z - c.z); p.camDist = d; if (d > this.far) continue; const t = this.types[p.o.name];
      if (d < this.shadowFar) t.sh.a.array[t.sh.n++] = p.slot; sphere.center.set(p.pos.x, p.pos.y + .9, p.pos.z); sphere.radius = 1.5; if (!frustum.intersectsSphere(sphere)) continue;
      const L = d < this.near ? t.near : t.far; L.a.array[L.n++] = p.slot; this.drawn++;
    }
    for (const t of T) for (const L of [t.near, t.far, t.sh]) { L.m.visible = L.n > 0; L.ig.instanceCount = L.n; if (L.n) { L.a.clearUpdateRanges(); L.a.addUpdateRange(0, L.n); L.a.needsUpdate = true; } }
    this.tex.needsUpdate = true;
  }
}

/** One body: blends clips, runs forward kinematics, writes matrices to the shared texture. */
export class Person {
  constructor(crowd, outfit, slot) {
    this.crowd = crowd; this.o = outfit; this.slot = slot; this.pos = new THREE.Vector3(); this.yaw = 0; this.scale = 1; this.hidden = false; this.camDist = 0;
    this.acc = { q: new Float32Array(NB * 4), h: new Float32Array(3) }; this.wq = new Float32Array(NB * 4); this.wp = new Float32Array(NB * 3); this.rq = new Float32Array(NB * 4);
    this.blink = 0; this.jaw = 0; this.bt = 1 + Math.random() * 4; this.talk = 0; this.layers = []; this.cu = new Float32Array([.2, .2, .1, .1, .16, .16]); this.cw = new Float32Array(this.cu); this.grip = .25; this.lean = 0; this.pitch = 0; this.sink = 0; this.custom = null; this.root = new THREE.Quaternion();
  }
  setTints(t) { const d = this.crowd.data, o = (this.slot * W + NB * 3) * 4, c = new THREE.Color(); for (let i = 0; i < 3; i++) { c.set(t?.[i] ?? '#ffffff'); d[o + i * 4] = c.r; d[o + i * 4 + 1] = c.g; d[o + i * 4 + 2] = c.b; d[o + i * 4 + 3] = 1; } }
  /** layers: [{c: clip, t: seconds, w: weight}] */
  pose(layers) {
    const a = this.acc, C = this.crowd.clips; let f = true, tot = 0; for (const l of layers) tot += l.w; for (const l of layers) if (l.w > .004) { C.sample(l.c, l.t, l.w / tot, a, f); f = false; }
    const q = a.q; for (let i = 0; i < 84; i += 4) { const n = 1 / Math.hypot(q[i], q[i + 1], q[i + 2], q[i + 3]); q[i] *= n; q[i + 1] *= n; q[i + 2] *= n; q[i + 3] *= n; }
    this.fingers(this.grip, this.grip);
  }
  /** How far the hands should close: fingers left and right, thumbs, index fingers. 0 is flat, 1 a fist. */
  fingers(l, r, tl = l * .8, tr = r * .8, il = l, ir = r) { const w = this.cw; w[0] = l; w[1] = r; w[2] = tl; w[3] = tr; w[4] = il; w[5] = ir; const q = this.acc.q; for (const b of [B.fingL, B.fingR]) { q[b * 4] = q[b * 4 + 1] = q[b * 4 + 2] = 0; q[b * 4 + 3] = 1; } }
  /** Eases the fingers towards where they should be. */
  flex(dt, k = 14) { const e = 1 - Math.exp(-k * dt); for (let i = 0; i < 6; i++) this.cu[i] += (this.cw[i] - this.cu[i]) * e; }
  /** Blinks now and then; the jaw follows the syllables while someone is speaking. */
  expr(dt) { if (this.camDist > 30) return; this.bt -= dt; if (this.bt < 0) this.bt = Math.random() < .12 ? .28 : 1.6 + Math.random() * 4.2; const b = this.shut ? 1 : this.bt < .17 ? Math.sin(this.bt / .17 * Math.PI) : 0; this.blink += (b - this.blink) * Math.min(1, dt * 40); let j = 0; if (this.talk > 0) { this.talk -= dt; this.tt = (this.tt || Math.random() * 9) + dt; j = Math.max(0, .45 + .40 * Math.sin(this.tt * 21) + .35 * Math.sin(this.tt * 13.3 + 1)) * (Math.sin(this.tt * 2.9) > -.75 ? 1 : .1); } this.jaw += (j - this.jaw) * Math.min(1, dt * 22); }
  /** Forward kinematics into world space. */
  solve() {
    const { q, h } = this.acc, J = this.o.J, A = this.o.align, wq = this.wq, wp = this.wp, rq = this.rq, leg = this.o.leg * this.scale;
    _q.setFromAxisAngle(_u.set(0, 1, 0), this.yaw).multiply(this.root); if (this.pitch || this.lean) _q.multiply(_q2.setFromEuler(_e.set(this.pitch, 0, this.lean)));
    _r[0] = _q.x; _r[1] = _q.y; _r[2] = _q.z; _r[3] = _q.w; qmul(wq, 0, _r, 0, q, 0); _v.set(h[0], h[1], h[2]).multiplyScalar(leg).applyQuaternion(_q); wp[0] = this.pos.x + _v.x; wp[1] = this.pos.y + _v.y - this.sink; wp[2] = this.pos.z + _v.z; qmul(rq, 0, wq, 0, A, 0);
    for (let k = 1; k < NB; k++) { const p = PARENT[k]; qmul(wq, k * 4, wq, p * 4, q, k * 4); qmul(rq, k * 4, wq, k * 4, A, k * 4); this.place(k); }
    this.droop(1); if (!this.free) this.level();
  }
  /** Some of the captured actors stood gazing at the ceiling. Bring the chin back down. */
  level() { const r = this.rq; _q.fromArray(r, B.head * 4); _u.set(0, 0, 1).applyQuaternion(_q); const up = Math.asin(clamp(_u.y, -1, 1)) - .03; if (up <= 0 || up > 1.1) return; _u.y = 0; if (_u.lengthSq() < .05) return; _u.normalize(); _v.set(_u.z, 0, -_u.x); for (const [k, w] of [[B.neck, .4], [B.head, .92]]) { _q2.setFromAxisAngle(_v, up * w); _q.fromArray(r, k * 4).premultiply(_q2).toArray(r, k * 4); } this.place(B.head); }
  /** Shoulders slope when the arms hang: the collarbones come down with them. */
  droop(k) { const r = this.rq, w = this.wp; for (const [c, a, f, h, g, s] of DROOP) { const dy = (w[f * 3 + 1] - w[a * 3 + 1]), dx = w[f * 3] - w[a * 3], dz = w[f * 3 + 2] - w[a * 3 + 2], e = Math.max(0, -dy / (Math.hypot(dx, dy, dz) || 1)); const t = -s * .27 * e * k; if (Math.abs(t) < .004) continue; _q.fromArray(r, B.chest * 4); _u.set(0, 0, 1).applyQuaternion(_q); _q2.setFromAxisAngle(_u, t); _q.fromArray(r, c * 4).premultiply(_q2).toArray(r, c * 4); for (const n of [a, f, h, g]) this.place(n); } }
  place(k) { const p = PARENT[k], J = this.o.J, r = this.rq, i = p * 4, s = this.scale, x = (J[k][0] - J[p][0]) * s, y = (J[k][1] - J[p][1]) * s, z = (J[k][2] - J[p][2]) * s, qx = r[i], qy = r[i + 1], qz = r[i + 2], qw = r[i + 3], tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x), w = this.wp; w[k * 3] = w[p * 3] + x + qw * tx + qy * tz - qz * ty; w[k * 3 + 1] = w[p * 3 + 1] + y + qw * ty + qz * tx - qx * tz; w[k * 3 + 2] = w[p * 3 + 2] + z + qw * tz + qx * ty - qy * tx; }
  /** Re-place a chain after its rotations changed. */
  replace(list) { for (const k of list) this.place(k); }
  bone(k, out) { return out.set(this.wp[k * 3], this.wp[k * 3 + 1], this.wp[k * 3 + 2]); }
  /** Point a bone along dir, keeping its rest "front" towards hint. */
  aim(k, childRest, dir, hint, blend = 1) {
    const J = this.o.J; _a.fromArray(childRest).sub(_b.fromArray(J[k])).normalize(); _c.set(0, 0, 1); basis(_a, _c, _m); basis(dir, hint, _n); _q.setFromRotationMatrix(_n).multiply(_q2.setFromRotationMatrix(_m).invert());
    if (blend < 1) { _q2.fromArray(this.rq, k * 4).slerp(_q, blend); _q.copy(_q2); } _q.toArray(this.rq, k * 4);
  }
  /** Turns a hand so it points along dir with the palm facing the way given, whatever body it belongs to. */
  hand(h, dir, palm, blend = 1) {
    const k = B['hand' + h], o = this.o; basis(o.point[h], o.palm[h], _m); basis(dir, palm, _n); _q.setFromRotationMatrix(_n).multiply(_q2.setFromRotationMatrix(_m).invert()); if (blend < 1) { _q2.fromArray(this.rq, k * 4).slerp(_q, blend); _q.copy(_q2); } _q.toArray(this.rq, k * 4); _q.toArray(this.rq, B['fing' + h] * 4); this.place(B['fing' + h]);
  }
  /** Two-bone reach: arm or leg to a world point. */
  reach(a, b, c, target, pole, blend = 1) {
    const J = this.o.J, s = this.scale, L1 = _a.fromArray(J[b]).distanceTo(_b.fromArray(J[a])) * s, L2 = _a.fromArray(J[c]).distanceTo(_b.fromArray(J[b])) * s; this.bone(a, _p0); _d.copy(target).sub(_p0); let L = clamp(_d.length(), .05, (L1 + L2) * .998); _d.normalize();
    const ca = clamp((L1 * L1 + L * L - L2 * L2) / (2 * L1 * L), -1, 1), sa = Math.sqrt(1 - ca * ca); _h.copy(pole).addScaledVector(_d, -pole.dot(_d)).normalize(); _k.copy(_d).multiplyScalar(ca * L1).addScaledVector(_h, sa * L1).add(_p0); _w.crossVectors(_d, _h);
    _g.copy(_k).sub(_p0).normalize(); const hint = _f.copy(_h).multiplyScalar(-1); this.aim(a, J[b], _g, hint, blend); this.place(b); this.bone(b, _k); _g.copy(target).sub(_k).normalize(); this.aim(b, J[c], _g, hint, blend); this.place(c);
  }
  /** Remember the current pose and ease out of it over t seconds. */
  snap(t) { (this.sq ??= new Float32Array(NB * 4)).set(this.rq); (this.sp ??= new Float32Array(NB * 3)).set(this.wp); this.mix = this.mixT = t; this.sx = this.pos.x; this.sy = this.pos.y; this.sz = this.pos.z; }
  ease(dt) { if (!(this.mix > 0)) return; this.mix -= dt; const k = clamp(this.mix / this.mixT), m = k * k * (3 - 2 * k); if (m <= 0) return; const { sq, sp, rq, wp } = this; for (let i = 0; i < NB * 4; i += 4) { const g = rq[i] * sq[i] + rq[i + 1] * sq[i + 1] + rq[i + 2] * sq[i + 2] + rq[i + 3] * sq[i + 3] < 0 ? -m : m; let x = rq[i] * (1 - m) + sq[i] * g, y = rq[i + 1] * (1 - m) + sq[i + 1] * g, z = rq[i + 2] * (1 - m) + sq[i + 2] * g, w = rq[i + 3] * (1 - m) + sq[i + 3] * g; const n = 1 / (Math.hypot(x, y, z, w) || 1); rq[i] = x * n; rq[i + 1] = y * n; rq[i + 2] = z * n; rq[i + 3] = w * n; } for (let i = 0; i < NB * 3; i++) wp[i] = wp[i] * (1 - m) + sp[i] * m; for (let k2 = 1; k2 < NB; k2++) this.place(k2); }
  write() {
    const d = this.crowd.data, r = this.rq, w = this.wp, J = this.o.J, s = this.scale; let o = this.slot * W * 4;
    { const c = this.cu, q = o + (NB * 3 + 3) * 4; for (let i = 0; i < 6; i++) d[q + i] = c[i]; d[o + NB * 12 + 3] = this.blink; d[o + NB * 12 + 7] = this.jaw; }
    for (let k = 0; k < NB; k++, o += 12) {
      const x = r[k * 4], y = r[k * 4 + 1], z = r[k * 4 + 2], q = r[k * 4 + 3], jx = J[k][0], jy = J[k][1], jz = J[k][2];
      const a = (1 - 2 * (y * y + z * z)) * s, b = 2 * (x * y - z * q) * s, c = 2 * (x * z + y * q) * s, e = 2 * (x * y + z * q) * s, f = (1 - 2 * (x * x + z * z)) * s, g = 2 * (y * z - x * q) * s, h = 2 * (x * z - y * q) * s, i = 2 * (y * z + x * q) * s, j = (1 - 2 * (x * x + y * y)) * s;
      d[o] = a; d[o + 1] = b; d[o + 2] = c; d[o + 3] = w[k * 3] - a * jx - b * jy - c * jz; d[o + 4] = e; d[o + 5] = f; d[o + 6] = g; d[o + 7] = w[k * 3 + 1] - e * jx - f * jy - g * jz; d[o + 8] = h; d[o + 9] = i; d[o + 10] = j; d[o + 11] = w[k * 3 + 2] - h * jx - i * jy - j * jz;
    }
  }
}
const DROOP = [['clavL', 'armL', 'foreL', 'handL', 'fingL', 1], ['clavR', 'armR', 'foreR', 'handR', 'fingR', -1]].map(a => a.map(n => typeof n === 'string' ? B[n] : n));
const _r = new Float32Array(4), _e = new THREE.Euler(), _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3(), _d = new THREE.Vector3(), _f = new THREE.Vector3(), _g = new THREE.Vector3(), _h = new THREE.Vector3(), _k = new THREE.Vector3(), _p0 = new THREE.Vector3(), _w = new THREE.Vector3(), _n = new THREE.Matrix4(), _x = new THREE.Vector3(), _y = new THREE.Vector3(), _z = new THREE.Vector3();
export function basis(dir, hint, m) { _x.copy(dir).normalize(); _z.copy(hint).addScaledVector(_x, -hint.dot(_x)); if (_z.lengthSq() < 1e-6) _z.set(0, 1, 0).addScaledVector(_x, -_x.y); _z.normalize(); _y.crossVectors(_z, _x); return m.makeBasis(_x, _y, _z); }
