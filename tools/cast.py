"""Wardrobe and cast. Every outfit here is original: late-1970s Adriatic resort town, out of season."""
import sys
from people import *

def mk(cf, hf=None, mf=None):
    def f(bd, P, N, W, honly=False):
        if honly: return hf(bd, P, N, W)
        return cf(bd, P, N, W), (hf(bd, P, N, W) if hf else None), (mf(bd, P, N, W) if mf else None)
    return f
col = lambda c, P: np.tile(hexc(c) if isinstance(c, str) else np.array(c), (len(P), 1))
def mix(a, b, m): return a + (np.asarray(b) - a) * np.asarray(m)[:, None]
def line(x, w): return ss(w, w * .45, np.abs(x))
def box(x, y, cx, cy, hw, hh, soft=.0012):
    d = np.maximum(np.abs(x - cx) - hw, np.abs(y - cy) - hh); return ss(soft, -soft, d), ss(.0022, .0006, np.abs(d))
def ang(bd, P, z=None): return np.arctan2(P[:, 0], P[:, 2] - (bd.J['hips'][2] + .02 if z is None else z))
def limb(bd, P, a, b):
    A, C = bd.J[a], bd.J[b]; d = C - A; L = np.linalg.norm(d); d = d / L; r = P - A; t = r @ d; q = r - t[:, None] * d; return t / L, q
def arms(bd, P, W): return np.where(W[:, [B['armL'], B['foreL'], B['handL']]].sum(1) > .5, 1, np.where(W[:, [B['armR'], B['foreR'], B['handR']]].sum(1) > .5, -1, 0))
def cloth(P, amt=.05, f=55): return (1 + (fbm(P * f, 4) - .5) * amt * 2)[:, None]

# ---------- skin ----------
def skin(tone, brow='#2b1c14', lips=.35, stub=0., blush=.35, liner=.5, shadow=None, thickb=1.0, age=0.):
    t = hexc(tone)
    def cf(bd, P, N, W):
        k = bd.k; c = col(tone, P) * cloth(P, .035, 38); hd = W[:, B['head']] > .4; m = bd.mouth; e = bd.eyes[0]; x = np.abs(P[:, 0]); y = P[:, 1]; front = ss(bd.C[2] + .01, bd.C[2] + .05, P[:, 2])
        red = t * [1.04, .80, .74]
        ck = np.exp(-(((x - .040 * k) / .022) ** 2 + ((y - m[1] - .034 * k) / .020) ** 2)) * front; ns = np.exp(-((x / .014) ** 2 + ((y - m[1] - .036 * k) / .014) ** 2)) * front; ear = ss(.071 * k, .078 * k, x) * hd
        c = mix(c, red, np.clip((ck * .55 + ns * .6 + ear * .5) * blush, 0, 1))
        if stub: s = ss(m[1] + .036 * k, m[1] + .004 * k, y) * ss(bd.C[2] - .02, bd.C[2] + .03, P[:, 2]) * ss(bd.J['head'][1] - .055, bd.J['head'][1] - .02, y) * hd; c = mix(c, c * [.66, .67, .72], s * stub)
        dx = x / (.0245 * k); dy = (y - m[1] + .0008) / (.0088 * k * (1 - .35 * np.clip(dx, 0, 1) ** 2)); L = ss(1.12, .78, np.hypot(dx, dy)) * front * hd; c = mix(c, t * [.86, .50, .48], L * lips * 1.6); slit = np.exp(-(((y - m[1] + .0004) / (.0011 * k)) ** 2)) * ss(1.12, .9, dx) * front * hd; c = mix(c, t * .28, slit * .75)
        ex = x - e[0]; by = e[1] + (.0205 + age * -.001) * k + .16 * (ex - .004) - 7.5 * np.maximum(0, ex - .004) ** 2 * 1.4; hairs = .7 + .3 * noise(P * [900, 260, 200]); br = ss(.0038 * thickb, .0018 * thickb, np.abs(y - by) * (1 + .6 * ss(.008, .026, ex))) * ss(-.0215, -.015, ex) * ss(.030, .021, ex) * front * hd; c = mix(c, hexc(brow), np.clip(br * hairs, 0, 1) * .9)
        re = bd.eye_r; de = np.linalg.norm(P - [0, e[1], e[2]] - np.stack([np.sign(P[:, 0]) * e[0], 0 * x, 0 * x], 1), axis=1); lid = ss(re + .0052 * k, re + .0004, de) * hd * front; c = mix(c, t * [.62, .44, .40], lid * .55); up = lid * ss(e[1] - .001, e[1] + .004, y); c = mix(c, hexc('#1a1210'), np.clip(up * ss(re + .0026, re + .0003, de), 0, 1) * liner)
        if shadow: c = mix(c, hexc(shadow), up * ss(re + .009, re + .002, de) * .4)
        if age: w = (np.exp(-((np.hypot(ex, (y - e[1] + .012 * k)) - .012) / .003) ** 2) * ss(e[1], e[1] - .008, y) + line(np.sin((y - e[1]) * 520 + noise(P * 90) * 3) - .9, .35) * ss(e[1] + .032 * k, e[1] + .042 * k, y)) * front * hd; c = mix(c, c * [.80, .72, .70], np.clip(w * age, 0, 1) * .6)
        hnd = W[:, [B['handL'], B['handR'], B['fingL'], B['fingR']]].sum(1); c = mix(c, red, ss(.5, 1, hnd) * .28 * (noise(P * 95) > .45)); return c
    return mk(cf)
def eye(iris='#4a3524'):
    def cf(bd, P, N, W):
        e = bd.eyes[0]; x = np.abs(P[:, 0]) - e[0]; d = np.hypot(x * .98, P[:, 1] - e[1] + .0004); c = col('#ded7cc', P); c = mix(c, hexc('#a8867a'), ss(.0075, .0118, d) * .55); i = hexc(iris); c = mix(c, i * .45, ss(.0066, .0058, d)); c = mix(c, i * (1.15 + .35 * noise(P * 1500))[:, None], ss(.0058, .0050, d)); c = mix(c, hexc('#070606'), ss(.0030, .0024, d)); c = mix(c, hexc('#ffffff'), ss(.0013, .0007, np.hypot(x + .0016 * np.sign(P[:, 0]) * -1, P[:, 1] - e[1] - .0021))); return mix(c, c * .45, ss(e[1] + .0035, e[1] + .0075, P[:, 1]))
    return mk(cf)
def hairp(c1, c2=None, tint=False, shine=.25):
    a = hexc(c1); b = hexc(c2) if c2 else a * 1.7
    def cf(bd, P, N, W):
        az = np.arctan2(P[:, 0] - .02, P[:, 2] - bd.C[2]); s = noise(np.stack([az * 34, P[:, 1] * 11, 0 * az], 1)) * .6 + noise(np.stack([az * 95, P[:, 1] * 16, 0 * az + 5], 1)) * .4; return (a + (b - a) * np.clip(s * 1.25 - .15, 0, 1)[:, None]) * (1 + shine * np.exp(-((N[:, 1] - .55) / .22) ** 2))[:, None]
    return mk(cf)

# ---------- cloth ----------
def seams_top(bd, P, W, cuff=.0, hem=None, yoke=True):
    a = arms(bd, P, W); h = np.zeros(len(P)); J = bd.J; ax = np.abs(P[:, 0]); h -= line(ax - (J['armL'][0] - .012) - (J['armL'][1] - P[:, 1]) * .10, .0028) * .0016 * (P[:, 1] > J['armL'][1] - .11)
    if yoke: h -= line(P[:, 1] - (J['armL'][1] - .045) - ax * .10, .0026) * .0014 * (a == 0) * (N_back(P, bd))
    return h
N_back = lambda P, bd: (P[:, 2] < bd.J['hips'][2] + .02).astype(float)
def track(base, stripe, trim, zipc='#c9c4b8'):
    def parts(bd, P, W):
        a = arms(bd, P, W); tl, _ = limb(bd, P, 'armL', 'handL'); tr, _ = limb(bd, P, 'armR', 'handR'); t = np.where(a > 0, tl, tr); q = np.zeros_like(P)
        for x, sg in (('L', 1), ('R', -1)):
            u1, q1 = limb(bd, P, 'arm' + x, 'fore' + x); u2, q2 = limb(bd, P, 'fore' + x, 'hand' + x); w = ss(.86, 1.14, u1)[:, None]; q = np.where((a == sg)[:, None], q1 + (q2 - q1) * w, q)
        up = q[:, 1] > .004; s = ((np.abs(q[:, 2] - .013) < .0075) | (np.abs(q[:, 2] + .013) < .0075)) & up & (a != 0); sh = (a == 0) & (np.abs(P[:, 0]) > .07) & (N_back(P, bd) * 0 + 1 > 0) & (P[:, 1] > bd.J['armL'][1] - .02) & ((np.abs(P[:, 2] - bd.J['armL'][2] - .013) < .0075) | (np.abs(P[:, 2] - bd.J['armL'][2] + .013) < .0075)); return a, t, s | sh
    def cf(bd, P, N, W):
        a, t, s = parts(bd, P, W); c = col(base, P) * cloth(P, .05); c = mix(c, hexc(stripe), s * .94); hemb = ss(bd.hem + .052, bd.hem + .049, P[:, 1]) * (a == 0); cf_ = ss(.900, .905, t) * (a != 0); c = mix(c, hexc(trim) * (.86 + .14 * np.sin(ang(bd, P) * 150))[:, None], np.clip(hemb + cf_, 0, 1)); f = (P[:, 2] > bd.J['hips'][2] + .04) & (a == 0); c = mix(c, c * .62, line(np.abs(P[:, 0]) - .011, .0016) * f); c = mix(c, hexc(zipc), line(P[:, 0], .0034) * f); 
        for sx in (-1, 1): y0 = bd.hem + .115; d = np.abs((P[:, 0] * sx - .098) + (P[:, 1] - y0) * .42); c = mix(c, c * .45, ss(.0024, .001, d) * (np.abs(P[:, 1] - y0) < .055) * f)
        return c
    def hf(bd, P, N, W):
        a, t, s = parts(bd, P, W); f = (P[:, 2] > bd.J['hips'][2] + .04) & (a == 0); h = seams_top(bd, P, W); h += line(P[:, 0], .006) * f * .0016 + line(np.abs(P[:, 0]) - .011, .002) * f * -.001; h += (np.sin(ang(bd, P) * 150) * .0006) * (ss(bd.hem + .052, bd.hem + .049, P[:, 1]) * (a == 0)); h += s * .0006
        for sx in (-1, 1): y0 = bd.hem + .115; d = np.abs((P[:, 0] * sx - .098) + (P[:, 1] - y0) * .42); h += ss(.006, .001, d) * (np.abs(P[:, 1] - y0) < .055) * f * -.002
        return h
    return mk(cf, hf)
def denim(c='#2f3d56', fade='#7f90a8', belt='#4a2f1e', waist=None, tint=False, pockets=True):
    def geo(bd, P, W):
        th, q = limb(bd, P, 'thighL', 'footL'); k = bd.k; ax = np.abs(P[:, 0]); y = P[:, 1]; back = P[:, 2] < bd.J['hips'][2] + .0; y0 = bd.waist - .115 * k; bx, be = box(ax, y, .075 * k, y0, .044 * k, .050 * k); bx = bx * back; be = be * back; frp = line(np.hypot(ax - .115 * k, y - bd.waist + .025) - .052 * k, .0022) * ~back * (y < bd.waist - .03); fly = line(P[:, 0] - .012, .002) * ~back * (y > bd.waist - .15 * k) * (y < bd.waist - .03); jx = np.interp(y, [bd.J['footL'][1], bd.J['shinL'][1], bd.J['thighL'][1], bd.waist], [abs(bd.J['footL'][0]), abs(bd.J['shinL'][0]), abs(bd.J['thighL'][0]) * 1.0, .0]); jz = np.interp(y, [bd.J['footL'][1], bd.J['shinL'][1], bd.J['thighL'][1]], [bd.J['footL'][2], bd.J['shinL'][2] - .012, bd.J['thighL'][2]]); sd = line(P[:, 2] - jz, .0018) * (np.abs(ax - jx) > .03); return bx, be, frp, fly, sd, jx, jz, back
    def cf(bd, P, N, W):
        bx, be, frp, fly, sd, jx, jz, back = geo(bd, P, W); y = P[:, 1]; w = fbm(P * [260, 40, 260], 2); o = col(c, P) * (0.86 + .28 * w)[:, None]; fr = np.exp(-(((np.abs(P[:, 0]) - jx) / .042) ** 2)); f = fr * (.75 * np.exp(-((y - bd.J['thighL'][1] + .17) / .13) ** 2) + .6 * np.exp(-((y - bd.J['shinL'][1]) / .07) ** 2)) * (~back) + fr * .4 * back * np.exp(-((y - bd.J['thighL'][1] + .02) / .08) ** 2); o = mix(o, hexc(fade) * (.88 + .24 * w)[:, None], np.clip(f, 0, 1) * .62); o = mix(o, o * .58, np.clip(sd + frp + fly + be * .9, 0, 1) * .75); st = np.clip(line(P[:, 2] - jz - .004, .0011) * (sd * 0 + 1) * (np.abs(np.abs(P[:, 0]) - jx) > .03), 0, 1); o = mix(o, hexc('#b98a4c'), st * .35); o = mix(o, o * .55, ss(.052, .040, y) * .35)
        b = ss(bd.waist - .036, bd.waist - .034, y); 
        if belt: o = mix(o, hexc(belt), b); bk = (np.abs(P[:, 0]) < .021) & (y > bd.waist - .037) & (P[:, 2] > 0) & ~((np.abs(P[:, 0]) < .013) & (np.abs(y - bd.waist + .017) < .010)); o = mix(o, hexc('#c4b078'), bk * 1.)
        return o
    def hf(bd, P, N, W):
        bx, be, frp, fly, sd, jx, jz, back = geo(bd, P, W); return bx * .0016 - be * .001 - (sd + frp + fly) * .0012 + ss(bd.waist - .037, bd.waist - .033, P[:, 1]) * .003
    return mk(cf, hf if pockets else None)
def trousers(c, crease=True, stripe=None, belt='#1c1a19', bib=None):
    def cf(bd, P, N, W):
        y = P[:, 1]; o = col(c, P) * cloth(P, .06, 70); jx = np.interp(y, [bd.J['footL'][1], bd.J['shinL'][1], bd.J['thighL'][1]], [abs(bd.J['footL'][0]), abs(bd.J['shinL'][0]), abs(bd.J['thighL'][0])]); jz = np.interp(y, [bd.J['footL'][1], bd.J['shinL'][1], bd.J['thighL'][1]], [bd.J['footL'][2], bd.J['shinL'][2] - .012, bd.J['thighL'][2]]); out = np.abs(P[:, 0]) > jx
        if stripe: o = mix(o, hexc(stripe), ss(.013, .0115, np.abs(P[:, 2] - jz)) * out * (y < bd.waist - .03))
        if crease: o = mix(o, o * 1.18, line(np.abs(P[:, 0]) - jx, .003) * (y < bd.J['thighL'][1] - .05) * .8)
        if belt: o = mix(o, hexc(belt), ss(bd.waist - .034, bd.waist - .032, y)); o = mix(o, hexc('#b9b2a0'), ((np.abs(P[:, 0]) < .018) & (y > bd.waist - .035) & (P[:, 2] > 0)) * 1.)
        return o
    return mk(cf, lambda bd, P, N, W: line(np.abs(P[:, 0]) - np.interp(P[:, 1], [bd.J['footL'][1], bd.J['shinL'][1], bd.J['thighL'][1]], [abs(bd.J['footL'][0]), abs(bd.J['shinL'][0]), abs(bd.J['thighL'][0])]), .004) * .0014 * (P[:, 1] < bd.J['thighL'][1] - .05) * crease)
def knit(c, bands=None, rib=110, tint=None):
    def cf(bd, P, N, W):
        y = P[:, 1]; a = arms(bd, P, W); o = col(c, P) * cloth(P, .08, 90); t = np.where(a > 0, limb(bd, P, 'armL', 'handL')[0], limb(bd, P, 'armR', 'handR')[0]); s = np.where(a != 0, bd.J['armL'][1] - t * .55 * bd.k, y)
        if bands:
            for y0, w, cc in bands: o = mix(o, hexc(cc), ss(w, w * .86, np.abs(s - bd.J['chest'][1] - y0)))
        return o * (.93 + .07 * np.sin(np.where(a != 0, 0, ang(bd, P)) * rib))[:, None]
    def hf(bd, P, N, W): a = arms(bd, P, W); q = np.where(a > 0, np.arctan2(*limb(bd, P, 'armL', 'handL')[1][:, 1:].T), np.arctan2(*limb(bd, P, 'armR', 'handR')[1][:, 1:].T)); return np.where(a != 0, np.sin(q * 34) * .0005, np.sin(ang(bd, P) * rib) * .0006) + seams_top(bd, P, W, yoke=False)
    return mk(cf, hf)
def leather(c, worn, lap=None, shirt='#d8d2c4', open_=.0, btn=None, pock=True, stripe=None):
    """jacket front with lapels; open_ is the half width of the open throat at the collar."""
    def v(bd, P):
        y1 = bd.J['neck'][1] + .01; y0 = bd.J['chest'][1] - .02 if lap is None else lap(bd); u = np.clip((P[:, 1] - y0) / (y1 - y0), 0, 1); return open_ * u ** .85, (P[:, 1] > y0) & (P[:, 2] > bd.J['chest'][2] + .03), u
    def cf(bd, P, N, W):
        a = arms(bd, P, W); hw, on, u = v(bd, P); ax = np.abs(P[:, 0]); f = (P[:, 2] > bd.J['chest'][2] + .02) & (a == 0); n = fbm(P * 34, 4); o = col(c, P) * (.84 + .34 * n)[:, None]; ed = ss(.50, .85, fbm(P * [120, 60, 120] + 9, 4)) * (.35 + .65 * ss(.25, .8, np.abs(N[:, 1]) + (a != 0) * .25)); o = mix(o, hexc(worn), ed * .42)
        if open_: ins = on & (ax < hw) & (a == 0); sc = col(shirt, P) * cloth(P, .04); sc = mix(sc, sc * .7, line(P[:, 0], .0035)); bt = np.hypot(P[:, 0], np.mod(P[:, 1], .07) - .035) < .0045; sc = mix(sc, hexc('#efe9dc'), bt * 1.); o = np.where(ins[:, None], sc, o); lw = .046 * ss(0, .25, u) * ss(1.25, .9, u); o = mix(o, o * 1.14, on & (ax > hw) & (ax < hw + lw)); o = mix(o, o * .42, line(ax - hw - lw, .0016) * on * (u > .03)); o = mix(o, o * .5, line(ax - hw, .0014) * on)
        low = f & ~(on & (ax < hw)); o = mix(o, o * .48, line(P[:, 0] - .004, .0018) * low * (P[:, 1] < bd.J['chest'][1] + .1))
        if btn:
            for sx in (btn[1] if len(btn) > 1 else [0]): o = mix(o, hexc(btn[0]), (np.hypot(P[:, 0] - .012 - sx, np.mod(P[:, 1] - bd.hem, .085) - .043) < .0085) * low * (P[:, 1] < (lap(bd) if lap else 9)))
        if pock:
            for sx in (-1, 1): m, e = box(P[:, 0] * sx, P[:, 1], .098, bd.hem + .125, .052, .012); o = mix(o, o * .5, e * f); 
        if stripe: t = np.where(a > 0, limb(bd, P, 'armL', 'handL')[0], limb(bd, P, 'armR', 'handR')[0]); o = mix(o, hexc(stripe), ((t > .88) & (t < .905) & (a != 0)) * 1.)
        return o
    def hf(bd, P, N, W):
        hw, on, u = v(bd, P); ax = np.abs(P[:, 0]); a = arms(bd, P, W); f = (P[:, 2] > bd.J['chest'][2] + .02) & (a == 0); lw = .046 * ss(0, .25, u) * ss(1.25, .9, u); h = seams_top(bd, P, W)
        if open_: h = h + ss(hw - .001, hw + .002, ax) * ss(hw + lw + .002, hw + lw - .002, ax) * on * .003 - (on & (ax < hw)) * .004
        for sx in (-1, 1):
            if pock: m, e = box(P[:, 0] * sx, P[:, 1], .098, bd.hem + .125, .052, .012); h = h + m * f * .0018
        return h - line(P[:, 0] - .004, .003) * f * (P[:, 1] < bd.J['chest'][1] + .1) * .0016
    return mk(cf, hf)
def suit(c, shirt, tie=None, waist=None, btn='#2a2320', check=None):
    lap = lambda bd: bd.J['spine'][1] + .075 * bd.k; b = leather(c, c, lap=lap, shirt=shirt, open_=.058, btn=(btn,), pock=True)
    def cf(bd, P, N, W):
        o = b(bd, P, N, W)[0]; y1 = bd.J['neck'][1] + .01; u = np.clip((P[:, 1] - lap(bd)) / (y1 - lap(bd)), 0, 1); ins = (P[:, 1] > lap(bd)) & (P[:, 2] > bd.J['chest'][2] + .03) & (np.abs(P[:, 0]) < .058 * u ** .85)
        if tie: w = .021 - .009 * u; w = np.where(u > .90, .013, w); o = mix(o, hexc(tie) * (.9 + .2 * (np.sin((P[:, 0] + P[:, 1]) * 420) > .3))[:, None], ins * ss(w, w - .002, np.abs(P[:, 0])))
        if check: o = np.where(ins[:, None], o, o * (1 - .10 * (line(np.mod(P[:, 0], .03) - .015, .002) + line(np.mod(P[:, 1], .03) - .015, .002)))[:, None])
        return o
    return mk(cf, lambda bd, P, N, W: b(bd, P, N, W, True))
def shirtp(c, pat=None, placket=True, vest=None, badge=False, epaul=None):
    def cf(bd, P, N, W):
        a = arms(bd, P, W); f = (P[:, 2] > bd.J['chest'][2] + .02) & (a == 0); o = col(c, P) * cloth(P, .04, 45); y = P[:, 1]
        if pat: o = pat(bd, P, o, a)
        if placket: o = mix(o, o * .76, line(np.abs(P[:, 0]) - .015, .0014) * f); o = mix(o, hexc('#f3efe4'), (np.hypot(P[:, 0], np.mod(y - bd.hem, .078) - .039) < .0048) * f)
        if vest: vn = np.clip((y - bd.J['spine'][1] - .06) / (.30 * bd.k), 0, 1); on = (a == 0) & (np.abs(P[:, 0]) > np.where(P[:, 2] > bd.J['chest'][2] + .02, .062 * vn ** .8, 0)) & (np.abs(P[:, 0]) < bd.J['armL'][0] - .015); o = np.where(on[:, None], col(vest, P) * cloth(P, .06), o); o = mix(o, hexc('#c8b27a'), on * f * (np.hypot(P[:, 0] - .008, np.mod(y - bd.hem, .055) - .027) < .005))
        if epaul: o = mix(o, hexc(epaul), ((y > bd.J['armL'][1] + .012) & (np.abs(P[:, 0]) > .09) & (np.abs(P[:, 2] - bd.J['armL'][2]) < .02) & (np.abs(P[:, 0]) < .17)) * 1.)
        return o
    return mk(cf, lambda bd, P, N, W: seams_top(bd, P, W) + line(np.abs(P[:, 0]) - .015, .002) * -.001 * (P[:, 2] > bd.J['chest'][2] + .02))
def police(c, white='#e9e6dc'):
    b = leather(c, c, lap=lambda bd: bd.J['chest'][1] + .10 * bd.k, shirt='#e9e6dc', open_=.036, btn=('#d8d2bf',), pock=True)
    strap = lambda bd, P: np.abs((P[:, 0] + .118 * bd.k) * .79 - (P[:, 1] - bd.belt - .02) * .50 * 1.0)
    def cf(bd, P, N, W):
        a = arms(bd, P, W); o = b(bd, P, N, W)[0]; s = (a == 0) * ss(.021, .0195, strap(bd, P)) * (P[:, 1] > bd.belt); o = mix(o, hexc(white), s); f = P[:, 2] > bd.J['chest'][2] + .02; o = mix(o, hexc('#111522'), line(P[:, 0], .010) * f * (P[:, 1] > bd.J['chest'][1] + .10 * bd.k) * (np.abs(P[:, 0]) < .012))
        for sx in (-1, 1): m, e = box(P[:, 0] * sx, P[:, 1], .078 * bd.k, bd.J['chest'][1] + .115 * bd.k, .036, .030); o = mix(o, o * .55, e * f * (1 - s))
        o = mix(o, hexc('#cfc9b6'), (np.hypot((P[:, 0] - .080 * bd.k), (P[:, 1] - bd.J['chest'][1] - .168 * bd.k)) < .014) * f); t = np.where(a > 0, limb(bd, P, 'armL', 'handL')[0], limb(bd, P, 'armR', 'handR')[0]); return mix(o, hexc(white), ((t > .885) & (t < .90) & (a != 0)) * 1.)
    return mk(cf, lambda bd, P, N, W: b(bd, P, N, W, True) + (arms(bd, P, W) == 0) * ss(.022, .019, strap(bd, P)) * .003 * (P[:, 1] > bd.belt))
def plain(c, amt=.05, f=60, h=None, fn=None):
    return mk(lambda bd, P, N, W: (fn(bd, P, N, col(c, P) * cloth(P, amt, f)) if fn else col(c, P) * cloth(P, amt, f)), h)
def shoep(c, sole='#d9d2c2', lace=None, toe=None, stripe=None):
    def cf(bd, P, N, W):
        o = col(c, P) * cloth(P, .10, 60); y = P[:, 1]; x = np.abs(P[:, 0]) - abs(bd.J['footL'][0]); z = P[:, 2] - bd.J['footL'][2]
        if toe: o = mix(o, hexc(toe), ss(.128, .134, z) * (y < .05))
        if lace: o = mix(o, hexc(lace), (np.abs(x + .004) < .017) * (z > .025) * (z < .115) * (np.mod(z, .0135) < .006) * (N[:, 1] > .25))
        if stripe: o = mix(o, hexc(stripe), (np.abs(np.mod(z - y * .5, .024) - .012) < .0045) * (z > .0) * (z < .065) * (y > .014) * (y < .055))
        return mix(o, hexc(sole) * (.9 + .1 * (np.sin(y * 1500) > 0))[:, None], ss(.0125, .0115, y))
    return mk(cf)
PARTED = [(0, .064), (18, .063), (32, .055), (44, .038), (54, .012), (66, -.014), (80, -.034), (100, -.045), (180, -.070)]
RIB = lambda c: plain(c, .05, 90, h=lambda bd, P, N, W: np.sin(ang(bd, P, bd.J['neck'][2]) * 44) * .0005)
COATS = lambda c: plain(c, .07, 45, fn=lambda bd, P, N, o: mix(mix(o, o * .5, line(P[:, 0] - .004, .0018) * (P[:, 2] > 0)), o * .5, sum(box(np.abs(P[:, 0]), P[:, 1], .105, bd.J['hips'][1] - .03, .052, .010)[1] for _ in (0,)) * (P[:, 2] > 0)))
floral = lambda bd, P, o, a: mix(mix(o, hexc('#b5482f'), ss(.60, .66, noise(P * 34))), hexc('#e7dcbf'), ss(.68, .72, noise(P * 41 + 30)))
stripes = lambda c, w=.012: (lambda bd, P, o, a: mix(o, hexc(c), (np.mod(ang(bd, P) * .16, w) < w * .22) * 1.))
checks = lambda c: (lambda bd, P, o, a: mix(o, hexc(c), np.clip((np.mod(ang(bd, P) * .16, .034) < .011) * .5 + (np.mod(P[:, 1], .034) < .011) * .5, 0, 1)))

MIX = lambda sex, age, mus='average', wt='average', c=.72, a=.18, s=.10: {f'caucasian-{sex}-{age}': c, f'african-{sex}-{age}': a, f'asian-{sex}-{age}': s, f'universal-{sex}-{age}-{mus}muscle-{wt}weight': 1}
def blend(*ms): r = {}; [r.__setitem__(k, r.get(k, 0) + v * w) for m, w in ms for k, v in m.items()]; return r
def person(mix, h):
    bd = Body(mix, h); q = np.unique(bd.eF[0]); bd.eye_r = np.linalg.norm(bd.V[q] - bd.eyes[0], axis=1).max(); bd.hem = bd.J['hips'][1] + .02; bd.waist = bd.J['spine'][1] + .02; bd.belt = bd.J['spine'][1]; return bd
def groom(bd, parts, civ_=True):
    """Hair and beards get locks; how long and how many depends on the cut."""
    out = list(parts); k = .62 if civ_ else 1.
    for i, p in enumerate(parts):
        if p.name == 'hair' and not any(q.name == 'hat' and q.V[:, 1].max() > p.V[:, 1].max() - .02 for q in parts): out.append(locks(bd, p, int((230 if p.hangs else 190) * k), (.06, .12) if p.hangs else (.028, .062), (.017, .032) if p.hangs else (.012, .022), lift=.004 if p.hangs else .003, straggle=.22 if p.hangs else .30, seed=i + 3))
        elif p.name == 'hair': out.append(locks(bd, p, int(70 * k), (.02, .045), (.010, .018), lift=.002, seed=i + 3))
        elif p.name == 'beard': out.append(locks(bd, p, int((150 if p.t0 > 300 else 60) * k), (.012, .030), (.007, .013), lift=.0015, straggle=.25, steps=4, short=True, seed=i + 3))
    return out
def face(bd, tone, iris='#4a3524', cut=None, **k): return [head(bd, (cut if cut is not None else bd.J['neck'][1] - .085), paint=skin(tone, **k)), hands(bd, paint=skin(tone)), eyes(bd, paint=eye(iris)), mouth(bd)]
cv = lambda *ps: [(p.V, p.T) for p in ps]
CAST = {}
def cast(f): CAST[f.__name__] = f; return f

@cast
def pina():
    bd = person(blend((MIX('female', 'young', 'average', 'average', .7, .2, .1), .56), (MIX('female', 'young', 'average', 'min', .7, .2, .1), .34), (MIX('female', 'young', 'max', 'min', .7, .2, .1), .10)), 1.70); bd.hem = bd.J['hips'][1] + .045
    b = pants(bd, bd.waist, flare=.032, knee=.002, tint=0, paint=denim()); t = top(bd, bd.hem, ease=.013, expand=.09, pin_cuffs=True, pin_hem=True, sleeve=.965, colliders=cv(b), paint=track('#a23327', '#e9e0ce', '#7d251c'))
    c = collar(bd, t, 'fold', h=.040, spread=.036, gap=.42, point=.010, paint=plain('#94301f')); r = collar(bd, t, 'roll', h=.040, paint=RIB('#e6dcc6'))
    hr = hull(bd, PARTED, lambda az, v, d: .021 + .011 * np.exp(-((d - 180) / 70) ** 2) + .006 * np.sin(np.clip(v * 3.1, 0, 3.1)), edge=.006, strands=.013, freq=34, swirl=.55, rag=.13, drop=[(0, 0), (44, 0), (54, .060), (70, .092), (100, .100), (180, .082)], flare=.012, part_x=.55, tint=0, paint=hairp('#17100c', '#3b271b'), rough=.62)
    return bd, [*face(bd, '#c89a78', '#5b4128', lips=.42, liner=.75), t, b, c, r, hr, shoes(bd, paint=shoep('#e6dfd0', '#c9a36b', '#f5f1e6', stripe='#b8382a'))], 1024, dict(detail=1.0)
@cast
def josip():
    bd = person(blend((MIX('male', 'old', 'average', 'max', .85, .1, .05), .62), (MIX('male', 'old', 'max', 'average', .85, .1, .05), .38)), 1.76); bd.hem = bd.waist - .03; b = pants(bd, bd.waist + .03, flare=.018, knee=.012, expand=.07, paint=trousers('#2c3a4c', False, belt=None)); sw = top(bd, bd.hem, ease=.012, expand=.07, paint=shirtp('#c9bfa8', placket=False, pat=lambda bd, P, o, a: np.where(((a == 0) & ((np.abs(P[:, 0]) < .13) & (P[:, 1] < bd.J['chest'][1] + .115) | (P[:, 1] < bd.J['spine'][1] + .06) | ((np.abs(np.abs(P[:, 0]) - .092) < .019) & (P[:, 1] > bd.J['chest'][1] + .1))))[:, None], hexc('#2c3a4c') * cloth(P, .10, 40), o * (.94 + .06 * np.sin(P[:, 1] * 700))[:, None])))
    r = collar(bd, sw, 'roll', h=.036, paint=RIB('#c3b89f')); cap = hull(bd, BEANIE, .017, edge=.010, strands=.003, freq=90, swirl=0, name='hat', tint=0, t0=560, t1=70, paint=plain('#4a2b28', .1, 120, lambda bd, P, N, W: np.sin(np.arctan2(P[:, 0], P[:, 2] - bd.C[2]) * 62) * .0009)); hr = hull(bd, SHORT, .008, strands=.004, tint=0, t0=300, t1=40, paint=hairp('#8d867b', '#c9c3b8'))
    return bd, [*face(bd, '#bf8d6d', '#5a6f78', brow='#a39c90', age=.9, blush=.7, thickb=1.35), sw, b, r, hr, cap, beard(bd, .017, tint=0, paint=hairp('#9a9388', '#dcd6ca')), shoes(bd, .15, ease=.010, paint=shoep('#3b2a1e', '#1d1714', '#6b4d33'))], 1024, dict(detail=.8)
@cast
def lidia():
    bd = person(blend((MIX('female', 'old', 'average', 'average', .85, .05, .1), .5), (MIX('female', 'old', 'average', 'min', .85, .05, .1), .25), (MIX('female', 'young', 'average', 'average', .85, .05, .1), .25)), 1.68); bd.hem = bd.waist - .035; b = pants(bd, bd.waist, flare=.012, paint=trousers('#2a2528', True)); t = top(bd, bd.hem, ease=.017, expand=.06, colliders=cv(b), paint=leather('#b08a5c', '#c39c6c', lap=lambda bd: bd.J['spine'][1] + .13, shirt='#4b2030', open_=.046, btn=('#3c2a1c', (-.035, .035)), pock=False)); sk = skirt(bd, bd.waist + .004, bd.J['shinL'][1] - .06, flare=.10, ease=.020, colliders=cv(b), paint=plain('#b08a5c', .10, 40, fn=lambda bd, P, N, o: mix(o, o * .45, line(P[:, 0] - .02, .002) * (P[:, 2] > 0))))
    bt = band(bd, bd.waist - .030, bd.waist + .016, [t.V], paint=plain('#7d5c39')); c = collar(bd, t, 'fold', h=.050, spread=.062, gap=.38, point=.018, paint=plain('#a37e52')); r = collar(bd, t, 'roll', h=.046, paint=RIB('#4b2030')); hr = hull(bd, SLICK, .020, strands=.006, tint=0, paint=hairp('#5f5751', '#b9b0a6'), rough=.5); bn = blob(bd.C + [0, .045, -.118], .040, 'head', wob=.22, tint=0, paint=hairp('#5f5751', '#b9b0a6'))
    return bd, [*face(bd, '#cfa384', '#46545a', brow='#4a403a', lips=.62, liner=.8, age=.55), t, sk, b, bt, c, r, hr, bn, shoes(bd, .09, paint=shoep('#33201c', '#15100e'))], 1024, dict(detail=.8)
@cast
def tancredi():
    bd = person(blend((MIX('male', 'young', 'max', 'max', .8, .15, .05), .6), (MIX('male', 'old', 'max', 'average', .8, .15, .05), .4)), 1.88); bd.hem = bd.J['hips'][1] - .055; b = pants(bd, bd.waist, flare=.026, knee=.004, paint=trousers('#3a332e')); t = top(bd, bd.hem, ease=.018, expand=.06, colliders=cv(b), flare=.10, paint=leather('#3d2418', '#7a4c30', lap=lambda bd: bd.J['chest'][1] - .06, shirt='#c7a05a', open_=.066, btn=('#1b120e',))); c = collar(bd, t, 'fold', h=.034, spread=.056, gap=.50, point=.034, paint=plain('#c7a05a')); hr = hull(bd, SLICK, .017, strands=.006, freq=52, swirl=.2, tint=0, paint=hairp('#0f0c0b', '#2c2420'), rough=.32)
    return bd, [*face(bd, '#b57f5c', '#2c2119', brow='#120d0b', stub=.55, thickb=1.6, cut=bd.J['neck'][1] - .13), t, b, c, hr, beard(bd, .008, True, t0=160, t1=20, tint=0, paint=hairp('#0f0c0b', '#2a211c')), shoes(bd, .09, paint=shoep('#2a1a13', '#0f0b09'))], 1024, dict(detail=.8)
@cast
def quarantotto():
    bd = person(blend((MIX('male', 'old', 'average', 'average', .9, .05, .05), .6), (MIX('male', 'old', 'average', 'max', .9, .05, .05), .4)), 1.74); bd.hem = bd.J['hips'][1] - .06; b = pants(bd, bd.waist, flare=.02, paint=trousers('#d9d0bb')); t = top(bd, bd.hem, ease=.017, expand=.05, colliders=cv(b), flare=.08, paint=suit('#dfd6c1', '#a9c0cc', '#7a1f2b', btn='#8c7b5a')); c = collar(bd, t, 'fold', h=.030, spread=.038, gap=.32, point=.010, paint=plain('#dfd6c1')); hr = hull(bd, SLICK, .015, strands=.005, tint=0, paint=hairp('#b8b1a6', '#ebe6dc'), rough=.45)
    return bd, [*face(bd, '#c08560', '#5d7f8c', brow='#cfc8bc', age=.8, blush=.6), t, b, c, hr, shoes(bd, .08, paint=shoep('#efe8da', '#7b5a3a'))], 1024, dict(detail=.8)
@cast
def goon_a():
    bd = person(MIX('male', 'young', 'max', 'average', .8, .15, .05), 1.83); bd.hem = bd.J['hips'][1] + .02; b = pants(bd, bd.waist, flare=.02, paint=denim('#23262d', '#4c525e')); t = top(bd, bd.hem, ease=.017, expand=.09, pin_hem=True, pin_cuffs=True, colliders=cv(b), paint=leather('#1e1b1a', '#4d4541', lap=lambda bd: bd.J['chest'][1] + .05, shirt='#5a5348', open_=.040, btn=None)); c = collar(bd, t, 'fold', h=.042, spread=.05, gap=.4, point=.02, paint=plain('#1b1918')); r = collar(bd, t, 'roll', h=.055, paint=RIB('#5a5348'))
    return bd, [*face(bd, '#b98a68', stub=.4), t, b, c, r, hull(bd, SHORT, .013, strands=.006, tint=0, paint=hairp('#1c1410', '#3d2b20')), shoes(bd, .09, paint=shoep('#1f1a18', '#0d0b0a'))], 512, dict(detail=.5)
@cast
def goon_b():
    bd = person(blend((MIX('male', 'young', 'average', 'max', .85, .1, .05), .5), (MIX('male', 'young', 'max', 'average', .85, .1, .05), .5)), 1.80); bd.hem = bd.J['hips'][1] + .02; b = pants(bd, bd.waist, flare=.012, knee=.006, expand=.09, paint=trousers('#26344f', False, '#d9d4c6', belt=None)); t = top(bd, bd.hem, ease=.015, expand=.10, pin_hem=True, pin_cuffs=True, colliders=cv(b), paint=track('#26344f', '#d9d4c6', '#1d2840')); c = collar(bd, t, 'stand', h=.045, gap=.3, paint=plain('#1d2840'))
    return bd, [*face(bd, '#c99c7c', stub=.5, blush=.6), t, b, c, hull(bd, SHORT, .006, strands=.002, tint=0, paint=hairp('#3a2a1d', '#5e4632')), shoes(bd, .085, paint=shoep('#dcd6c8', '#a7a294', '#ffffff', stripe='#26344f'))], 512, dict(detail=.5)
def cop(sex, h, tone, line_, thick, hc, drop=None):
    bd = person(MIX(sex, 'young', 'average', 'average', .8, .12, .08), h); bd.hem = bd.J['hips'][1] - .05; bd.belt = bd.J['spine'][1] - .005; b = pants(bd, bd.waist, flare=.006, paint=trousers('#2b3140', True, '#c9473a')); t = top(bd, bd.hem, ease=.015, expand=.05, colliders=cv(b), flare=.07, paint=police('#4d5f78')); c = collar(bd, t, 'fold', h=.038, spread=.04, gap=.3, paint=plain('#4d5f78')); bt = band(bd, bd.belt - .022, bd.belt + .022, [t.V], ease=.004, paint=plain('#ebe7dc', fn=lambda bd, P, N, o: mix(o, hexc('#c7b98d'), (np.abs(P[:, 0]) < .022) * (P[:, 2] > 0) * 1.))); hol = blob(np.array([-.175 * bd.k - .004, bd.belt - .085, bd.J['hips'][2] + .035]), np.array([.022, .075, .042]), 'hips', name='holster', t0=60, t1=16, paint=plain('#ebe7dc')); y0 = bd.eyey + .046
    cap = lathe(bd, [(.070, -.004), (.0835, -.006), (.0845, .020), (.086, .030), (.108, .056), (.106, .064), (.060, .068), (.002, .069)], y0, tilt=-.10, t0=230, paint=mk(lambda bd, P, N, W: mix(mix(col('#4d5f78', P), hexc('#e9e6dc'), (P[:, 1] < bd.eyey + .080) * (P[:, 1] > bd.eyey + .043) * 1.), hexc('#d3c48f'), (np.hypot(P[:, 0], P[:, 1] - bd.eyey - .083) < .015) * (P[:, 2] > bd.C[2] + .05) * 1.))); vz = visor(bd, y0 + .004, paint=plain('#14151a'), rough=.25)
    return bd, [*face(bd, tone, stub=.15 if sex == 'male' else 0, lips=.3 if sex == 'male' else .5), t, b, c, bt, hol, hull(bd, line_, thick, strands=.004, tint=0, drop=drop, t0=260, t1=40, paint=hairp(hc)), cap, vz, shoes(bd, .10, paint=shoep('#15130f', '#0b0a09'))], 512, dict(detail=.5)
@cast
def cop_m(): return cop('male', 1.80, '#c4946f', SHORT, .009, '#2a1d14')
@cast
def cop_f(): return cop('female', 1.70, '#cb9e7e', SLICK, .012, '#3a2417')

# ---------- townspeople: neutral cloth, coloured per person in the game ----------
G1, G2 = '#dcdcdc', '#d6d6d6'
def civ(mix, h, build, tone, hair, **f): bd = person(mix, h); ps = build(bd); bd.topp = next(p for p in ps if p.name == 'top'); return bd, ps + face(bd, tone, **f) + ([hair(bd)] if callable(hair) else [h_(bd) for h_ in hair]), 512, dict(detail=.46)
@cast
def fisher():
    def w(bd): bd.hem = bd.waist - .03; b = pants(bd, bd.waist, flare=.016, knee=.014, tint=2, expand=.09, paint=trousers('#cfcfcf', False, belt=None)); t = top(bd, bd.hem, ease=.022, expand=.09, tint=1, paint=leather('#d8d8d8', '#efefef', btn=('#4a4a4a',), pock=False)); s = skirt(bd, bd.waist + .02, bd.J['hips'][1] - .20, flare=.16, ease=.034, tint=1, colliders=cv(b), paint=COATS('#d8d8d8')); return [b, t, s, collar(bd, t, 'stand', h=.062, gap=.3, tint=1, paint=plain('#d8d8d8')), shoes(bd, .24, ease=.014, sole=.02, paint=shoep('#2d3a34', '#1b211e'))]
    return civ(MIX('male', 'old', 'max', 'average', .85, .1, .05), 1.77, w, '#b77d58', [lambda bd: hull(bd, SHORT, .010, strands=.004, t0=260, paint=hairp('#9a9a9a', '#e2e2e2')), lambda bd: hull(bd, BEANIE, .015, edge=.009, strands=.002, swirl=0, name='hat', tint=0, t0=300, paint=plain('#27313c', h=lambda bd, P, N, W: np.sin(np.arctan2(P[:, 0], P[:, 2] - bd.C[2]) * 60) * .0009)), lambda bd: beard(bd, .010, t0=220, paint=hairp('#9a9a9a', '#e2e2e2'))], age=.9, blush=.8, brow='#7a7268')
@cast
def worker():
    def w(bd): bd.hem = bd.waist - .03; b = pants(bd, bd.waist, flare=.018, knee=.01, tint=2, paint=trousers('#cfcfcf', False)); s = skirt(bd, bd.waist + .02, bd.J['hips'][1] - .27, flare=.13, ease=.030, tint=1, colliders=cv(b), paint=COATS(G1)); t = top(bd, bd.hem, ease=.020, expand=.06, tint=1, paint=leather(G1, '#ececec', shirt='#8b7d6a', open_=.038, btn=('#555555',), pock=False)); return [b, t, s, collar(bd, t, 'fold', h=.036, spread=.045, gap=.36, tint=1, paint=plain('#d2d2d2')), shoes(bd, .10, paint=shoep('#3a2a20', '#171210'))]
    def cap(bd): return lathe(bd, [(.078, -.002), (.088, .002), (.099, .013), (.097, .026), (.074, .037), (.002, .041)], bd.eyey + .050, tilt=-.20, tint=3, t0=170, paint=plain('#b9b9b9', .14, 120), warp=lambda P, th: P + np.stack([0 * th, 0 * th, 0 * th + 1], 1) * np.array([0, 0, 1]) * np.array([0, .002, .012, .016, .014, .012])[:, None, None] * bd.k)
    return civ(MIX('male', 'old', 'average', 'average', .85, .1, .05), 1.72, w, '#bb8763', [lambda bd: hull(bd, SHORT, .008, t0=240, tint=0, strands=.003, paint=hairp('#6f675e', '#a39b90')), cap, lambda bd: visor(bd, bd.eyey + .054, r=.090, out=.036, drop=.018, wid=.95, tint=3, paint=plain('#b0b0b0')), lambda bd: beard(bd, .007, True, t0=90, t1=16, tint=0, paint=hairp('#6f675e', '#a39b90'))], age=.8, brow='#6b6158')
@cast
def waiter():
    def w(bd): bd.hem = bd.waist - .045; b = pants(bd, bd.waist, flare=.016, paint=trousers('#1f1d1f')); t = top(bd, bd.hem, ease=.012, expand=.07, tint=0, paint=shirtp('#ece7db', vest='#241f22')); c = collar(bd, t, 'fold', h=.034, spread=.036, gap=.25, paint=plain('#f1ede2')); return [b, t, c, blob(np.array([0, bd.J['neck'][1] - .004, bd.J['neck'][2] + .068]), np.array([.036, .014, .010]), 'neck', name='bow', t0=60, t1=12, paint=plain('#5a1620')), shoes(bd, .08, paint=shoep('#151313', '#080707'))]
    return civ(MIX('male', 'young', 'average', 'average', .75, .15, .1), 1.76, w, '#c4926c', lambda bd: hull(bd, SLICK, .014, strands=.005, t0=420, paint=hairp('#8a8a8a', '#d8d8d8')))
@cast
def office():
    def w(bd): bd.hem = bd.J['hips'][1] - .07; b = pants(bd, bd.waist, flare=.022, tint=1, paint=trousers('#d2d2d2')); t = top(bd, bd.hem, ease=.017, expand=.05, flare=.08, colliders=cv(b), tint=1, paint=suit(G1, '#e6dcc4', '#6e2f22', check=True)); m = t.paint; t.paint = lambda bd, P, N, W, honly=False: m(bd, P, N, W, True) if honly else (*m(bd, P, N, W)[:2], ~((P[:, 1] > bd.J['spine'][1] + .075 * bd.k) & (P[:, 2] > bd.J['chest'][2] + .03) & (np.abs(P[:, 0]) < .058 * np.clip((P[:, 1] - bd.J['spine'][1] - .075 * bd.k) / (bd.J['neck'][1] + .01 - bd.J['spine'][1] - .075 * bd.k), 0, 1) ** .85)) * 1.); return [b, t, collar(bd, t, 'fold', h=.030, spread=.036, gap=.30, point=.012, tint=1, paint=plain('#d8d8d8')), shoes(bd, .08, paint=shoep('#3a2217', '#140d0a'))]
    return civ(blend((MIX('male', 'young', 'average', 'average', .8, .1, .1), .5), (MIX('male', 'old', 'average', 'max', .8, .1, .1), .5)), 1.77, w, '#c99b7a', [lambda bd: hull(bd, SHORT, .013, strands=.005, t0=420, paint=hairp('#8a8a8a', '#d8d8d8')), lambda bd: beard(bd, .007, True, t0=90, t1=16, paint=hairp('#8a8a8a', '#d8d8d8'))], age=.35)
@cast
def student():
    def w(bd): bd.hem = bd.J['hips'][1] + .035; b = pants(bd, bd.waist, flare=.050, knee=-.004, tint=2, expand=.05, paint=denim('#bdbdbd', '#f2f2f2', belt='#5b3a22')); t = top(bd, bd.hem, ease=.014, expand=.08, pin_hem=True, colliders=cv(b), tint=1, paint=leather('#cfcfcf', '#f5f5f5', shirt='#8b4a34', open_=.045, btn=('#a88a55',))); return [b, t, collar(bd, t, 'fold', h=.042, spread=.052, gap=.4, point=.024, tint=1, paint=plain('#d4d4d4')), shoes(bd, .10, paint=shoep('#8a6848', '#3a2c20'))]
    return civ(MIX('male', 'young', 'average', 'min', .7, .2, .1), 1.79, w, '#c7976f', lambda bd: hull(bd, PARTED, .021, edge=.005, strands=.012, freq=32, swirl=.5, rag=.15, over=[bd.topp], t0=520, t1=70, drop=[(0, 0), (50, 0), (64, .070), (90, .085), (180, .105)], flare=.010, paint=hairp('#8a8a8a', '#dedede')), stub=.35)
@cast
def oldman():
    def w(bd): bd.hem = bd.J['hips'][1] - .035; b = pants(bd, bd.waist, flare=.018, knee=.01, tint=2, paint=trousers('#cfcfcf')); t = top(bd, bd.hem, ease=.018, expand=.07, flare=.05, colliders=cv(b), tint=1, paint=mk(lambda bd, P, N, W: knit(G1)(bd, P, N, W)[0] * np.where(((np.abs(P[:, 0]) < .05 * np.clip((P[:, 1] - bd.J['chest'][1] + .02) / .25, 0, 1)) & (P[:, 2] > bd.J['chest'][2] + .03))[:, None], hexc('#f2e6c8'), 1.), knit(G1).__closure__ and (lambda bd, P, N, W: knit(G1)(bd, P, N, W, True)))); return [b, t, collar(bd, t, 'fold', h=.028, spread=.024, gap=.3, paint=plain('#d9ceb4')), shoes(bd, .08, paint=shoep('#4a3324', '#1c1410'))]
    def cap(bd): return lathe(bd, [(.078, -.002), (.088, .002), (.099, .013), (.097, .026), (.074, .037), (.002, .041)], bd.eyey + .050, tilt=-.20, tint=3, t0=170, paint=plain('#b9b9b9', .14, 120), warp=lambda P, th: P + np.stack([0 * th, 0 * th, 0 * th + 1], 1) * np.array([0, 0, 1]) * np.array([0, .002, .012, .016, .014, .012])[:, None, None] * bd.k)
    return civ(blend((MIX('male', 'old', 'min', 'average', .85, .1, .05), .6), (MIX('male', 'old', 'average', 'max', .85, .1, .05), .4)), 1.69, w, '#c39272', [lambda bd: hull(bd, SHORT, .008, t0=240, tint=0, strands=.003, paint=hairp('#aaa297', '#dcd6cc')), cap, lambda bd: visor(bd, bd.eyey + .054, r=.090, out=.036, drop=.018, wid=.95, tint=3, paint=plain('#b0b0b0'))], age=1., brow='#b3aba0', blush=.6)
@cast
def girl():
    def w(bd): bd.hem = bd.J['hips'][1] + .055; b = pants(bd, bd.waist, flare=.055, knee=-.006, tint=2, expand=.04, paint=denim('#c4c4c4', '#f4f4f4', belt='#7c4a2a')); t = top(bd, bd.hem, ease=.015, expand=.05, tint=1, pin_cuffs=True, pin_hem=True, colliders=cv(b), paint=knit('#e6e6e6', [(.12, .016, '#8f8f8f'), (.075, .012, '#ffffff'), (.03, .016, '#6f6f6f')])); return [b, t, collar(bd, t, 'roll', h=.036, tint=1, paint=plain('#d8d8d8')), shoes(bd, .09, paint=shoep('#7b4a2c', '#2b1b12'))]
    return civ(MIX('female', 'young', 'average', 'min', .7, .2, .1), 1.67, w, '#d0a383', lambda bd: hull(bd, PARTED, .018, edge=.005, strands=.010, freq=36, swirl=.3, rag=.07, over=[bd.topp], t0=600, t1=80, drop=[(0, 0), (48, 0), (60, .17), (90, .215), (180, .235)], flare=.014, part_x=0, paint=hairp('#8f8f8f', '#e2e2e2')), lips=.5, liner=.7)
@cast
def lady():
    def w(bd): bd.hem = bd.waist - .03; bd.waist += .01; t = top(bd, bd.hem, ease=.010, expand=.06, tint=1, paint=shirtp('#e8e8e8', pat=None)); m = t.paint; s = skirt(bd, bd.waist, bd.J['shinL'][1] - .05, flare=.10, ease=.014, tint=2, paint=plain('#dcdcdc', .06, 60, fn=lambda bd, P, N, o: mix(mix(o, o * .62, ((np.mod(ang(bd, P) * .19, .052) < .017) * .5 + (np.mod(P[:, 1], .052) < .017) * .5)), hexc('#f1ead8'), np.clip(line(np.mod(ang(bd, P) * .19, .052) - .034, .0022) + line(np.mod(P[:, 1], .052) - .034, .0022), 0, 1) * .6))); return [t, s, band(bd, bd.waist - .03, bd.waist + .008, [t.V, s.V], ease=.004, paint=plain('#4a2d20')), collar(bd, t, 'fold', h=.034, spread=.05, gap=.35, point=.02, tint=1, paint=plain('#eeeeee')), legs(bd, '#8c6a58'), shoes(bd, .055, paint=shoep('#4b2a22', '#1c110d'))]
    return civ(MIX('female', 'young', 'average', 'average', .75, .15, .1), 1.65, w, '#cc9d7d', lambda bd: hull(bd, SLICK, .030, strands=.010, freq=30, t0=520, t1=70, drop=[(0, 0), (70, 0), (90, .05), (180, .06)], flare=.018, paint=hairp('#8a8a8a', '#dedede')), lips=.6, liner=.8, shadow='#6f8a94')
@cast
def widow():
    def w(bd): bd.hem = bd.waist - .02; t = top(bd, bd.hem, ease=.018, expand=.05, tint=1, paint=leather('#d0d0d0', '#dcdcdc', btn=('#3a3a3a',), pock=False)); s = skirt(bd, bd.waist + .035, bd.J['shinL'][1] - .10, flare=.09, ease=.026, tint=1, paint=plain('#cccccc', .08, 40, fn=lambda bd, P, N, o: mix(o, o * .5, line(P[:, 0], .002) * (P[:, 2] > 0)))); return [t, s, collar(bd, t, 'fold', h=.038, spread=.05, gap=.3, tint=1, paint=plain('#c8c8c8')), legs(bd, '#5a4a45'), shoes(bd, .07, paint=shoep('#231c1a', '#0e0b0a'))]
    scarf = lambda bd: hull(bd, [(0, .058), (30, .050), (52, .024), (68, -.025), (82, -.060), (110, -.075), (180, -.095)], .014, edge=.006, strands=.003, freq=14, swirl=0, name='hat', tint=3, t0=420, t1=60, drop=[(0, 0), (75, 0), (95, .035), (180, .075)], flare=.010, paint=plain('#d2d2d2', .06, 40, fn=lambda bd, P, N, o: mix(o, o * .6, (noise(P * 60) > .66) * .7)))
    return civ(blend((MIX('female', 'old', 'average', 'max', .9, .05, .05), .6), (MIX('female', 'old', 'min', 'average', .9, .05, .05), .4)), 1.58, w, '#c99b7d', scarf, age=1., brow='#8d847a', lips=.2, liner=.2)
def legs(bd, tone): V = bd.V; q, f = region(V, bd.tF, (V[:, 1] < bd.J['shinL'][1] + .10) & (V[:, 1] > .04)); return Part('legs', V[q], f, bd.W[q], 260, 40, frames='legs', dens=.6, paint=plain(tone, .02), rough=.6)

# ---------- more of the town ----------
@cast
def sailor():
    def w(bd): bd.hem = bd.J['hips'][1] + .02; b = pants(bd, bd.waist, flare=.045, knee=.002, tint=2, paint=trousers('#c4c4c4', True)); t = top(bd, bd.hem, ease=.015, expand=.07, tint=0, pin_hem=True, pin_cuffs=True, colliders=cv(b), paint=knit('#e9e4d6', [(-.17 + i * .034, .006, '#27364f') for i in range(12)], rib=140)); return [b, t, collar(bd, t, 'roll', h=.030, paint=RIB('#e9e4d6')), shoes(bd, .08, paint=shoep('#2a211c', '#120d0b'))]
    return civ(MIX('male', 'young', 'max', 'average', .7, .2, .1), 1.79, w, '#b9855f', [lambda bd: hull(bd, SHORT, .009, strands=.004, t0=260, paint=hairp('#8a8a8a', '#d8d8d8')), lambda bd: hull(bd, [(0, .058), (40, .052), (75, .036), (100, .022), (180, .004)], .017, edge=.010, strands=.002, freq=80, swirl=0, name='hat', tint=0, t0=420, t1=60, paint=plain('#26324a', .1, 120))], stub=.45)
@cast
def biker():
    def w(bd): bd.hem = bd.waist - .02; b = pants(bd, bd.waist, flare=.006, knee=-.002, expand=.04, tint=2, paint=denim('#b9b9b9', '#ededed', belt='#1a1512')); t = top(bd, bd.hem, ease=.017, expand=.08, pin_hem=True, pin_cuffs=True, colliders=cv(b), paint=leather('#1d1b1b', '#57504a', lap=lambda bd: bd.J['chest'][1] - .02, shirt='#cfc8b8', open_=.050)); return [b, t, collar(bd, t, 'fold', h=.034, spread=.045, gap=.40, point=.022, paint=plain('#1f1c1c')), shoes(bd, .13, ease=.010, paint=shoep('#191615', '#0b0a09'))]
    return civ(MIX('male', 'young', 'average', 'min', .75, .15, .1), 1.82, w, '#c79a78', lambda bd: hull(bd, SLICK, .026, strands=.010, freq=30, t0=420, paint=hairp('#8a8a8a', '#d8d8d8')), stub=.35)
@cast
def gentleman():
    def w(bd): bd.hem = bd.waist - .03; b = pants(bd, bd.waist, flare=.016, paint=trousers('#35322f')); s = skirt(bd, bd.waist + .02, bd.J['shinL'][1] - .02, flare=.14, ease=.030, tint=1, colliders=cv(b), paint=COATS(G1)); t = top(bd, bd.hem, ease=.022, expand=.06, tint=1, colliders=cv(b), paint=suit(G1, '#ece6d6', '#3a2f45')); return [b, s, t, band(bd, bd.waist - .026, bd.waist + .010, [t.V], tint=1, paint=plain('#c2c2c2')), collar(bd, t, 'fold', h=.040, spread=.050, gap=.34, point=.014, tint=1, paint=plain('#d4d4d4')), shoes(bd, .08, paint=shoep('#2a1a13', '#0f0b09'))]
    def hat(bd): return lathe(bd, [(.128, -.004), (.130, .000), (.094, .004), (.088, .008), (.087, .050), (.083, .082), (.060, .092), (.030, .084), (.002, .082)], bd.eyey + .058, tilt=-.07, tint=3, t0=300, t1=60, paint=plain('#bdbdbd', .08, 90, fn=lambda bd, P, N, o: mix(o, o * .35, ss(bd.eyey + .088, bd.eyey + .086, P[:, 1]) * (np.hypot(P[:, 0], P[:, 2] - bd.C[2]) < .118))))
    return civ(blend((MIX('male', 'old', 'average', 'average', .85, .1, .05), .7), (MIX('male', 'young', 'average', 'max', .85, .1, .05), .3)), 1.78, w, '#c4957a', [lambda bd: hull(bd, SHORT, .008, t0=240, tint=0, strands=.003, paint=hairp('#5b534b', '#8f867b')), hat, lambda bd: beard(bd, .007, True, t0=140, t1=20, tint=0, paint=hairp('#4f463e', '#83796d'))], age=.7)
@cast
def waitress():
    def w(bd): bd.hem = bd.waist - .03; t = top(bd, bd.hem, ease=.011, expand=.05, tint=0, paint=shirtp('#ece6d8')); s = skirt(bd, bd.waist, bd.J['shinL'][1] + .04, flare=.10, ease=.014, tint=2, paint=plain('#cfcfcf', .06, 60, fn=lambda bd, P, N, o: mix(o, hexc('#f0ebdf'), ((np.abs(P[:, 0]) < .125) & (P[:, 2] > 0) & (P[:, 1] > bd.J['shinL'][1] + .10)) * 1.))); return [t, s, band(bd, bd.waist - .022, bd.waist + .010, [t.V, s.V], ease=.004, paint=plain('#efeadd')), collar(bd, t, 'fold', h=.030, spread=.036, gap=.30, point=.012, paint=plain('#efe9dc')), legs(bd, '#9a745f'), shoes(bd, .055, paint=shoep('#1d1815', '#0f0c0a'))]
    return civ(MIX('female', 'young', 'average', 'average', .7, .2, .1), 1.68, w, '#c8987a', [lambda bd: hull(bd, SLICK, .018, strands=.007, freq=36, t0=420, t1=60, paint=hairp('#8a8a8a', '#dedede')), lambda bd: blob(bd.C + np.array([0, .035, -.105]) * bd.k, np.array([.034, .034, .030]) * bd.k, 'head', tint=3, paint=hairp('#8a8a8a', '#d0d0d0'), wob=.25)], lips=.55, liner=.6)
@cast
def runner():
    def w(bd): bd.hem = bd.J['hips'][1] + .04; b = pants(bd, bd.waist, flare=.004, knee=.006, expand=.07, tint=1, paint=trousers('#d6d6d6', False, stripe='#f6f2e8', belt=None)); t = top(bd, bd.hem, ease=.014, expand=.08, tint=1, pin_hem=True, pin_cuffs=True, colliders=cv(b), paint=track('#d6d6d6', '#f6f2e8', '#b9b9b9')); return [b, t, collar(bd, t, 'fold', h=.036, spread=.028, gap=.36, point=.004, tint=1, paint=plain('#c2c2c2')), shoes(bd, paint=shoep('#e9e4d8', '#b98f5a', '#ffffff', stripe='#31507a'))]
    return civ(MIX('female', 'young', 'max', 'min', .7, .2, .1), 1.72, w, '#bd8a68', [lambda bd: hull(bd, SLICK, .015, strands=.006, freq=36, t0=420, t1=60, paint=hairp('#8a8a8a', '#dedede')), lambda bd: blob(bd.C + np.array([0, -.030, -.118]) * bd.k, np.array([.020, .075, .020]) * bd.k, 'head', tint=3, paint=hairp('#8a8a8a', '#d0d0d0'), wob=.3)], lips=.4)
@cast
def priest():
    def w(bd): bd.hem = bd.waist - .03; s = skirt(bd, bd.waist + .02, .055, flare=.15, ease=.020, paint=plain('#201f22', .08, 45, fn=lambda bd, P, N, o: mix(o, hexc('#4a464a'), (np.hypot(P[:, 0], np.mod(P[:, 1], .045) - .022) < .006) * (P[:, 2] > 0) * 1.))); t = top(bd, bd.hem, ease=.014, expand=.06, paint=plain('#201f22', .08, 45, fn=lambda bd, P, N, o: mix(o, hexc('#4a464a'), (np.hypot(P[:, 0], np.mod(P[:, 1], .045) - .022) < .006) * (P[:, 2] > bd.J['chest'][2] + .02) * 1.))); return [s, t, band(bd, bd.waist - .030, bd.waist + .014, [t.V, s.V], ease=.005, paint=plain('#2b2a2e')), collar(bd, t, 'roll', h=.030, paint=plain('#e9e4d8', .02)), shoes(bd, .06, paint=shoep('#17130f', '#0c0a08'))]
    return civ(blend((MIX('male', 'old', 'average', 'average', .9, .05, .05), .7), (MIX('male', 'old', 'average', 'max', .9, .05, .05), .3)), 1.73, w, '#c99b80', lambda bd: hull(bd, SHORT, .010, strands=.004, t0=380, tint=0, paint=hairp('#8f887e', '#d0c9bd')), age=.9, blush=.6)

if __name__ == '__main__':
    for n in sys.argv[1:] or CAST:
        t = time.time(); bd, parts, size, spec = CAST[n](); t1 = time.time() - t; bake(n, bd, groom(bd, parts, size < 1024), size, spec); print(f'   {n}: tailoring {t1:.1f}s', flush=True)
