"""Bakes the tileable surface atlas (4 x 5 cells, 512 px): colour, and normal.xy + roughness."""
import numpy as np, sys
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
S = 512; yy, xx = np.mgrid[0:S, 0:S] / S; R = np.random.default_rng(5)
G = lambda a, s: gaussian_filter(a, s, mode='wrap')
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def spec(beta=2.0, lo=1, hi=256, ax=1.0, ay=1.0, seed=None):
    r = np.random.default_rng(seed) if seed is not None else R; fy = np.fft.fftfreq(S) * S; fx = np.fft.fftfreq(S) * S; f = np.hypot(fx[None] * ax, fy[:, None] * ay); f[0, 0] = 1
    A = np.where((f >= lo) & (f <= hi), f ** (-beta / 2), 0); n = np.fft.ifft2(np.fft.fft2(r.normal(size=(S, S))) * A).real; n = (n - n.mean()) / n.std(); return n
u01 = lambda n, k=.5: np.clip(n * k * .5 + .5, 0, 1)
def worley(n, jit=.9, seed=1, grid=True, sx=1.0):
    r = np.random.default_rng(seed); g = np.stack(np.meshgrid(np.arange(n), np.arange(int(n * sx)), indexing='ij'), -1).reshape(-1, 2) + .5 + (r.random((n * int(n * sx), 2)) - .5) * jit; p = g / [n, int(n * sx)]
    P = np.concatenate([p + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)]); w = np.array([1, 1.0]); d, i = cKDTree(P).query(np.stack([xx.ravel(), yy.ravel()], 1), k=2); return d[:, 0].reshape(S, S) * n, d[:, 1].reshape(S, S) * n, (i[:, 0] % len(p)).reshape(S, S), r.random(len(p))
def rgb(*c): return np.array(c, float) / 255
def tint(m, a, b): return a + (b - a) * m[..., None]
L = []
def add(name, c, h, r, scale): c = np.broadcast_to(np.asarray(c, float) if np.ndim(c) == 3 else np.asarray(c)[None, None], (S, S, 3)); L.append((name, np.clip(c, 0, 1), h, np.clip(np.broadcast_to(r, (S, S)), 0, 1), scale))
one = np.ones((S, S))

# 0 stucco: hand-floated plaster, faint cracks
f = spec(2.2, 2, 60); g = spec(1.2, 20, 240); tr = spec(1.6, 6, 80, 1.0, 2.4); d1, d2, *_ = worley(5, .95, 3); d1b = d2 - d1 + spec(1.8, 4, 60) * .02; cr = ss(.018, .004, d1b) * ss(.2, 1.1, spec(2, 1, 6))
add('stucco', np.clip(.90 + f * .022 + tr * .014 - cr * .22, 0, 1)[..., None] * rgb(255, 253, 249), f * .5 + tr * .45 + g * .16 - cr * 2.2, .93 - .03 * f, 5.0)
# 1 rubble limestone in rough courses
n = 9; row = np.floor(yy * n); q = R.random(n); w_ = 5; X = (xx + q[row.astype(int)] * .7) * w_ + spec(2, 2, 12) * .05; ci = np.floor(X); fx = X - ci; fy = yy * n - row; e = np.minimum(np.minimum(fx, 1 - fx) * (n / w_), np.minimum(fy, 1 - fy)) + spec(1.8, 4, 80) * .035; id_ = (ci % w_ + row * w_).astype(int); br = R.random(w_ * n)[id_]; m = ss(.02, .13, e); sur = spec(1.7, 5, 200)
add('stone', (.72 + .20 * br + sur * .03)[..., None] * tint(R.random(w_ * n)[id_], rgb(255, 246, 228), rgb(240, 226, 204)) * (.72 + .28 * m)[..., None], m * 4 + sur * .55 + br * 1.2, .92 * one, 5.0)
# 2 coppi: overlapping clay barrel tiles, ridges run down the slope
nx, ny = 8, 5; cx = np.floor(xx * nx).astype(int); px = xx * nx - cx; ry = yy * ny + .5 * (cx % 2) * 0; iy = np.floor(ry).astype(int) % ny; py = ry - np.floor(ry); up = np.sin(np.clip(px / .62, 0, 1) * np.pi) ** .7; dn = -.55 * np.sin(np.clip((px - .62) / .38, 0, 1) * np.pi); prof = np.where(px < .62, up, dn); lip = ss(0, .10, py) * (1 - .30 * py); idt = cx * ny + iy; rv = R.random(nx * ny)[idt]; rv2 = R.random(nx * ny)[idt]; h = prof * 7 + (1 - py) * 3.2 - ss(.10, .0, py) * 3.0 + spec(1.5, 8, 200) * .35; lich = ss(.7, 1.6, spec(1.7, 4, 90)); base = tint(rv, rgb(206, 116, 78), rgb(178, 88, 58)); base = np.where((rv2 > .90)[..., None], rgb(214, 158, 112), base); base = np.where((rv2 < .12)[..., None], rgb(138, 74, 56), base); base = base * (.55 + .45 * np.clip(prof * .8 + .55, 0, 1) * (.70 + .30 * lip))[..., None] * (1 + spec(1.6, 6, 160) * .04)[..., None]; base = tint(lich * .45, base, np.broadcast_to(rgb(176, 168, 128), (S, S, 3)))
add('coppi', base, h, .88 * one, 7.0)
# 3 louvres
n = 14; py = yy * n % 1; rl = R.random(n)[np.floor(yy * n).astype(int)]; h = np.where(py < .80, py / .80, 1 - (py - .80) / .20) * 4.5; grain = spec(1.6, 6, 220, 1.5, .15)
add('louvre', (.80 + .16 * (py) * (py < .80) - .42 * (py > .84) + (rl - .5) * .07 + grain * .025)[..., None] * rgb(255, 255, 255), h + grain * .2, .62 + .08 * u01(grain), 6.0)
# 4 planks
n = 7; b = np.floor(xx * n).astype(int); px = xx * n - b; off = R.random(n)[b]; gr = spec(1.5, 3, 240, .16, 3.0); gap = ss(.045, .012, np.minimum(px, 1 - px)); jt = ss(.006, .002, np.abs((yy + off) % 1 - .5)); k = np.clip(gap + jt, 0, 1); bt = R.random(n)[b]
add('planks', (.66 + .22 * bt + gr * .055)[..., None] * tint(R.random(n)[b], rgb(255, 238, 214), rgb(236, 226, 212)) * (1 - k * .72)[..., None], gr * .55 - k * 5, .86 * one, 5.0)
# 5 painted metal, small chips
f = spec(1.8, 2, 40); ch = ss(1.9, 2.3, spec(1.4, 10, 90)); add('paint', tint(ch * .8, np.broadcast_to((.95 + f * .012)[..., None] * rgb(255, 255, 255), (S, S, 3)), np.broadcast_to(rgb(122, 74, 48), (S, S, 3))), f * .12 - ch * .8, .38 + ch * .5 + .04 * u01(f), 3.0)
# 6 glass, faintly rippled and dusty
f = spec(2.4, 1, 10); dst = ss(.2, 2.2, spec(1.6, 2, 60)); add('glass', (.92 + dst * .08)[..., None] * rgb(255, 255, 255), f * .35, .05 + dst * .12, 2.2)
# 7 corrugated sheet
w = np.sin(xx * 2 * np.pi * 14); rust = ss(.6, 1.8, spec(1.9, 2, 80, .35, 1.6)); st = spec(1.8, 2, 90, .2, 2.4); lap = ss(.012, .0, np.abs(yy - .5))
add('corrugated', tint(rust * .75, np.broadcast_to((.84 + .10 * w + st * .02)[..., None] * rgb(255, 255, 255), (S, S, 3)), np.broadcast_to(rgb(140, 78, 46), (S, S, 3))) * (1 - lap * .4)[..., None], w * 3.2 + lap * 1.2, .50 + rust * .4, 5.0)
# 8 concrete with board marks and tie holes
f = spec(2.1, 1, 60); g = spec(1.0, 30, 250); seam = ss(.006, .001, np.minimum(np.abs(yy - .5), np.minimum(yy, 1 - yy))) + ss(.004, .001, np.minimum(xx, 1 - xx)); hol = sum(ss(.010, .007, np.hypot(xx - a, yy - b_)) for a in (.2, .8) for b_ in (.25, .75)); stn = ss(.3, 2, spec(1.9, 1, 40, .3, 2.6)); add('concrete', (.80 + f * .035 + g * .012 - seam * .16 - hol * .32 - stn * .10)[..., None] * rgb(255, 252, 245), f * .5 + g * .22 - seam * 1.6 - hol * 4, .9 * one, 4.0)
# 9 canvas awning
w1 = np.sin(xx * 2 * np.pi * 64) * np.sin(yy * 2 * np.pi * 64); f = spec(2.2, 1, 24); add('canvas', (.93 + w1 * .02 + f * .02)[..., None] * rgb(255, 255, 255), w1 * .35 + f * .8, .95 * one, 2.0)
# 10 brick
ny, nx = 12, 4; r_ = np.floor(yy * ny).astype(int); X = xx * nx + .5 * (r_ % 2); c = np.floor(X).astype(int) % nx; fx = X - np.floor(X); fy = yy * ny - r_; e = np.minimum(np.minimum(fx, 1 - fx) * 3, np.minimum(fy, 1 - fy)) + spec(1.6, 6, 120) * .03; m = ss(.05, .13, e); v = R.random(nx * ny)[r_ * nx + c]; add('brick', tint(m, np.broadcast_to(rgb(196, 184, 164), (S, S, 3)), tint(v, rgb(186, 98, 70), rgb(142, 70, 54)) * (1 + spec(1.5, 8, 200) * .05)[..., None]), m * 3.5 + spec(1.5, 8, 200) * .35, .93 * one, 4.0)
# 11 asphalt: aggregate, worn patches, tar-filled cracks
ag = spec(.2, 60, 256); d1, d2, idw, rv = worley(150, .9, 8); peb = ss(.50, .18, d1) * rv[idw]; pale = peb * (rv[idw] > .90); patch = u01(spec(2.4, 1, 10), .8); d1, d2, *_ = worley(3, .95, 21); ck = ss(.011, .003, d2 - d1 + spec(1.7, 5, 80) * .022) * ss(.55, 1.3, spec(2, 1, 5)); add('asphalt', (.385 + peb * .030 + pale * .11 + ag * .017 + patch * .075 - ck * .15)[..., None] * rgb(255, 252, 247), peb * .7 + pale * .5 + ag * .5 - ck * 2, .88 - patch * .10 + ck * -.25, 1.7)
# 12 sampietrini laid in arcs
A = xx * 2 % 1 - .5; Bq = yy * 2 % 1; r0 = np.hypot(A, Bq + .15); nr = 9; rr = r0 * nr * 1.0; ri = np.floor(rr); fr = rr - ri; an = np.arctan2(A, Bq + .15); k = np.maximum(1, np.round((ri + .5) * 2.1)); aa = (an / np.pi + .5) * k * 1.6 + ri * .37; ai = np.floor(aa); fa = aa - ai; hsh = np.modf(np.abs(np.sin(ri * 127.1 + ai * 311.7 + np.floor(xx * 2) * 74 + np.floor(yy * 2) * 19) * 43758.5))[0]; e = np.minimum(np.minimum(fr, 1 - fr), np.minimum(fa, 1 - fa)) + spec(1.7, 6, 100) * .025; m = ss(.05, .20, e); add('cobble', (.42 + .20 * hsh + spec(1.5, 6, 180) * .02)[..., None] * tint(hsh, rgb(236, 238, 244), rgb(255, 246, 232)) * (.50 + .50 * m)[..., None], m * 5 + spec(1.6, 8, 160) * .3, .80 - .18 * m, 5.5)
# 13 paving slabs, running bond
ny, nx = 5, 3; r_ = np.floor(yy * ny).astype(int); X = xx * nx + np.array([0, .5, .22, .7, .4])[r_]; c = np.floor(X).astype(int) % nx; fx = X - np.floor(X); fy = yy * ny - r_; e = np.minimum(np.minimum(fx, 1 - fx) * (ny / nx), np.minimum(fy, 1 - fy)); m = ss(.012, .040, e); v = R.random(nx * ny)[r_ * nx + c]; f = spec(1.9, 3, 120); add('slabs', (.68 + .16 * v + f * .025)[..., None] * tint(R.random(nx * ny)[r_ * nx + c], rgb(255, 249, 238), rgb(243, 238, 232)) * (.55 + .45 * m)[..., None], m * 2.4 + f * .35 + v * .5, .84 - .06 * u01(f), 4.0)
# 14 dry coastal grass
b1 = spec(.9, 20, 250, 2.2, .5); b2 = spec(1.0, 16, 220, .6, 2.0); f = spec(2.2, 1, 20); bl = u01(b1 * .6 + b2 * .5, .9); add('grass', tint(u01(f, .9), rgb(118, 122, 66), rgb(166, 152, 92)) * (.58 + .62 * bl)[..., None], b1 * 1.1 + b2 * .9, .97 * one, 4.0)
# 15 sand
rip = np.sin((yy * 22 + spec(2.4, 1, 12) * .5) * 2 * np.pi); f = spec(2.0, 2, 60); fp = sum(ss(.035, .012, np.hypot(((xx - a + .5) % 1 - .5) * 1.5, (yy - b_ + .5) % 1 - .5)) for a, b_ in R.random((12, 2))); add('sand', (.88 + rip * .018 + f * .025 + spec(.2, 90, 256) * .02 - fp * .06)[..., None] * rgb(240, 220, 182), rip * .7 + f * .7 - fp * 3, .96 * one, 3.5)
# 16 layered limestone
warp = spec(2.2, 1, 30) * .035; la = (yy + warp) * 9; li = np.floor(la); fl = la - li; hl = np.modf(np.abs(np.sin((li % 9) * 12.9898) * 43758.5))[0]; f = spec(1.7, 2, 200); d1, d2, *_ = worley(6, .95, 31); ck = ss(.05, .01, d2 - d1); add('rock', (.66 + .18 * hl + f * .055 - ss(.12, .0, fl) * .22 - ck * .20)[..., None] * tint(hl, rgb(246, 234, 212), rgb(214, 206, 196)), fl * 4 + hl * 5 + f * 1.9 - ck * 5, .94 * one, 8.0)
# 17 dirt and gravel
d1, d2, idw, rv = worley(34, .95, 41); st = ss(.42, .22, d1) * (rv[idw] > .45); f = spec(2, 1, 80); add('gravel', tint(st * .75, (.60 + f * .045)[..., None] * rgb(226, 200, 164), (.62 + .34 * rv[idw])[..., None] * rgb(244, 236, 224)), st * 3.2 + f * .8, .96 * one, 4.0)
# 18 promenade: fish-scale paving in two stones
n = 4; ry = yy * n * 2; best = np.zeros((S, S)); tone = np.zeros((S, S)); edge = np.ones((S, S)); done = np.zeros((S, S), bool)
for k in range(-1, n * 2 + 2):
    o = .5 * (k % 2); X = (xx * n + o) % 1 - .5; Y = (ry - k) * .5; d = np.hypot(X, Y); ins = (d < .5) & (Y > -.0) & ~done; done |= ins; tone = np.where(ins, d, tone); edge = np.where(ins, .5 - d, edge)
ring = (tone < .5) & (tone > .36); peb = worley(64, .85, 51); pm = ss(.52, .30, peb[0]); add('scales', np.where(ring[..., None], rgb(98, 112, 116), np.where((tone < .15)[..., None], rgb(120, 132, 134), rgb(232, 226, 212))) * (.70 + .26 * pm + .10 * (peb[3][peb[2]] - .5))[..., None], pm * 1.6, .74 * one, 3.0)
# 19 weather mask: R stains, G drips, B speckle
s1 = u01(spec(2.0, 1, 90), .9); dr = u01(spec(1.7, 2, 120, .12, 3.2), .9); sp = u01(spec(.8, 12, 200), .9); add('weather', np.stack([s1, dr, sp], -1), 0 * one, sp, 1.0)

C = Image.new('RGB', (S * 4, S * 5)); N = Image.new('RGB', (S * 4, S * 5))
for i, (name, c, h, r, k) in enumerate(L):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5; k = k * .16; n = np.stack([-dx * k, dy * k, one], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); o = np.stack([n[..., 0] * .5 + .5, n[..., 1] * .5 + .5, r], -1); at = (i % 4 * S, i // 4 * S)
    C.paste(Image.fromarray((c * 255 + .5).astype(np.uint8)), at); N.paste(Image.fromarray((np.clip(o, 0, 1) * 255 + .5).astype(np.uint8)), at)
import os; O = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/tex'); C.save(f'{O}/surfaces.webp', quality=84, method=5); N.save(f'{O}/surfaces_n.webp', quality=86, method=5); print(len(L), [l[0] for l in L])
