// Graphics presets. "Auto" starts from a guess about the device, then resolution follows the measured frame time.
export const PRESETS = {
  low:    { label: 'Low', dpr: 1, tex: 256, aniso: 2, shadow: 1024, shadowFar: 1024, shadowR: 38, msaa: 0, ao: 0, ssr: 0, bloom: 4, rays: 0, dof: 0, clearcoat: 0, detail: 58, view: 650, props: .6, carNear: 30, carFar: 230, cars: 9, peds: 20, near: 16, shadowSkip: 2, simple: 1, grass: 0 },
  medium: { label: 'Medium', dpr: 1.25, tex: 256, aniso: 4, shadow: 1536, shadowFar: 2048, shadowR: 50, msaa: 2, ao: 0, ssr: 0, bloom: 5, rays: 1, dof: 0, clearcoat: 0, detail: 90, view: 1100, props: .8, carNear: 42, carFar: 320, cars: 12, peds: 34, near: 21, shadowSkip: 2, grass: 44, grassStep: .86 },
  high:   { label: 'High', dpr: 1.5, tex: 512, aniso: 8, shadow: 2048, shadowFar: 2048, shadowR: 62, msaa: 4, ao: 1, ssr: .5, bloom: 5, rays: 1, dof: 1, clearcoat: 1, detail: 125, view: 1600, props: 1, carNear: 55, carFar: 420, cars: 15, peds: 50, near: 26, shadowSkip: 1, grass: 72, grassStep: .78 },
  ultra:  { label: 'Ultra', dpr: 2, tex: 512, aniso: 16, shadow: 3072, shadowFar: 4096, shadowR: 78, msaa: 4, ao: 1, ssr: .75, bloom: 6, rays: 1, dof: 1, clearcoat: 1, detail: 170, view: 2400, props: 1.3, carNear: 70, carFar: 500, cars: 18, peds: 64, near: 34, shadowSkip: 1, grass: 84, grassStep: .82 },
};
export function guess(gl) {
  const coarse = matchMedia('(pointer: coarse)').matches, mem = navigator.deviceMemory || 8, cores = navigator.hardwareConcurrency || 4; let gpu = ''; try { const e = gl.getExtension('WEBGL_debug_renderer_info'); gpu = String(gl.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : gl.RENDERER)).toLowerCase(); } catch { /* hidden by the browser */ }
  if (/swiftshader|llvmpipe|basic render/.test(gpu)) return 'low'; if (coarse) return /apple|adreno \(tm\) (7[3-9]|8)|immortalis/.test(gpu) && cores >= 6 ? 'medium' : 'low'; if (/rtx|radeon rx|apple m\d|arc a|geforce gtx 1[0-9]/.test(gpu)) return 'high'; if (/intel|uhd|iris|mali|adreno/.test(gpu) || mem <= 4 || cores <= 4) return 'medium'; return 'high';
}
/** Keeps the frame rate up by trading pixels, a little at a time. */
export class Scaler {
  constructor(target = 60) { this.s = 1; this.avg = 1000 / 60; this.t = 0; this.low = 0; this.target = target; this.on = true; }
  frame(ms) { // true when the resolution changed; low counts how long the smallest size has still been too slow
    if (ms > 1200) return false; ms = Math.min(ms, 260); this.avg += (ms - this.avg) * (ms > 90 ? .16 : .06); this.t += ms; const goal = 1000 / this.target; this.low = this.s <= .51 && this.avg > goal * 1.45 ? this.low + ms : Math.max(0, this.low - ms); if (!this.on || this.t < 900) return false; this.t = 0; const old = this.s;
    if (this.avg > goal * 1.18) this.s = Math.max(.5, this.s - Math.min(.2, (this.avg / goal - 1) * .22)); else if (this.avg < goal * 1.04 && this.s < 1) this.s = Math.min(1, this.s + .035); return Math.abs(this.s - old) > .004;
  }
}
