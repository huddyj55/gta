// The sea. Drawn as one plane; the camera pipeline adds reflections of the town afterwards.
import * as THREE from 'three';
import { U, SKY_GLSL, GLINT } from './atmo.js';
import { NX, NZ, NN } from '../world/ground.js';
import { clamp } from '../lib/util.js';

export function waveNormals(n = 256) {
  const h = new Float32Array(n * n), W = []; let s = 77; const r = () => (s = s * 16807 % 2147483647) / 2147483647; for (let i = 0; i < 46; i++) { const k = 2 + Math.floor(r() ** 1.6 * 20), a = (r() - .5) * 2.1; const kx = Math.round(Math.cos(a) * k), ky = Math.round(Math.sin(a) * k) || 1; W.push([kx, ky, r() * 6.283, .9 / Math.hypot(kx, ky) ** 1.05]); }
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0; for (const [a, b, p, w] of W) { const q = Math.sin((a * x + b * y) / n * 6.28318 + p); v += (1 - Math.abs(q)) * w * 1.1 + q * w * .5; } h[y * n + x] = v; }
  const d = new Uint8Array(n * n * 4); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const g = (i, j) => h[((j + n) % n) * n + (i + n) % n], a = (g(x - 1, y) - g(x + 1, y)) * 5.5, b = (g(x, y - 1) - g(x, y + 1)) * 5.5, k = (y * n + x) * 4; d[k] = clamp(a * .5 + .5) * 255; d[k + 1] = clamp(b * .5 + .5) * 255; d[k + 2] = clamp(h[y * n + x] * .16 + .1) * 255; d[k + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}
export class Water {
  constructor(g, scene) {
    const a = new Uint16Array(NN); for (let k = 0; k < NN; k++) a[k] = THREE.DataUtils.toHalfFloat(g.CK[k] === 0 && g.C[k] < 1 ? 7 : -g.H[k]); const dt = new THREE.DataTexture(a, NX, NZ, THREE.RedFormat, THREE.HalfFloatType); dt.minFilter = dt.magFilter = THREE.LinearFilter; dt.needsUpdate = true; this.wakes = Array.from({ length: 6 }, () => new THREE.Vector4(0, 0, 0, 0));
    this.mat = new THREE.ShaderMaterial({ defines: { WETL: 16 }, uniforms: { ...U, uDepth: { value: dt }, uWave: { value: waveNormals() }, uWake: { value: this.wakes } },
      vertexShader: 'varying vec3 vP; void main(){ vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }',
      fragmentShader: `varying vec3 vP; uniform sampler2D uDepth,uWave,uNoise,uLamp; uniform vec4 uBox; uniform float uTime,uFogD,uLit; uniform vec3 uFogA,uFogB; uniform vec4 uWake[6]; ${SKY_GLSL}
${GLINT}
void main(){ vec3 v=vP-cameraPosition; float L=length(v); vec3 d=v/L; vec2 q=(vP.xz-uBox.xy)*uBox.zw; float dep=7.; if(q.x>.001&&q.x<.999&&q.y<.998&&q.y>.001) dep=texture2D(uDepth,q).r; if(dep<-.28) discard;
 float calm=smoothstep(5.,7.2,dep)*step(vP.x,-20.)*step(-485.,vP.x)*smoothstep(260.,120.,vP.z); float t=uTime; vec2 p=vP.xz; vec3 a=texture2D(uWave,p*.0125+vec2(t*.006,-t*.011)).rgb,b=texture2D(uWave,p*.043+vec2(-t*.013,-t*.018)).rgb,c=texture2D(uWave,p*.151+vec2(t*.031,-t*.027)).rgb,e=texture2D(uWave,p*.0031+vec2(t*.002,-t*.003)).rgb;
 float far=smoothstep(30.,900.,L); vec2 n2=((a.xy-.5)*.34+(b.xy-.5)*.30*(1.-far*.6)+(c.xy-.5)*.24*(1.-far)+(e.xy-.5)*.30)*mix(.62,.26,calm); float wk=0.; for(int i=0;i<6;i++){ vec4 w=uWake[i]; if(w.w>0.){ vec2 r=p-w.xy; float dd=length(r); float ri=sin(dd*2.4-t*7.)*exp(-dd*.16)*w.w; n2+=r/(dd+.1)*ri*.16; wk=max(wk,exp(-dd*.30)*w.w); } }
 vec3 n=normalize(vec3(n2.x,1.,n2.y)); float nv=max(dot(n,-d),.03); float F=.021+.979*pow(1.-nv,5.); F=mix(F,min(F,.62),far); vec3 R=reflect(d,n); R.y=abs(R.y)+.015; vec3 sky=skyBase(normalize(R));
 float day=max(uSunDir.y,.0); vec3 light=uSunCol*(.10+.30*day)+uZen*.42+uHor*.16; vec3 deep=vec3(.010,.060,.074),mid=vec3(.030,.200,.200),shal=vec3(.42,.44,.32); float k=1.-exp(-max(dep,0.)*.62); vec3 body=mix(shal,mid,smoothstep(0.,.55,k)); body=mix(body,deep,smoothstep(.45,1.,k)); body+=vec3(.02,.12,.10)*max(a.z-.35,0.)*pow(max(dot(d,uSunDir),0.),3.)*1.4; vec3 col=body*light;
 float sp=max(dot(normalize(R),uSunDir),0.); float gl=pow(sp,mix(420.,90.,far))*mix(5.5,1.9,far)+pow(sp,26.)*.10; vec3 spec=uSunCol*gl*(1.-uNight*.4);
 float nz=texture2D(uNoise,p*.045+t*.004).r, nz2=texture2D(uNoise,p*.21-t*.01).g; float sw=sin(t*.55+nz*7.+p.x*.02)*.5+.5; float ed=max(dep,0.); float foam=smoothstep(.10+sw*.30,.02,ed)*.85+smoothstep(.06,.0,abs(ed-.42-sw*.42))*smoothstep(.38,.7,nz)*.75; foam=max(foam*step(dep,2.4),wk*smoothstep(.30,.62,nz2)); foam*=smoothstep(.22,.55,nz2+.12);
 vec3 lm=texture2D(uLamp,q).rgb; col+=lm*lm*uLit*.25; col=mix(col,sky,F)+spec; if(uLit>.02) col+=min(glints(vP,normalize(vec3(n2.x*.8,1.,n2.y*.8)),.24),vec3(7.))*uLit; col=mix(col,vec3(.86,.88,.86)*(uSunCol*(.16+.55*day)+uZen*.55+uHor*.25),clamp(foam,0.,1.)*.86);
 float kk=.0085,h=max(cameraPosition.y,0.); float fa=uFogD*exp(-kk*h)*L*(abs(d.y)>.002?(1.-exp(-kk*d.y*L))/(kk*d.y*L):1.); float f=1.-exp(-fa*1.05-fa*fa*.22); float s=pow(max(dot(d,uSunDir),0.),5.); vec3 fc=mix(uFogA,uFogB,s*.85+.15*smoothstep(-.4,1.,dot(d,uSunDir))); col=mix(col,fc,min(f,.965));
 gl_FragColor=vec4(col,1.-F*(1.-clamp(foam,0.,1.))*(1.-min(f,1.))*.92); }` });
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(9000, 9000).rotateX(-Math.PI / 2), this.mat); this.mesh.frustumCulled = false; this.mesh.renderOrder = 40; scene.add(this.mesh);
  }
  update(cam) { this.mesh.position.set(cam.position.x, 0, cam.position.z); }
}
