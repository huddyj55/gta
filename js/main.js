// Boot: load, build the town, then run.
import * as THREE from 'three';
import { patchShaders, Atmosphere, cloudNoise, U } from './gfx/atmo.js';
import { loadSurfaces, GFX } from './gfx/surface.js';
import { Water } from './gfx/water.js';
import { Post } from './gfx/post.js';
import { FONTS } from './world/signs.js';
import { Ground } from './world/ground.js';
import { buildGround } from './world/groundmesh.js';
import { build as buildTown } from './world/town.js';
import { wheelMeshes } from './world/landmarks.js';
import { Clips, Outfit, Crowd } from './actors/crowd.js';
import { calibrate } from './actors/body.js';
import { Fleet, TYPES } from './actors/fleet.js';
import { Input, TouchPad } from './lib/input.js';
import { PRESETS, guess, Scaler } from './lib/quality.js';
import { Game } from './game/game.js';
import { loadGuns } from './game/guns.js';
import { loadSave } from './game/save.js';

const $ = s => document.querySelector(s), canvas = $('#view');
export const PEOPLE = ['pina', 'josip', 'lidia', 'tancredi', 'quarantotto', 'goon_a', 'goon_b', 'cop_m', 'cop_f', 'fisher', 'worker', 'waiter', 'office', 'student', 'oldman', 'girl', 'lady', 'widow', 'sailor', 'biker', 'gentleman', 'waitress', 'runner', 'priest'];
let done = 0; const STEPS = 50, prog = (m, k = 1) => { done += k; $('#bar i').style.transform = `scaleX(${Math.min(1, done / STEPS)})`; if (m) $('#loadmsg').textContent = m; }, breathe = () => new Promise(r => setTimeout(r, 0));

async function boot() {
  const opts = loadSave().settings || {}; let r; try { r = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { fail('This game needs WebGL 2, which this browser or device has switched off.'); return; }
  const best = guess(r.getContext()), auto = PRESETS[opts.auto] ? opts.auto : best, key = PRESETS[opts.quality] ? opts.quality : auto, Q = { ...PRESETS[key], key, auto }; GFX.simple = !!Q.simple; r.shadowMap.enabled = true; r.info.autoReset = false; r.outputColorSpace = THREE.LinearSRGBColorSpace; patchShaders();
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(58, 1, .12, 7000); cam.layers.set(0);
  const json = u => fetch(u).then(x => { if (!x.ok) throw new Error(`${u} (${x.status})`); return x.json(); }), tl = new THREE.TextureLoader(), own = u => fetch(u).then(x => { if (!x.ok) throw new Error(`${u} (${x.status})`); return x.blob(); }).then(b => URL.createObjectURL(b)), tex = u => own(u).then(b => tl.loadAsync(b).finally(() => URL.revokeObjectURL(b))); // through blobs, so WebGL may read them in any frame
  prog('Painting signs'); await Promise.race([Promise.all(FONTS.split(/,(?=\s*(?:\d|7))/).map(f => document.fonts.load(f.trim()).catch(() => {}))), new Promise(r => setTimeout(r, 2500))]);
  const clipsP = json('assets/clips.json').then(j => { prog(null, 2); return j; }), folkP = Promise.all(PEOPLE.map(async n => { const [j, a, b] = await Promise.all([json(`assets/people/${n}.json`), tex(`assets/people/${n}.jpg`), tex(`assets/people/${n}_n.jpg`)]); a.colorSpace = THREE.SRGBColorSpace; a.anisotropy = Math.min(4, Q.aniso); prog(null); return [n, j, a, b]; }));
  const gunsP = loadGuns(own, tex, Q.tex <= 256).then(g => { prog(null); return g; }); await loadSurfaces('assets/tex/', own, Q.tex, Q.aniso, () => prog('Mixing plaster', 3)); prog('Laying streets', 3); await breathe();
  const g = new Ground(); prog('Raising kerbs', 4); await breathe(); buildGround(g, scene); prog('Filling the harbour', 5); await breathe(); U.uNoise.value = cloudNoise(); const water = new Water(g, scene); prog('Closing the shutters', 3); await breathe(); const town = await buildTown({ g, scene, r, Q }); town.cam = cam; prog('Waking the locals', 6); await breathe();
  const clips = new Clips(await clipsP), crowd = new Crowd(scene, clips, 150); crowd.near = Q.near; crowd.a2c = Q.msaa > 0; crowd.shadowFar = Q.shadowR * .8; for (const [n, j, a, b] of await folkP) crowd.addType(new Outfit(n, j), a, b); { const p = crowd.spawn('pina'); calibrate(clips, p); crowd.remove(p); } const fleet = new Fleet(scene, Q); for (const k in TYPES) fleet.addType(k); prog('Starting engines', 2); await breathe();
  const atmo = new Atmosphere(r, scene, Q), post = new Post(r, Q), input = new Input(canvas), game = new Game({ r, scene, cam, Q, g, town, water, crowd, clips, fleet, atmo, post, input, guns: await gunsP }); game.presets = PRESETS; game.best = best; const W = wheelMeshes(town, town.mat); scene.add(W.rotor, W.cab); const m4 = new THREE.Matrix4(); let wa = 0; game.wheel = dt => { wa += dt * .035 * (1 + Math.sin(game.time * .2) * .5); W.rotor.rotation.z = wa; for (let i = 0; i < W.n; i++) { const a = wa + i / W.n * Math.PI * 2; m4.makeRotationZ(Math.sin(game.time * .9 + i) * .05); m4.setPosition(town.wheel.x + Math.cos(a) * W.r, town.wheel.y + Math.sin(a) * W.r, town.wheel.z); W.cab.setMatrixAt(i, m4); } W.cab.instanceMatrix.needsUpdate = true; };
  if (!W.cab.instanceColor) { const C = ['#c9553c', '#e9dfc6', '#4f7f86', '#d2a24a', '#7f9a7a', '#e9dfc6'], c = new THREE.Color(); for (let i = 0; i < W.n; i++) W.cab.setColorAt(i, c.set(C[i % 6])); }
  game.touch = new TouchPad(input, $('#touch')); game.scaler = new Scaler(opts.fps || 60); const size = () => { const w = innerWidth, h = innerHeight; game.dpr = Math.min(devicePixelRatio || 1, Q.dpr); const k = game.dpr * game.scaler.s; r.setPixelRatio(1); r.setSize(Math.round(w * k), Math.round(h * k), false); cam.aspect = w / h; cam.updateProjectionMatrix(); post.setSize(Math.round(w * k), Math.round(h * k)); }; addEventListener('resize', size); game.resize = size; size();
  const { UI } = await import('./game/ui.js'); game.ui = new UI(game, opts); game.start(-49, 150, Math.PI); window.game = game;
  // Build every shader and send every texture to the graphics card now, behind the loading bar, not on the first frame of play.
  prog('Warming the film', 2); await breathe(); r.setRenderTarget(post.main); game.state = 'title'; game.ui.titleCam(); if (r.extensions.has('KHR_parallel_shader_compile')) await Promise.race([r.compileAsync(scene, cam).catch(() => {}), new Promise(ok => setTimeout(ok, 15000))]); else r.compile(scene, cam); r.setRenderTarget(null); prog(null, 3); await breathe(); game.update(1 / 60); game.render(0); await breathe(); prog('', 99); game.ui.ready();
  let last = performance.now(), slow = 0; const loop = now => { requestAnimationFrame(loop); const ms = now - last; last = now; let dt = Math.min(.05, ms / 1000); if (document.hidden) return; input.poll(dt); game.ui.update(dt); if (!game.paused) { const s = game.slow || 1; game.update(dt * s); } game.render(game.paused ? 0 : dt); if (game.scaler.frame(ms)) size(); if (game.scaler.low > 3500) { game.scaler.low = 0; game.ui.easier(); } }; if (!window.MANUAL) requestAnimationFrame(loop); window.READY = 1;
}
function fail(m) { $('#loadmsg').textContent = m; $('#bar').hidden = true; }
boot().catch(e => { console.error(e); fail('Something went wrong while loading: ' + e.message); });
