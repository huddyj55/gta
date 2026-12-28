// The surface library: one texture array serves walls, roofs, streets and hills, so the town draws in very few calls.
import * as THREE from 'three';
import { drawSigns, U1 } from '../world/signs.js';
export const LAYERS = ['stucco', 'stone', 'coppi', 'louvre', 'planks', 'paint', 'glass', 'corrugated', 'concrete', 'canvas', 'brick', 'asphalt', 'cobble', 'slabs', 'grass', 'sand', 'rock', 'gravel', 'scales', 'weather'];
export const L = Object.fromEntries(LAYERS.map((n, i) => [n, i]));
const TILE = [3.2, 2.6, 1.9, 1.05, 1.3, 2, 2.5, 1.5, 3, 1.2, 1.15, 3.6, 1.85, 1.75, 3.4, 4, 7, 3.2, 1.7, 8, U1, U1, U1, U1], NL = 24;
export const GFX = { simple: false };
export const uSurf = { value: null }, uSurfN = { value: null };

export async function loadSurfaces(base, own, size, aniso, onStep) {
  const load = src => own(src).then(b => new Promise((ok, no) => { const i = new Image(); i.onload = () => { URL.revokeObjectURL(b); ok(i); }; i.onerror = () => no(new Error('Could not load ' + src)); i.src = b; }));
  const [a, b] = await Promise.all([load(base + 'surfaces.webp'), load(base + 'surfaces_n.webp')]);
  const make = (img, srgb) => {
    const c = document.createElement('canvas'); c.width = c.height = size; const x = c.getContext('2d', { willReadFrequently: true }), d = new Uint8Array(size * size * 4 * NL); x.imageSmoothingQuality = 'high';
    for (let i = 0; i < 20; i++) { x.drawImage(img, i % 4 * 512, (i >> 2) * 512, 512, 512, 0, 0, size, size); d.set(x.getImageData(0, 0, size, size).data, i * size * size * 4); }
    if (srgb) drawSigns(size).forEach((p, i) => flip(p, size, d, (20 + i) * size * size * 4)); else for (let i = 20 * size * size * 4; i < d.length; i += 4) { d[i] = d[i + 1] = 128; d[i + 2] = 140; d[i + 3] = 255; }
    const t = new THREE.DataArrayTexture(d, size, size, NL); t.format = THREE.RGBAFormat; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true; return t;
  };
  uSurf.value = make(a, true); onStep?.(); uSurfN.value = make(b, false);
}
const flip = (p, n, d, o) => { for (let y = 0; y < n; y++) d.set(p.subarray(y * n * 4, y * n * 4 + n * 4), o + (n - 1 - y) * n * 4); };
const PARS = `
uniform highp sampler2DArray uSurf,uSurfN; const float TILE[24]=float[24](${TILE.map(t => (1 / t).toFixed(4)).join(',')});
vec3 bump(vec3 N,vec3 P,vec2 uv,vec2 n,float k){ vec3 q0=dFdx(P),q1=dFdy(P); vec2 s0=dFdx(uv),s1=dFdy(uv); vec3 a=cross(q1,N),b=cross(N,q0); vec3 T=a*s0.x+b*s1.x,B=a*s0.y+b*s1.y; float d=max(dot(T,T),dot(B,B)); return d<=0.?N:normalize(N+(T*n.x+B*n.y)*inversesqrt(d)*k); }`;

/** Buildings, props, boats, vehicles' plain parts: vertex colour x surface layer. */
export function kitMaterial(opts = {}) {
  const m = new THREE.MeshStandardMaterial({ metalness: 0, roughness: 1, side: opts.double ? THREE.DoubleSide : THREE.FrontSide }), base = THREE.Material.prototype.onBeforeCompile;
  m.onBeforeCompile = s => {
    base.call(m, s); s.uniforms.uSurf = uSurf; s.uniforms.uSurfN = uSurfN; s.defines = { ...s.defines, KIT_AO: '', WETL: GFX.simple ? 6 : 16, ...(GFX.simple && { LOWQ: '' }) };
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aK; attribute vec3 aC; attribute vec2 aU; flat varying vec4 vK; varying vec3 vC; varying vec2 vU; varying float vKitAO; varying vec3 vWN;`).replace('#include <begin_vertex>', `#include <begin_vertex>
vK=vec4(aK.x,aK.z/255.,aK.w,0.); vKitAO=aK.y/255.; vC=aC*aC*(aC*.3053+.6947)+aC*.0; vU=aU;`).replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
vWN=normal;
#ifdef USE_INSTANCING
vWN=mat3(instanceMatrix)*normal;
#endif
vWN=normalize(mat3(modelMatrix)*vWN);`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
flat varying vec4 vK; varying vec3 vC; varying vec2 vU; varying float vKitAO; varying vec3 vWN; ${PARS}
float h1(float n){ return fract(sin(n)*43758.5453); }`)
      .replace('#include <map_fragment>', `
int ly=int(vK.x+.5); float fl=vK.z, seed=vK.y; vec2 kuv=vU*TILE[ly]; vec4 tC=texture(uSurf,vec3(kuv,float(ly))); vec4 tN=texture(uSurfN,vec3(kuv,float(ly))); vec3 kc=vC*tC.rgb; float kr=tN.b, km=0.; vec3 kEm=vec3(0.); vec2 kn=tN.rg*2.-1.;
bool wall=ly==0||ly==1||ly==8||ly==10;
if(wall){ vec2 q=vec2(vWP.x*abs(vWN.z)+vWP.z*abs(vWN.x)+seed*37.,vWP.y); vec3 w=texture(uSurf,vec3(q*vec2(.085,.055),19.)).rgb;
#ifdef LOWQ
vec3 w2=w.brg;
#else
vec3 w2=texture(uSurf,vec3(q*vec2(.31,.045)+.4,19.)).rgb;
#endif
 float up=vU.y; float st=smoothstep(.46,.80,w.r)*.22+smoothstep(.55,.92,w2.g)*.20; kc*=1.-st*(.55+.45*seed); kc=mix(kc,kc*vec3(.70,.67,.60),smoothstep(1.35+w.b*.9,.0,up)*.72*step(-.5,up)); if(ly==0&&seed>.42){ float pe=smoothstep(.70,.735,w.r*.62+w2.r*.42+seed*.05-min(up,9.)*.008); vec4 bk=texture(uSurf,vec3(vU*TILE[1],1.)); kc=mix(kc,bk.rgb*vec3(.74,.62,.50),pe); kn=mix(kn,texture(uSurfN,vec3(vU*TILE[1],1.)).rg*2.-1.,pe); } }
else if(ly==2){ float w=texture(uSurf,vec3(vWP.xz*.041,19.)).r; kc*=.82+.34*w; }
if(ly==6){ // glass: curtain, dark room behind, lamp light at night
 vec2 g=vU; float s1=h1(seed*91.7+3.1),s2=h1(seed*57.3+7.7); vec3 V=normalize(cameraPosition-vWP), N=normalize(vWN), T=normalize(cross(vec3(0.,1.,0.),N)+vec3(1e-5)); vec3 vt=vec3(dot(V,T),V.y,max(dot(V,N),.08)); bool shop=fl>1.5&&fl<2.5; float dep=shop?3.4:1.6;
 vec2 rm=shop?vec2(3.4,2.9):vec2(2.6,2.7); vec2 pq=shop?vec2(vWP.x*T.x+vWP.z*T.z,g.y):vec2(g.x+.8,g.y+.7); vec2 cell=floor(pq/rm); vec2 f=pq-cell*rm; vec3 rd=vec3(-vt.xy,vt.z)/vt.z; float tz=dep; vec2 tm=(step(vec2(0.),rd.xy)*rm-f)/(rd.xy+sign(rd.xy)*1e-4+1e-5); float t=min(tz,min(tm.x,tm.y)); vec3 hp=vec3(f+rd.xy*t,t); float rh=h1(cell.x*17.3+seed*9.);
 vec3 rc=mix(vec3(.30,.25,.20),vec3(.22,.26,.27),rh); if(t<tz-.001) rc*=tm.x<tm.y?.75:(rd.y<0.?.55:1.25); else if(shop){ float sh=step(.86,fract(hp.y*1.9)); float it=h1(floor(hp.x*4.2)+floor(hp.y*1.9)*7.+cell.x*3.); rc=mix(mix(rc,vec3(it,h1(it*7.),h1(it*13.))*.42+.08,step(.25,it)*step(fract(hp.y*1.9),.45+it*.3)),vec3(.16,.10,.06),sh); }
 float day=.55*(1.-uNight)*exp(-t*.55); float on=step(shop?.45:.56,s2)*uLit; vec3 warm=mix(vec3(1.,.62,.28),vec3(1.,.80,.52),s1); kc=rc*vC*day*.9; float cu=shop?0.:step(s1,.62); float edge=smoothstep(.0,.04,abs(g.x-.45)-mix(.12,.36,s1)); vec3 cloth=mix(vec3(.74,.70,.62),vec3(.62,.48,.40),s2)*(.72+.28*sin(g.x*70.)); kc=mix(kc,cloth*.42*(1.-uNight*.9),cu*edge); kEm=on*warm*mix(rc*3.2*exp(-t*.25),cloth*.9,cu*edge)*(shop?1.5:1.); kr=.06+tN.b*.2; if(fl>4.5){ kc=vC*.35; kEm=vC*uLit*3.4*(fl>5.5?step(.3,fract(uTime*.7+seed)):1.); kr=.3; } }
else if(fl>3.5&&fl<4.5) kEm=kc*uLit*3.2; else if(fl>6.5) { kEm=vC*(uLit*5.+.25); }
if(ly==5){ km=fl>.5&&fl<1.5?1.:0.; kr=km>.5?.24:kr; }
kr=mix(kr,kr*.45,uWet*step(.6,vWN.y)); diffuseColor.rgb=kc;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(kr,.04,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=km;').replace('#include <normal_fragment_maps>', 'normal=bump(normal,-vViewPosition,vU,kn,1.);').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=kEm;').replace('#include <opaque_fragment>', `if(uWet>.01&&vWN.y>.6) { vec3 gz=glints(vWP,normalize((vec4(normal,0.)*viewMatrix).xyz),.30); outgoingLight+=gz/(1.+gz.r*.42)*uWet*uLit*.55; }
#include <opaque_fragment>
if(uWet>.01&&vWN.y>.6) gl_FragColor.a=1.-uWet*.34*(.03+.97*pow(1.-max(normalize(cameraPosition-vWP).y,0.),4.));`).replace('uniform vec3 diffuse;', 'uniform vec3 diffuse; uniform float uWet;');
  };
  m.customProgramCacheKey = () => 'kit' + (opts.double ? 2 : 1) + (GFX.simple ? 'L' : ''); (GFX.mats ??= []).push(m); return m;
}

/** Streets and land. aG: layer A, layer B, blend, flag. aD: kerb distance, pavement width. */
export function groundMaterial() {
  const m = new THREE.MeshStandardMaterial({ metalness: 0, roughness: 1 }), base = THREE.Material.prototype.onBeforeCompile;
  m.onBeforeCompile = s => {
    base.call(m, s); s.uniforms.uSurf = uSurf; s.uniforms.uSurfN = uSurfN; s.defines = { ...s.defines, WETL: GFX.simple ? 6 : 16, ...(GFX.simple && { LOWQ: '' }) };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aG; attribute vec2 aD; flat varying vec2 vL; varying float vB; varying vec2 vD;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvL=aG.xy; vB=aG.z/255.; vD=aD;');
    s.fragmentShader = s.fragmentShader.replace('uniform vec3 diffuse;', 'uniform vec3 diffuse; uniform float uWet;').replace('#include <common>', `#include <common>\nflat varying vec2 vL; varying float vB; varying vec2 vD; ${PARS}`).replace('#include <map_fragment>', `
vec2 gp=vWP.xz; int la=int(vL.x+.5), lb=int(vL.y+.5); vec3 wm=texture(uSurf,vec3(gp*.021,19.),2.2).rgb, wm2=texture(uSurf,vec3(gp*.0057+.3,19.),1.6).rgb; vec4 cA=texture(uSurf,vec3(gp*TILE[la],float(la))), nA=texture(uSurfN,vec3(gp*TILE[la],float(la)));
float bl=smoothstep(.30,.70,vB+(wm.r-.5)*.55); vec3 gc=cA.rgb; vec3 gn=nA.rgb; if(la!=lb&&bl>.002){ vec4 cB=texture(uSurf,vec3(gp*TILE[lb],float(lb))), nB=texture(uSurfN,vec3(gp*TILE[lb],float(lb))); gc=mix(gc,cB.rgb,bl); gn=mix(gn,nB.rgb,bl); }
int lm=bl>.5?lb:la; if(vD.y<-.5){ float fr=smoothstep(140.,620.,length(vViewPosition)); if(fr>.01){ vec3 f1=texture(uSurf,vec3(gp*.0021+vWP.y*.0013,19.)).rgb, f2=texture(uSurf,vec3(gp*.0093+.17,19.)).rgb; float up=normalize(vNormal*mat3(viewMatrix)).y; float scrub=smoothstep(.36,.60,f1.r*.60+f2.g*.45+(up-.80)*.60-max(vWP.y-170.,0.)*.00072); vec3 lime=mix(vec3(.20,.180,.150),vec3(.36,.325,.27),f2.r*.6+f1.b*.4), maq=mix(vec3(.060,.070,.034),vec3(.135,.130,.062),f2.b); gc=mix(gc,mix(lime,maq,scrub)*(.82+.36*f1.b),fr*.86); } }
#ifndef LOWQ
if(la==11){ vec2 q3=mat2(.8,.6,-.6,.8)*gp*TILE[11]*.77+.13; float k3=smoothstep(.40,.60,texture(uSurf,vec3(gp*.013+.6,19.)).g); gc=mix(gc,texture(uSurf,vec3(q3,11.)).rgb,k3); gn=mix(gn,texture(uSurfN,vec3(q3,11.)).rgb,k3); }
if(la==11){ float nr=smoothstep(14.,3.,length(vViewPosition))*.5; if(nr>.01){ vec2 q2=gp.yx*TILE[11]*2.7+.31; gc=mix(gc,texture(uSurf,vec3(q2,11.)).rgb,nr); gn=mix(gn,texture(uSurfN,vec3(q2,11.)).rgb,nr); } }
if(lm==14){ vec3 c2=texture(uSurf,vec3(gp*TILE[14]*.31+.2,14.)).rgb; gc=mix(gc,c2,.45)*mix(vec3(.80,.86,.70),vec3(1.12,1.02,.86),wm2.r); } if(lm==16){ vec3 c2=texture(uSurf,vec3(vWP.xy*.09,16.)).rgb; gc=mix(gc,c2,.5)*mix(.82,1.1,wm2.r); }
#endif

float gr=gn.b; float d=vD.x; if(la==11||la==8) gn.rg=mix(vec2(.5),gn.rg,.45); if(la==8) gc*=.80; if(vD.y>-.5){ if(d<0.){ if(la==11) gc*=vec3(.86,.90,.90); gc*=.80+.30*wm2.r; gc*=1.-.24*smoothstep(-.7,-.05,d)-.12*smoothstep(.55,.9,wm.g)*smoothstep(-2.4,-.4,d); } else if(vD.y>.5&&d<.30){ gc=vec3(.60,.58,.54)*(.80+.3*wm.b)*(.78+.22*smoothstep(.0,.05,fract((gp.x+gp.y)*.55))); gr=.82; gn.rg=vec2(.5); } else gc*=mix(1.,.80,smoothstep(.50,.85,wm.r))*(.90+.16*wm2.g); }
float hard=(la==11||la==8||la==12||la==13||la==18)?1.:.25; float pud=uWet>.01?uWet*hard*smoothstep(.50,.60,wm2.r*.50+wm.b*.34+(vD.y>-.5&&d<0.?.13*smoothstep(-1.5,-.1,d):0.))*smoothstep(.985,.998,normalize(vNormal*mat3(viewMatrix)).y):0.; gr=mix(gr,.30+.25*wm.r,uWet*.85*hard); gr=mix(gr,.07,pud); gn.rg=mix(gn.rg,vec2(.5),max(pud*.94,uWet*hard*.62)); gc*=1.-uWet*(.30+.25*hard)-pud*.22; diffuseColor.rgb=gc;`).replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(gr,.05,1.);').replace('#include <normal_fragment_maps>', 'normal=bump(normal,-vViewPosition,gp,gn.rg*2.-1.,smoothstep(90.,12.,length(vViewPosition)));').replace('#include <opaque_fragment>', `if(uWet>.01) { vec3 gz=glints(vWP,normalize((vec4(normal,0.)*viewMatrix).xyz),mix(.30,.15,pud)); outgoingLight+=gz/(1.+gz.r*.42)*uWet*uLit*mix(.15,1.,hard); }
#include <opaque_fragment>
if(uWet>.01) gl_FragColor.a=1.-min(.92,uWet*hard*mix(.42,1.,pud)*(.03+.97*pow(1.-max(normalize(cameraPosition-vWP).y,0.),4.)));`);
  };
  m.customProgramCacheKey = () => 'ground' + (GFX.simple ? 'L' : ''); (GFX.mats ??= []).push(m); return m;
}
