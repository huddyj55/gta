// Light and air. One set of uniforms is shared by every material, so sky, haze, sea and town always agree.
import * as THREE from 'three';
import { clamp, lerp, smooth, wrap } from '../lib/util.js';
import { DOMAIN } from '../world/layout.js';

const v3 = (...a) => ({ value: new THREE.Vector3(...a) }), f1 = x => ({ value: x }), blank = (() => { const t = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); t.needsUpdate = true; return t; })(), dark = (() => { const t = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); t.needsUpdate = true; return t; })();
export const U = {
  uTime: f1(0), uSunDir: v3(0, 1, 0), uSunCol: v3(1, 1, 1), uZen: v3(), uHor: v3(), uGlow: v3(), uFogA: v3(), uFogB: v3(), uFogD: f1(.0011), uNight: f1(0), uLit: f1(0), uWet: f1(0), uCover: f1(.45),
  uVis: { value: blank }, uLamp: { value: dark }, uBox: { value: new THREE.Vector4(DOMAIN.x0, DOMAIN.z0, 1 / (DOMAIN.x1 - DOMAIN.x0), 1 / (DOMAIN.z1 - DOMAIN.z0)) }, uNoise: { value: blank }, uBounce: v3(),
  uHead: v3(), uHeadDir: v3(0, 0, 1), uHeadI: f1(0), uFlash: { value: new THREE.Vector4(0, 0, 0, 0) }, uWN: f1(0), uWL: { value: Array.from({ length: 16 }, () => new THREE.Vector4(0, 0, 0, 0)) }, uWC: { value: Array.from({ length: 16 }, () => new THREE.Vector3()) },
};
/** Lamps and car lights mirrored in anything wet: long streaks towards the viewer, as on real asphalt. */
export const GLINT = `uniform vec4 uWL[WETL]; uniform vec3 uWC[WETL]; uniform float uWN;
vec3 glints(vec3 p,vec3 n,float r){ vec3 V=normalize(cameraPosition-p),T=normalize(vec3(V.x,0.,V.z)+1e-5),s=vec3(0.); T=normalize(T-n*dot(T,n)); float a=r*r,a2=a*a; for(int i=0;i<WETL;i++){ if(float(i)>=uWN) break; vec3 l=uWL[i].xyz-p; float d2=dot(l,l)+.6; l*=inversesqrt(d2); vec3 h=normalize(l+V); float nh=max(dot(n,h),0.),vh=max(dot(V,h),0.),ht=dot(h,T); vec3 e=h-n*nh-T*ht; float q=nh*nh*a2+ht*ht*.16+dot(e,e)*1.6; s+=uWC[i]*(a2/(3.1416*q*q))*(.03+.97*pow(1.-vh,5.))*max(dot(n,l),0.)/(4.*vh*vh+.05)*uWL[i].w/d2; } return s; }`;

export const SKYF = `
vec3 skyBase(vec3 d){ float y=clamp(d.y,0.,1.), s=dot(d,uSunDir)*.5+.5; vec3 c=mix(uHor,uZen,pow(smoothstep(-.02,.95,y),.52)); float g=pow(1.-y,8.)*(.05+.95*pow(s,4.)); c=mix(c,uGlow,clamp(g*.92,0.,1.)); return c+uGlow*pow(max(s*2.-1.,0.),6.)*.10; }`;
export const SKY_GLSL = `
uniform vec3 uSunDir,uSunCol,uZen,uHor,uGlow; uniform float uNight;${SKYF}`;
const FOG_V_PARS = `
#ifdef USE_FOG
varying vec3 vWP;
#endif`;
const FOG_V = `
#ifdef USE_FOG
{ vec4 q=vec4(transformed,1.);
#ifdef USE_INSTANCING
q=instanceMatrix*q;
#endif
vWP=(modelMatrix*q).xyz; }
#endif`;
const FOG_F_PARS = `
#ifdef USE_FOG
varying vec3 vWP; uniform vec3 fogColor; uniform vec3 uFogA,uFogB,uBounce; uniform float uFogD,uTime,uLit; uniform sampler2D uVis,uLamp; uniform vec4 uBox; uniform vec3 uHead,uHeadDir; uniform float uHeadI; uniform vec4 uFlash;
#ifndef SKY_PARS
#define SKY_PARS
uniform vec3 uSunDir,uSunCol; uniform float uNight;
#endif
vec3 haze(vec3 c,vec3 p){ vec3 v=p-cameraPosition; float L=length(v); vec3 d=v/max(L,.001); float h=max(cameraPosition.y,0.),k=.0085; float a=uFogD*exp(-k*h)*L*(abs(d.y)>.002?(1.-exp(-k*d.y*L))/(k*d.y*L):1.); float f=1.-exp(-a*1.05-a*a*.22); float s=pow(max(dot(d,uSunDir),0.),5.); return mix(c,mix(uFogA,uFogB,s*.85+.15*smoothstep(-.4,1.,dot(d,uSunDir))),min(f,.965)); }
float skySeen(vec3 p,vec3 n){ vec2 q=(p.xz+n.xz*1.6-uBox.xy)*uBox.zw; vec4 v=texture2D(uVis,q); float h=max(p.y-v.a*255.*.75,0.); return h<4.?mix(v.r,v.g,h*.25):mix(v.g,v.b,min((h-4.)/9.,1.)); }
vec3 lamps(vec3 p,vec3 n){ vec2 q=(p.xz+n.xz*.8-uBox.xy)*uBox.zw; float g=texture2D(uVis,q).a*255.*.75; float h=max(p.y-g,0.); vec3 l=texture2D(uLamp,q).rgb; return l*l*exp(-max(h-3.2,0.)*.42)*(.55+.45*clamp(n.y+.35,0.,1.)); }
#ifdef WETL
${GLINT}
#endif
#endif`;

export function patchShaders() {
  const C = THREE.ShaderChunk; C.fog_pars_vertex = FOG_V_PARS; C.fog_vertex = FOG_V; C.fog_pars_fragment = FOG_F_PARS; C.fog_fragment = '#ifdef USE_FOG\ngl_FragColor.rgb=haze(gl_FragColor.rgb,vWP);\n#endif';
  // One sun, two shadow maps: a sharp one that follows the player and a town-wide one that is redrawn rarely.
  const a = C.lights_fragment_begin, i0 = a.indexOf('#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )'), i1 = a.indexOf('#if ( NUM_RECT_AREA_LIGHTS > 0 )');
  C.lights_fragment_begin = a.slice(0, i0) + `
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
{ DirectionalLight dl=directionalLights[0]; getDirectionalLightInfo(dl,directLight); float sv=1.;
#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 1
if(receiveShadow){ vec3 c0=vDirectionalShadowCoord[0].xyz; vec2 e=abs(c0.xy-.5)*2.; float k=smoothstep(.80,.97,max(e.x,e.y)), n=1., f=1.;
DirectionalLightShadow s0=directionalLightShadows[0], s1=directionalLightShadows[1];
if(k<1.) n=getShadow(directionalShadowMap[0],s0.shadowMapSize,s0.shadowIntensity,s0.shadowBias,s0.shadowRadius,vDirectionalShadowCoord[0]);
if(k>0.) f=getShadow(directionalShadowMap[1],s1.shadowMapSize,s1.shadowIntensity,s1.shadowBias,s1.shadowRadius,vDirectionalShadowCoord[1]);
sv=mix(n,f,k); }
#endif
directLight.color*=sv; RE_Direct(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight); }
#endif
` + a.slice(i1);
  C.lights_fragment_maps += `
#if defined( USE_FOG ) && defined( RE_IndirectDiffuse )
{ vec3 wN=normalize((vec4(geometryNormal,0.)*viewMatrix).xyz); float sk=skySeen(vWP,wN);
#ifdef KIT_AO
sk*=vKitAO;
#endif
iblIrradiance*=.22+.78*sk; irradiance+=uBounce*(.35+.65*sk)*(.6-.4*wN.y);
#ifdef RE_IndirectSpecular
radiance*=.18+.82*smoothstep(0.,.8,sk);
#ifdef USE_CLEARCOAT
clearcoatRadiance*=.25+.75*smoothstep(0.,.7,sk);
#endif
#endif
irradiance+=lamps(vWP,wN)*uLit*10.5;
if(uFlash.w>.01){ vec3 fv=uFlash.xyz-vWP; float fd=dot(fv,fv); irradiance+=vec3(1.,.66,.30)*uFlash.w*(.22+.78*max(dot(wN,fv*inversesqrt(fd+1e-4)),0.))/(.12+fd); }
if(uHeadI>0.){ vec3 hv=vWP-uHead; float hl=length(hv); vec3 hd=hv/max(hl,.01); float ha=smoothstep(.80,.985,dot(hd,uHeadDir))*uHeadI/(1.+hl*.06+hl*hl*.0045); irradiance+=vec3(1.,.88,.66)*ha*(.22+.78*max(dot(wN,-hd),0.)); } }
#endif`;
  THREE.Material.prototype.onBeforeCompile = function (s) { for (const k in U) s.uniforms[k] = U[k]; };
}

const K = (a, zen, hor, glow, sun, si, fogA, fogB, d) => ({ a, zen: new THREE.Color(zen), hor: new THREE.Color(hor), glow: new THREE.Color(glow), sun: new THREE.Color(sun), si, fogA: new THREE.Color(fogA), fogB: new THREE.Color(fogB), d });
const KEYS = [   // by sun height in degrees: sky, sunlight, haze
  K(-14, '#0b1524', '#1d2d40', '#243342', '#8fb0de', .42, '#141f2b', '#1a2836', .00085),
  K(-6, '#15264a', '#3f4d66', '#8a624c', '#8fb0de', .20, '#2a3748', '#594844', .00088),
  K(-1, '#2f4d80', '#9592a0', '#f59650', '#ff9450', .8, '#66718a', '#dc9668', .0009),
  K(4, '#4876ab', '#bdb8ae', '#ffbe78', '#ffa757', 4.0, '#8c99a8', '#f0b880', .00086),
  K(12, '#437fbc', '#b9cbd5', '#ffd9a0', '#ffc27c', 5.9, '#9bb0be', '#eccb9a', .00074),
  K(26, '#3f83c6', '#b8d0de', '#f8e6c8', '#ffdcae', 6.5, '#a5bccb', '#e2d6be', .00064),
  K(44, '#3c83ca', '#bcd5e2', '#f4ecdc', '#ffe8ca', 6.7, '#aac3d1', '#dcdacd', .0006),
];
const tmp = new THREE.Color();
export class Atmosphere {
  constructor(renderer, scene, Q) {
    this.r = renderer; this.scene = scene; this.Q = Q; this.hour = 16.1; this.speed = 1 / 60; scene.fog = new THREE.Fog(0xffffff, 1, 1000); this.envHour = -99; this.farHour = -99; this.night = 0;
    const mk = (size, half, near, far) => { const l = new THREE.DirectionalLight(0xffffff, 0); l.castShadow = true; l.shadow.mapSize.set(size, size); const c = l.shadow.camera; c.left = c.bottom = -half; c.right = c.top = half; c.near = near; c.far = far; scene.add(l, l.target); return l; };
    this.sun = mk(Q.shadow, Q.shadowR, 1, 700); this.far = mk(Q.shadowFar, 640, 1, 2600); this.sun.shadow.camera.layers.mask = 2; this.far.shadow.camera.layers.mask = 4; this.sun.shadow.radius = 1.6; this.far.shadow.radius = 1.4; this.sun.shadow.bias = -.00025; this.sun.shadow.normalBias = .045; this.far.shadow.bias = -.0008; this.far.shadow.normalBias = .75; this.far.shadow.autoUpdate = false; this.sun.intensity = 1;
    this.pm = new THREE.PMREMGenerator(renderer); this.skyMat = this.dome(); this.sky = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 24), this.skyMat); this.sky.frustumCulled = false; this.sky.renderOrder = 50; scene.add(this.sky);
    this.envScene = new THREE.Scene(); this.envMat = this.dome(true); this.envScene.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), this.envMat)); this.lightDir = new THREE.Vector3();
  }
  dome(env) {
    return new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, depthTest: !env, fog: false, toneMapped: false, uniforms: { ...U, uGround: this.ground ??= v3(.2, .18, .15) }, defines: env ? { ENV: 1 } : {},
      vertexShader: env ? 'varying vec3 vD; void main(){ vD=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }' : 'varying vec3 vD; void main(){ vD=position; vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position*100.,1.); gl_Position=p.xyww; gl_Position.z*=.999999; }',
      fragmentShader: `varying vec3 vD; uniform sampler2D uNoise; uniform float uTime,uCover; uniform vec3 uGround,uFogA,uFogB; ${SKY_GLSL}
float dens(vec2 p){ float a=texture2D(uNoise,p*.034).r, b=texture2D(uNoise,p*.108+.3).r, c=texture2D(uNoise,p*.41-uTime*.0007).r; return a*.60+b*.28+c*.13; }
void main(){ vec3 d=normalize(vD); vec3 c=skyBase(d); float s=max(dot(d,uSunDir),0.);
#ifdef ENV
c=mix(vec3(dot(c,vec3(.3,.55,.15))),c,.62)*.86; c+=uSunCol*pow(s,24.)*.22; { float az=atan(d.x,d.z)*3.1831; float i=floor(az*2.),f=fract(az*2.); float hh=.10+.17*fract(sin(i*12.98)*43758.5); float b=step(d.y,hh*(.85+.15*step(.5,f)))*step(0.,d.y); float sl=max(dot(normalize(vec3(-d.x,0.,-d.z)),uSunDir),0.); vec3 wc=mix(vec3(.58,.42,.26),vec3(.62,.54,.42),fract(i*.37)); c=mix(c,wc*(uSunCol*sl*.30+uZen*.30+uHor*.22)*(1.-.35*step(.55,fract(d.y*42.))),b*.92); } if(d.y<0.) c=mix(mix(uFogA,uFogB,pow(s,3.))*.9,uGround,smoothstep(0.,-.18,d.y));
#else
if(d.y>-.02){ float hz=smoothstep(.0,.16,d.y); vec2 p=d.xz/(d.y+.10)*1.25+vec2(uTime*.0035,uTime*.0012); float q=dens(p); float lim=1.-uCover; float a=smoothstep(lim,lim+.20,q)*hz;
 vec2 sd=normalize(uSunDir.xz+1e-4)*(.55/(uSunDir.y+.35)); float q2=dens(p+sd*.55), q3=dens(p+sd*1.5); float sh=clamp(1.-(max(q2-lim,0.)*2.6+max(q3-lim,0.)*1.6),0.,1.); vec3 lit=uSunCol*(.17+.34*pow(s,6.))+uGlow*.36, shd=mix(uZen,uHor,.62)*.80; vec3 cl=mix(shd,lit,sh*(.55+.45*(1.-a*.4))); cl+=uSunCol*pow(s,10.)*(1.-a)*.35;
 float ci=texture2D(uNoise,p*vec2(.022,.075)+.7).g; a=max(a,smoothstep(.56,.95,ci)*.34*hz); c=mix(c,mix(cl,c,smoothstep(.16,.02,d.y)*.55),a*.93);
 c+=uSunCol*(smoothstep(.99955,.99985,s)*16.+pow(s,420.)*.9+pow(s,48.)*.09)*(1.-a*.88)*(1.-uNight*.85);
 if(uNight>.01){ vec3 q0=d*150.,g=floor(q0); float h=fract(sin(dot(g,vec3(12.98,78.23,37.71)))*43758.5),m=fract(h*913.); vec3 o=fract(q0)-.5-(vec3(m,fract(m*57.),fract(m*131.))-.5)*.5; float r=length(o-d*dot(o,d)); c+=mix(vec3(1.,.86,.70),vec3(.78,.88,1.),fract(m*311.))*step(.990,h)*smoothstep(.17,.03,r)*(.25+2.6*m*m*m)*(.85+.15*sin(uTime*3.+h*90.))*uNight*(1.-a)*smoothstep(.02,.3,d.y); } }
c=mix(c,mix(uFogA,uFogB,pow(s,5.)*.85+.1),smoothstep(.045,-.03,d.y));
#endif
gl_FragColor=vec4(c,1.); }` });
  }
  /** Sun height in degrees and compass angle for a clock hour. */
  static sunAt(h) { const t = (h - 6.75) / 10.5; const e = t >= 0 && t <= 1 ? 37 * Math.sin(Math.PI * t) : -24 * Math.sin(Math.PI * clamp(((h - 17.25 + 24) % 24) / 13.5)); return { e, az: lerp(1.35, -1.42, t) }; }
  update(dt, focus, cam) {
    const night = this.hour > 17.6 || this.hour < 6.4; if (!this.frozen) this.hour = (this.hour + dt * this.speed * (night ? 2.1 : 1)) % 24; const { e, az } = Atmosphere.sunAt(this.hour), L = this.lightDir; let i = 0; while (i < KEYS.length - 2 && e > KEYS[i + 1].a) i++;
    const A = KEYS[i], B = KEYS[i + 1], t = clamp((e - A.a) / (B.a - A.a)), mix = (k, u, s = 1) => { tmp.copy(A[k]).lerp(B[k], t).multiplyScalar(s); u.value.set(tmp.r, tmp.g, tmp.b); };
    const moon = e < -4, el = (moon ? 34 : Math.max(e, 1.2)) * Math.PI / 180, a = moon ? -.75 : az; L.set(Math.sin(a) * Math.cos(el), Math.sin(el), Math.cos(a) * Math.cos(el)); U.uSunDir.value.copy(moon ? L : L);
    const si = lerp(A.si, B.si, t) * (Math.abs(e + 4) < 1.5 ? Math.abs(e + 4) / 1.5 : 1); mix('zen', U.uZen); mix('hor', U.uHor); mix('glow', U.uGlow); mix('fogA', U.uFogA); mix('fogB', U.uFogB); mix('sun', U.uSunCol, si); U.uFogD.value = lerp(A.d, B.d, t); U.uNight.value = smooth(-1, -9, e); U.uLit.value = smooth(3.5, -3, e); U.uTime.value += dt; this.e = e; this.night = U.uNight.value;
    const g = Math.max(L.y, .05) * si; U.uBounce.value.set(U.uSunCol.value.x * .105, U.uSunCol.value.y * .088, U.uSunCol.value.z * .070).multiplyScalar(clamp(L.y * 1.7 + .12)); this.ground.value.set(.055, .047, .038).multiplyScalar(1.2 + g * 2.4);
    this.sun.color.setRGB(U.uSunCol.value.x, U.uSunCol.value.y, U.uSunCol.value.z); this.fr = (this.fr || 0) + 1; const sk = this.Q.shadowSkip || 1; this.sun.shadow.autoUpdate = false; if (this.fr % sk === 0 || !this.sun.shadow.map) { this.aimShadow(this.sun, focus, this.Q.shadowR * 2 / this.Q.shadow, 320); this.sun.shadow.needsUpdate = true; }
    if (Math.abs(this.hour - this.envHour) > .22 || (night && Math.abs(this.hour - this.envHour) > .1 && this.night < 1)) { this.envHour = this.hour; const rt = this.pm.fromScene(this.envScene, 0, .1, 100, { size: 64 }); this.scene.environment = rt.texture; this.old?.dispose(); this.old = rt; }
    this.scene.environmentIntensity = lerp(1.0, .85, this.night); const mv = Math.hypot(focus.x - (this.fx ?? 1e9), focus.z - (this.fz ?? 1e9)); if (Math.abs(wrap((this.hour - this.farHour) / 24 * 6.283)) > .012 || this.dirty || mv > 1e8) { this.farHour = this.hour; this.fx = focus.x; this.fz = focus.z; this.dirty = false; this.aimShadow(this.far, _c.set(20, 10, -190), 1280 / this.Q.shadowFar, 1300); this.far.shadow.needsUpdate = true; }
    this.sky.position.copy(cam.position);
  }
  aimShadow(l, c, texel, back) { // snap to texels so edges do not crawl
    const L = this.lightDir; _r.crossVectors(_up, L).normalize(); _u.crossVectors(L, _r); const x = Math.round(c.dot(_r) / texel) * texel, y = Math.round(c.dot(_u) / texel) * texel, z = c.dot(L); l.target.position.set(0, 0, 0).addScaledVector(_r, x).addScaledVector(_u, y).addScaledVector(L, z); l.position.copy(l.target.position).addScaledVector(L, back); l.target.updateMatrixWorld(); l.updateMatrixWorld();
  }
}
const _r = new THREE.Vector3(), _u = new THREE.Vector3(), _c = new THREE.Vector3(), _up = new THREE.Vector3(0, 1, 0);

export function cloudNoise(n = 256) { // tileable value noise: R billow, G streaks
  const d = new Uint8Array(n * n * 4), lat = f => { const a = new Float32Array(f * f); let s = f * 7919; for (let i = 0; i < a.length; i++) { s = (s * 16807) % 2147483647; a[i] = s / 2147483647; } return (x, y) => { x *= f; y *= f; const i = Math.floor(x), j = Math.floor(y); let u = x - i, v = y - j; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v); const g = (p, q) => a[((q % f + f) % f) * f + ((p % f + f) % f)]; return lerp(lerp(g(i, j), g(i + 1, j), u), lerp(g(i, j + 1), g(i + 1, j + 1), u), v); }; }, O = [4, 8, 16, 32, 64, 128].map(lat);
  for (let y = 0, k = 0; y < n; y++) for (let x = 0; x < n; x++, k += 4) { const u = x / n, v = y / n; let s = 0, a = .5, t = 0; for (const o of O) { s += o(u, v) * a; t += a; a *= .52; } let r = 0, b = .5, q = 0; for (const o of O) { r += (1 - Math.abs(o(u + .37, v + .11) * 2 - 1)) * b; q += b; b *= .55; } d[k] = clamp((s / t - .5) * 1.75 + .5) * 255; d[k + 1] = clamp((r / q - .5) * 1.7 + .45) * 255; d[k + 2] = O[4](u, v) * 255; d[k + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.needsUpdate = true; return t;
}
