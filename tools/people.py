"""Builds the cast and townspeople of Porto Verano.
Body: CC0 MakeHuman base mesh. Clothes: cut from the body, draped with a cloth solver, then baked to
small meshes with normal maps. Run:  python people.py <name> [<name> ...]"""
import sys, os, json, base64, time, zlib
import numpy as np
from scipy.spatial import cKDTree
from PIL import Image, ImageFilter
import trimesh, fast_simplification
from human import *
import drape as D

OUT = os.environ.get('OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/people')); os.makedirs(OUT, exist_ok=True)
B = {n: i for i, n in enumerate(BONES)}
lerp = lambda a, b, t: a + (b - a) * t
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def hexc(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def tri(F): F = np.asarray(F); return F if F.shape[1] == 3 else (lambda t: t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])])(np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]))
def nrm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def tnormals(V, T):
    n = np.zeros_like(V); fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], fn)
    return nrm(n)

# ---------- value noise used by fabric, hair and skin ----------
_r = np.random.default_rng(7); _P = _r.permutation(256); _P = np.concatenate([_P, _P, _P]); _G = _r.random(256)
def noise(p):
    i = np.floor(p).astype(int); f = p - i; f = f * f * (3 - 2 * f); i &= 255; r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                r = r + w * _G[_P[(_P[(_P[(i[:, 0] + dx) & 255] + i[:, 1] + dy) & 255] + i[:, 2] + dz) & 255]]
    return r
def fbm(p, o=4): return sum(noise(p * 2 ** k + 17 * k) * 0.5 ** k for k in range(o)) / sum(0.5 ** k for k in range(o))

class Part:
    def __init__(s, name, V, F, W, t0, t1, frames='body', dens=1.0, tint=0, paint=None, rough=0.85):
        s.name, s.V, s.T, s.W, s.t0, s.t1, s.frames, s.dens, s.tint, s.paint, s.rough = name, np.asarray(V, float), tri(F), W, t0, t1, frames, dens, tint, paint, rough
        s.N = tnormals(s.V, s.T); s.R = s.V; s.low = None

def gridlow(rows, cols, closed, sets, layer_at=None, keep=None):
    """Clean low meshes for strip-built parts. rows: list of (n,3). sets: [(column count, row indices), ...]"""
    n = len(rows[0]); out = []
    for nu, ri in sets:
        ri = [r for r in ri if r < len(rows)]; c = np.round(np.linspace(0, n if closed else n - 1, nu, endpoint=not closed)).astype(int); V = np.concatenate([rows[r][c] for r in ri]); F, L = [], []; m = len(c)
        for a in range(len(ri) - 1):
            i = np.arange(m if closed else m - 1); f = np.stack([a * m + i, (a + 1) * m + i, (a + 1) * m + (i + 1) % m, a * m + (i + 1) % m], 1)
            if keep is not None: f = f[keep[c[f[:, 0] % m]] & keep[c[f[:, 3] % m]]]
            F.append(f); L.append(np.full(len(f), int(layer_at is not None and ri[a] >= layer_at)))
        F = np.concatenate(F); L = np.concatenate(L); T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); out.append((V, T, np.concatenate([L, L])))
    return out

def region(V, F, keep):
    f = F[keep[F].all(1)]; q = np.unique(f); r = np.full(len(V), -1); r[q] = np.arange(len(q)); return q, r[f]
def boundary(F):
    F = np.asarray(F); k = F.shape[1]; e = np.concatenate([F[:, [i, (i + 1) % k]] for i in range(k)]); e = e[e[:, 0] != e[:, 1]]; s = np.sort(e, 1)
    u, i, c = np.unique(s, axis=0, return_index=True, return_counts=True); return e[i[c == 1]]
def loops(F):
    e = boundary(F); nx = dict(e.tolist()); out = []
    while nx:
        a = next(iter(nx)); L = [a]; b = nx.pop(a)
        while b != a and b in nx: L.append(b); b = nx.pop(b)
        out.append(np.array(L))
    return sorted(out, key=len, reverse=True)

class Body:
    base = None
    def __init__(s, mix, height):
        if Body.base is None: Body.base = Base(); Body.W = weights(Body.base)
        b = Body.base; V = b.morph(mix); body = b.F[b.G == b.names['body']]
        k = height / np.ptp(V[np.unique(body)][:, 1]); V = V * k; V[:, 1] -= V[np.unique(body)][:, 1].min()
        s.k = k; s.V, s.W = V, Body.W; s.bodyF = body; s.tF = b.F[b.G == b.names['helper-tights']]; s.sF = b.F[b.G == b.names['helper-skirt']]
        s.eF = [b.F[b.G == b.names[f'helper-{x}-eye']] for x in 'lr']; s.J = {n: b.joint(V, JOINT[n]) for n in BONES}
        s.Nt = vnormals(V, s.tF); s.Nb = vnormals(V, body); s.tight = np.unique(s.tF)
        s.kdt = cKDTree(V[s.tight]); s.eyes = [V[np.unique(f)].mean(0) for f in s.eF]; s.eyey = s.eyes[0][1]
        hd = np.unique(body); hd = hd[s.W[hd][:, B['head']] > 0.5]; s.headV = V[hd]; s.top = s.headV[:, 1].max()
        s.C = np.array([0, s.eyey + 0.03 * k, s.J['head'][2] - 0.012]); s.mouth = V[np.unique(body)][s._w('oris')[np.unique(body)] > 0.5].mean(0) if s._w('oris').max() > 0 else s.eyes[0] - [0, .07, 0]
    def _w(s, pre):
        w = np.zeros(len(s.V))
        for n, l in Body.base.w.items():
            if n.startswith(pre):
                for i, x in l: w[int(i)] += x
        return w
    def lookup(s, P, k=8):  # skin weights for any point near the body
        d, i = s.kdt.query(P, k=k); w = 1 / (d + 1e-3) ** 2; W = (s.W[s.tight][i] * w[..., None]).sum(1); return W / W.sum(1, keepdims=True)
    def arm(s, x): return s.W[:, [B['fore' + x], B['hand' + x], B['fing' + x]]].sum(1)
    def along(s, P, a, b): d = s.J[b] - s.J[a]; return ((P - s.J[a]) @ d) / (d @ d)

# ---------- garments ----------
def top(bd, hem, ease=0.012, expand=0.08, sleeve=0.97, pin_cuffs=False, pin_hem=False, neck=0.0, colliders=(), bend=0.6, flare=0.0, low_front=0.045, t0=1800, t1=230, **kw):
    V, k = bd.V, bd.k; J = bd.J; y = V[:, 1]; aL, aR = bd.arm('L') > .5, bd.arm('R') > .5
    t = np.where(aL, bd.along(V, 'foreL', 'handL'), np.where(aR, bd.along(V, 'foreR', 'handR'), -1))
    ny = J['neck'][1] + (0.012 + neck) * k; nz = J['neck'][2]; plane = lambda P: P[:, 1] - (ny - (P[:, 2] - nz) * low_front / 0.06)
    keep = (y > hem) & (plane(V) < 0) & (t < sleeve + .03)
    q, f = region(V, bd.tF, keep); G = V[q] + bd.Nt[q] * ease; bl = loops(f); pin = np.zeros(len(G)); cuff = []
    for L in bl:
        c = G[L].mean(0)
        if abs(c[0]) > 0.2 * k:
            x = 'L' if c[0] > 0 else 'R'; d = J['hand' + x] - J['fore' + x]; tt = bd.along(G[L], 'fore' + x, 'hand' + x); G[L] += (sleeve - tt)[:, None] * d; cuff.append(L); pin[L] = pin_cuffs
        elif c[1] < hem + 0.12 * k: G[L, 1] = hem; pin[L] = pin_hem; G[L] += (G[L] - c) * [flare, 0, flare]
        else: G[L, 1] -= plane(G[L]); pin[L] = 1
    d = np.maximum(0, (J['spine'][1] - G[:, 1]) / 0.25); tors = np.abs(G[:, 0]) < 0.24 * k
    G[tors & (y[q] < J['spine'][1])] += ((G - [0, 0, J['hips'][2]]) * [1, 0, 1] * (flare * d)[:, None])[tors & (y[q] < J['spine'][1])]
    e = len(G); g, gf = D.subdivide(G, f, 1); p2 = np.zeros(len(g)); p2[:e] = pin
    bb = np.unique(boundary(gf)); near = cKDTree(G[pin > 0]).query(g[bb])[0] < 0.02 if (pin > 0).any() else np.zeros(len(bb), bool); p2[bb[near]] = 1
    if expand: s, gf = D.drape(g, gf, p2, [(V[bd.tight], np.searchsorted(bd.tight, bd.tF))] + list(colliders), expand=expand, frames=24, bend=bend)
    else: s = g
    W = bd.lookup(g); h, hf = D.subdivide(s, gf, 1); W = interp(g, W, h, s); p = Part('top', h, hf, W, t0, t1, frames='top', dens=1.0, **kw); p.R = D.subdivide(g, gf, 1)[0]; return p

def interp(rest, W, P, posed, k=4):
    d, i = cKDTree(posed).query(P, k=k); w = 1 / (d + 1e-4); r = (W[i] * w[..., None]).sum(1); return r / r.sum(1, keepdims=True)

def pants(bd, waist, hem=0.035, ease=0.010, expand=0.05, knee=0.0, flare=0.03, t0=1100, t1=170, bend=0.8, **kw):
    V = bd.V; k = bd.k; J = bd.J; y = V[:, 1]; keep = (y < waist + .02 * k) & (y > hem + 0.012) & (bd.arm('L') + bd.arm('R') < .3)
    q, f = region(V, bd.tF, keep); G = V[q] + bd.Nt[q] * ease; pin = np.zeros(len(G))
    kn = J['shinL'][1]; side = np.where(G[:, 0] > 0, 1, -1)
    ax = np.stack([side * np.interp(G[:, 1], [J['footL'][1], kn, J['thighL'][1]], [abs(J['footL'][0]), abs(J['shinL'][0]), abs(J['thighL'][0])]), G[:, 1], np.interp(G[:, 1], [J['footL'][1], kn, J['thighL'][1]], [J['footL'][2] - .005, J['shinL'][2] - .012, J['thighL'][2]])], 1)
    r = G - ax; leg = G[:, 1] < J['thighL'][1] - 0.09 * k; R = np.hypot(r[:, 0], r[:, 2]); tgt = np.interp(G[:, 1], [hem, kn - .08, kn + .05, J['thighL'][1] - .09 * k], [0.062 + flare, 0.066 + flare * .35 + knee, 0.068 + knee, 0.0]) * k
    m = np.where(leg, np.maximum(R, tgt), R) / np.maximum(R, 1e-6); G = ax + r * np.stack([m, np.ones_like(m), m], 1)
    for L in loops(f):
        c = G[L].mean(0)
        if c[1] > waist - .1: G[L, 1] = waist; pin[L] = 1
        else: G[L, 1] = hem
    g, gf = D.subdivide(G, f, 1); p2 = np.zeros(len(g)); p2[:len(G)] = pin; bb = np.unique(boundary(gf)); p2[bb[g[bb, 1] > waist - .03]] = 1
    s = D.drape(g, gf, p2, [(V[bd.tight], np.searchsorted(bd.tight, bd.tF))], expand=expand, frames=22, bend=bend)[0] if expand else g
    s[:, 1] = np.maximum(s[:, 1], 0.012); W = bd.lookup(g); h, hf = D.subdivide(s, gf, 1)
    W = interp(g, W, h, s); L, Rr = [B[n + 'L'] for n in ('thigh', 'shin', 'foot', 'toe')], [B[n + 'R'] for n in ('thigh', 'shin', 'foot', 'toe')]
    lo = h[:, 1] < J['shinL'][1]                       # flares follow the shin, not the foot
    for a, b in ((L, 1), (Rr, 1)): W[:, a[1]] += np.where(lo, W[:, a[2]] + W[:, a[3]], 0); W[lo, a[2]] = 0; W[lo, a[3]] = 0
    p = Part('bottom', h, hf, W / W.sum(1, keepdims=True), t0, t1, frames='legs', dens=0.95, **kw); p.R = D.subdivide(g, gf, 1)[0]; return p

def skirt(bd, waist, hem, flare=0.05, ease=0.012, expand=0.05, slit=False, t0=700, t1=130, name='skirt', colliders=(), bend=0.5, **kw):
    V, k, J = bd.V, bd.k, bd.J; n, m = 72, 22; th = np.linspace(0, 2 * np.pi, n, endpoint=False); ys = np.linspace(waist, hem, m)
    P = np.concatenate([V[bd.tight]] + [c[0] for c in colliders]); P = P[(np.abs(P[:, 0]) < .3 * k)]; cz = J['hips'][2] + .02 * k; prev = None; rows = []
    for yy in ys:                                      # hang from the widest ring above
        s = P[np.abs(P[:, 1] - yy) < .022 * k]; u = np.stack([np.sin(th), np.cos(th)], 1); r = ((s[:, [0, 2]] - [0, cz]) @ u.T).max(0) + ease if len(s) > 20 else prev
        r = np.array([np.max(r * 1)]) if r is None else r; r = r if prev is None else np.maximum(r * .6, prev + flare * (ys[0] - ys[1]) / .5); prev = r
        rows.append(np.stack([np.sin(th) * r * .97, np.full(n, yy), cz + np.cos(th) * r], 1))
    G = np.concatenate(rows); i = np.arange(n); F = np.concatenate([np.stack([a * n + i, (a + 1) * n + i, (a + 1) * n + (i + 1) % n, a * n + (i + 1) % n], 1) for a in range(m - 1)])
    pin = np.zeros(len(G)); pin[:n] = 1; s = D.drape(G, F, pin, [(V[bd.tight], np.searchsorted(bd.tight, bd.tF))] + list(colliders), expand=expand, frames=26, bend=bend)[0] if expand else G
    W = np.zeros((len(G), 23)); t = np.clip((waist - G[:, 1]) / max(.01, waist - J['shinL'][1]), 0, 1); lr = ss(-.1 * k, .1 * k, G[:, 0]); f = ss(.1, .75, t) * .82
    W[:, 0] = 1 - f; W[:, B['thighL']] = f * lr; W[:, B['thighR']] = f * (1 - lr); h, hf = D.subdivide(s, F, 1)
    return Part(name, h, hf, interp(G, W, h, s), t0, t1, frames='body', dens=.9, **kw)

def shoes(bd, h=0.10, sole=0.016, ease=0.007, heel=0.0, t0=460, t1=70, **kw):
    V, J = bd.V, bd.J; q, f = region(V, bd.tF, V[:, 1] < h + .02); G = V[q] + bd.Nt[q] * ease
    for L in loops(f): G[L, 1] = h
    g, gf = D.subdivide(G, f, 2); lo = g[:, 1] < sole * 1.6; W = bd.lookup(g)
    c = np.where(g[:, :1] > 0, 1, -1) * [[J['footL'][0], 0, 0]] + [[0, 0, .05]]; g[lo] += nrm((g - c) * [1, 0, 1])[lo] * .004
    g[:, 1] = np.where(lo, np.where(g[:, 1] < sole * .9, -sole * .55, np.maximum(g[:, 1], sole * .8)), g[:, 1]); 
    return Part('shoe', g, gf, W, t0, t1, frames='feet', dens=.8, **kw)

def collar(bd, topp, kind='fold', h=0.045, spread=0.05, gap=0.35, t0=320, t1=40, point=0.02, **kw):
    """fold: shirt or jacket collar. roll: roll-neck tube. stand: short stand collar."""
    k, J = bd.k, bd.J; bV = topp.V; L = [l for l in loops(topp.T) if bV[l][:, 1].mean() > J['chest'][1] and abs(bV[l][:, 0].mean()) < .06][0]; R = bV[L]; c = R.mean(0)
    th0 = np.arctan2(R[:, 0] - c[0], R[:, 2] - c[2]); o = np.argsort(th0); n = 96; th = np.linspace(-np.pi, np.pi, n, endpoint=False)
    f = lambda q: np.interp(th, np.concatenate([th0[o] - 2 * np.pi, th0[o], th0[o] + 2 * np.pi]), np.tile(q[o], 3)); ring = np.stack([f(R[:, 0]), f(R[:, 1]), f(R[:, 2])], 1); out = nrm((ring - c) * [1, 0, 1])
    nk = bd.headV; nc = lambda yy: np.array([0, yy, np.interp(yy, [J['neck'][1], J['head'][1]], [J['neck'][2] - .005, J['head'][2] - .018])])
    rows = []; qn = bd.V[np.unique(bd.bodyF)]; wn = bd.W[np.unique(bd.bodyF)]; qn = qn[(wn[:, B['neck']] + wn[:, B['head']] > .55) & (np.abs(qn[:, 0]) < .070 * k)]
    def hug(P, yy, off, amt):                          # pull a ring towards the neck surface at a height
        c2 = nc(yy); sl = qn[np.abs(qn[:, 1] - yy) < .014 * k]; u = np.stack([np.sin(th), np.cos(th)], 1); r = ((sl[:, [0, 2]] - c2[[0, 2]]) @ u.T).max(0) + off; Q = np.stack([np.sin(th) * r, P[:, 1], c2[2] + np.cos(th) * r], 1); return lerp(P, Q, amt)
    if kind == 'roll':
        for a, b in ((-.004, 0), (.003, .3), (.003, .7), (.004, 1), (.007, 1.05), (.010, .95), (.011, .55), (.010, .25), (.004, .15)): rows.append(hug(ring + [0, h * b, 0], c[1] + h * b, .003 + a, min(1, .25 + b)))
        W = np.zeros((n * len(rows), 23)); vv = np.repeat([0, .3, .7, 1, 1, .95, .55, .25, .15], n); W[:, B['neck']] = .45 + .5 * vv; W[:, B['chest']] = .55 - .5 * vv
    else:
        op = ss(gap * .4, gap, np.abs(th)) if gap else np.ones(n)            # opens at the throat
        pt = np.exp(-((np.abs(th) - gap - .25) / .28) ** 2) * point; S = (spread + pt)[:, None] if kind == 'fold' else 0
        st = [(-.006, -.004), (-.002, .5), (.001, 1)]
        for a, b in st: rows.append(hug(ring + out * a * k + np.array([0, 1, 0]) * (h * b * (.35 + .65 * op))[:, None], c[1] + h * b, .010, .8 * max(0, b)))
        if kind == 'fold':
            tr = cKDTree(bV); tp = rows[-1]
            for b in (.12, .4, .75, 1):
                P = tp + out * (.006 + S * b * .92) + np.array([0, -1, 0]) * (b * (h * (.35 + .65 * op) + .3 * S[:, 0]))[:, None] + np.array([0, 0, 1]) * (pt * b * .5)[:, None]
                for _ in range(3): d, i = tr.query(P); s = ((P - bV[i]) * topp.N[i]).sum(1); P += topp.N[i] * np.maximum(0, .007 - s)[:, None]
                rows.append(P)
            d, i = tr.query(rows[-1]); rows.append(rows[-1] - topp.N[i] * .006)
        W = np.zeros((n * len(rows), 23)); W[:, B['chest']] = .62; W[:, B['neck']] = .38
    G = np.concatenate(rows); m = len(rows); i = np.arange(n); F = []
    for a in range(m - 1):
        f = np.stack([a * n + i, a * n + (i + 1) % n, (a + 1) * n + (i + 1) % n, (a + 1) * n + i], 1)
        if kind != 'roll' and gap: f = f[(np.abs(th[f[:, 0] % n]) > gap * .45) & (np.abs(th[f[:, 1] % n]) > gap * .45)]
        F.append(f)
    F = np.concatenate(F); g, gf = D.subdivide(G, F, 1); p = Part('collar', g, gf[:, ::-1], interp(G, W, g, G), t0, t1, frames='body4', dens=1.0, **kw); kp = np.abs(th) > gap * .45 if (kind != 'roll' and gap) else None
    p.low = gridlow(rows, n, True, [(30, [0, 1, 3, 4, 6, 8] if kind == 'roll' else [0, 2, 3, 4, 6, 7] if kind == 'fold' else [0, 1, 2]), (12, [0, 4, 7] if kind == 'roll' else [0, 2, 6] if kind == 'fold' else [0, 2])], layer_at=5 if kind == 'roll' else 2, keep=kp); return p

# ---------- head: hair, hats, beards ----------
class Scalp:
    def __init__(s, bd):
        s.bd = bd; V = bd.headV; d = V - bd.C; ear = (np.abs(V[:, 0]) > .066 * bd.k) & (V[:, 2] < bd.C[2] + .035) & (V[:, 1] < bd.eyey + .035) & (V[:, 1] > bd.eyey - .06); d = d[~ear]
        s.r = np.linalg.norm(d, axis=1); s.t = cKDTree(d / s.r[:, None])
    def R(s, dirs): d, i = s.t.query(nrm(dirs), k=10); w = 1 / (d + .02) ** 2; return (s.r[i] * w).sum(1) / w.sum(1)
    def line(s, az, pts):  # height of a line around the head, given (azimuth degrees, metres above the eyes)
        a, h = zip(*pts); return s.bd.eyey + np.interp(np.degrees(np.abs(az)), a, h) * s.bd.k

SHORT = [(0, .066), (30, .062), (48, .046), (62, .012), (72, -.012), (84, -.002), (96, .024), (114, .010), (132, -.038), (180, -.066)]
SLICK = [(0, .076), (25, .070), (42, .058), (60, .018), (72, -.022), (84, -.006), (96, .024), (114, .008), (132, -.045), (180, -.078)]
BOB   = [(0, .040), (25, .036), (45, .022), (60, -.010), (75, -.040), (100, -.050), (180, -.070)]
BEANIE= [(0, .050), (40, .044), (75, .018), (100, .004), (180, -.018)]
def hull(bd, line, thick, edge=.003, n=176, m=48, over=(), rag=.0, strands=0.0, freq=46, swirl=1.2, drop=None, flare=.0, inner=True, seed=0, part_x=.03, name='hair', t0=900, t1=110, tint=3, lift=None, **kw):
    sc = Scalp(bd); C = bd.C; az = np.linspace(-np.pi, np.pi, n, endpoint=False); yl = sc.line(az, line); rows = []
    el1 = []
    for a, yy in zip(az, yl):                          # elevation at which the skin crosses the line
        e = np.linspace(-1.2, 1.4, 70); d = np.stack([np.cos(e) * np.sin(a), np.sin(e), np.cos(e) * np.cos(a)], 1); y = C[1] + d[:, 1] * sc.R(d); el1.append(np.interp(yy, y, e))
    el1 = np.convolve(np.tile(el1, 3), np.ones(5) / 5, 'same')[n:2 * n]; el1 = el1 + (noise(np.stack([az * 22 + seed, 0 * az, 0 * az + 3], 1)) - .5) * (.07 if name == 'hair' else 0); v = np.linspace(0, 1, m); pole = np.pi / 2 - .02
    E1 = pole + (el1 - pole)[None] * v[:, None]; A = np.broadcast_to(az, E1.shape); d = np.stack([np.cos(E1) * np.sin(A), np.sin(E1), np.cos(E1) * np.cos(A)], -1); r = sc.R(d.reshape(-1, 3)).reshape(E1.shape)
    from scipy.ndimage import gaussian_filter
    r = np.concatenate([np.full((6, n), r[8].mean()), r]); r = gaussian_filter(r, (2.2, 5), mode=('nearest', 'wrap'))[6:]; r[:7] = lerp(r[6:7].mean(), r[:7], np.linspace(0, 1, 7)[:, None])
    T = thick(az, v[:, None], np.degrees(np.abs(az))) if callable(thick) else thick; prof = np.clip(1 - v[:, None] ** np.interp(np.degrees(np.abs(az)), [0, 40, 70], [3.2, 4, 7])[None], 0, 1) ** .5; t = edge + (T - edge) * prof
    q = np.stack([A * freq / 6.283 + swirl * v[:, None] * np.sign(A + part_x) + seed, v[:, None] * 2.2 + seed * 3 + 0 * A, 0 * A], -1).reshape(-1, 3); st = (np.abs(noise(q) * 2 - 1) * .65 + np.abs(noise(q * [2.7, 1.3, 1]) * 2 - 1) * .35).reshape(E1.shape)
    t = np.where((v[:, None] > .97) & (name == 'hair'), -.0015, t); P = C + d * (r + (t + strands * (st - .45) * np.clip(v[:, None] * 5, 0, 1) * prof))[..., None]; rows = [P[i] for i in range(m)]
    if lift is not None: rows = [lift(R, az, vv) for R, vv in zip(rows, v)]
    if drop:                                           # hanging hair: outer sheet down, inner sheet back up
        L = np.interp(np.degrees(np.abs(az)), *zip(*drop)); L = L * (1 + .22 * (np.abs(noise(np.stack([az * 5 + seed, 0 * az, 0 * az], 1)) * 2 - 1) - .5)) * (1 + rag * (np.abs((np.arange(n) / 4) % 2 - 1) * 2 - 1)); e = rows[int(m * .86)]; rows = rows[:int(m * .86) + 1]; o = nrm((e - C) * [1, 0, 1]); k = 14; base = e.copy()
        for i in range(1, k + 1):
            u = i / k; s = (st[int(m * .86)] - .45) * strands * 1.5; q2 = np.stack([az * freq / 6.283 + seed, np.full(n, u * 1.7 + 5), 0 * az], 1); s = strands * 1.6 * (np.abs(noise(q2) * 2 - 1) - .4)
            rows.append(base + np.array([0, -1, 0]) * (L * u)[:, None] + o * (flare * np.sin(u * 2.4) - .012 * u ** 3 + s)[:, None] * np.where(L > .005, 1, 0)[:, None])
        inner = inner and name != 'hair'
        if inner:
            for i in range(k, 0, -4): u = i / k; rows.append(base + np.array([0, -1, 0]) * (L * u * .985)[:, None] + o * (flare * np.sin(u * 2.4) - .012 * u ** 3 - .016))
    if over:
        CVv = np.concatenate([o.V for o in over]); CN = np.concatenate([o.N for o in over]); tr = cKDTree(CVv)
        for a in range(int(m * .86) + 1, len(rows)):
            for _ in range(4): dd, i = tr.query(rows[a]); sd = ((rows[a] - CVv[i]) * CN[i]).sum(1); rows[a] = rows[a] + CN[i] * np.where(dd < .09, np.maximum(0, (.022 if a < int(m * .86) + 15 else .008) - sd), 0)[:, None]
    G = np.concatenate(rows); mm = len(rows); i = np.arange(n); F = np.concatenate([np.stack([a * n + i, (a + 1) * n + i, (a + 1) * n + (i + 1) % n, a * n + (i + 1) % n], 1) for a in range(mm - 1)]); W = np.zeros((len(G), 23)); W[:, B['head']] = 1; lw = ss(bd.J['neck'][1] + .02, bd.J['neck'][1] - .10, G[:, 1]) * .8; W[:, B['head']] -= lw; W[:, B['chest']] += lw
    p = Part(name, G, F, W, t0, t1, frames='head6', dens=1.05, tint=tint, **kw); cap = int(m * .86) + 1 if drop else m; hi = [0, 4, 9, 16, 24, 32, 38] + ([41] + [cap + j for j in (3, 7, 11, 13)] if drop else [42, 45, 46, 47]); lo = [0, 9, 24, 41 if drop else 46] + ([cap + 6, cap + 13] if drop else [47])
    if drop and inner and name != 'hair': hi += [cap + 14, cap + 15, cap + 17]; lo += [cap + 17]
    p.rows = rows; p.cap = cap; p.hangs = bool(drop); p.low = gridlow(rows, n, True, [(dict(hat=26).get(name, 44) if t0 > 420 else 28 if t0 > 260 else 22, hi if t0 > 260 else [0, 9, 20, 32, 42, 46, 47] if not drop else hi[::2]), (12, lo)], layer_at=cap + 13 if drop else None); return p

def locks(bd, host, n=170, length=(.05, .11), width=(.016, .030), lift=.004, seed=1, free=.5, straggle=.35, steps=6, short=False):
    """Cards of hair combed over a host surface and off its edge. Each carries where it is across and along the strand; the game draws the strands."""
    rg = np.random.default_rng(seed); C = bd.C; keep = host.V[:, 1] > -9; A = host.V[host.T]; ar = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); cen = A.mean(1); q = nrm(cen - C); fn = nrm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])); out = (fn * q).sum(1) > .15
    if short: w = ar * out
    else: w = ar * out * (1 + 1.4 * ss(.4, -.2, q[:, 1])) * (1 + .8 * ss(.2, .9, q[:, 2]))
    pick = rg.choice(len(w), n, p=w / w.sum()); tr = cKDTree(host.V); V, N, F, U, R = [], [], [], [], []; part = np.array([.03 if not short else 0, 1, .15]); base = 0
    for c in range(n):
        t = pick[c]; b = rg.dirichlet([1, 1, 1]); p = (A[t] * b[:, None]).sum(0); L = rg.uniform(*length); wd = rg.uniform(*width); off = lift * rg.uniform(.4, 1.6); ph = rg.uniform(0, 6.28); nn = host.N[host.T[t]].mean(0); root = p.copy(); d = None; line_, nor = [], []
        for i in range(steps + 1):
            dd, j = tr.query(p); nn = nrm(nn * .4 + host.N[j] * .6); rel = p - C; flow = np.array([np.sign(rel[0] - .012) * .9 * ss(.2, .9, nrm(rel)[1]), -1.0, -.55 * ss(.3, .95, nrm(rel)[1]) - .15]); flow = flow - nn * (flow @ nn) * (1 if dd < .02 else free); flow = nrm(flow); side = np.cross(nn, flow); flow = nrm(flow + side * np.sin(ph + i * .8) * straggle); d = flow if d is None else nrm(d * .55 + flow * .45)
            line_.append(p.copy()); nor.append(nn); p = p + d * L / steps; dd, j = tr.query(p); sd = (p - host.V[j]) @ host.N[j]
            if dd < .022: p = p + host.N[j] * (off * (1 + .8 * i / steps) - sd) * (1 if sd < off else .5)
        for i, (P, n0) in enumerate(zip(line_, nor)):
            T_ = nrm(line_[min(i + 1, steps)] - line_[max(i - 1, 0)]); B_ = nrm(np.cross(n0, T_)); u = i / steps; ww = wd * (.75 + .5 * u - .55 * u ** 3) / 2
            for sgn in (-1, 1): V.append(P + B_ * ww * sgn - n0 * .0012); N.append(nrm(n0 + B_ * sgn * .45)); U.append([(sgn + 1) / 2, u]); R.append(root)
        for i in range(steps): a = base + i * 2; F += [[a, a + 1, a + 3], [a, a + 3, a + 2]]
        base += (steps + 1) * 2
    V = np.array(V); W = host.W[tr.query(V)[1]]; P_ = Part('locks', V, np.array(F), W, 10 ** 6, 0, frames='head6', tint=host.tint, paint=host.paint); P_.N = np.array(N); P_.card = np.array(U); P_.root = np.array(R); P_.host = host; return P_

def lathe(bd, prof, y0, tilt=0, sx=1.0, sz=1.22, cz=-.004, n=48, name='hat', bone='head', t0=260, t1=50, warp=None, **kw):
    th = np.linspace(-np.pi, np.pi, n, endpoint=False); P = []; k = bd.k
    for r, y in prof: P.append(np.stack([np.sin(th) * r * sx * k, np.full(n, y * k), np.cos(th) * r * sz * k], 1))
    P = np.array(P); P = warp(P, th) if warp else P; c, s = np.cos(tilt), np.sin(tilt); P = P @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]]); P = P + [0, y0, bd.C[2] + cz]
    G = P.reshape(-1, 3); i = np.arange(n); m = len(prof); F = np.concatenate([np.stack([a * n + i, (a + 1) * n + i, (a + 1) * n + (i + 1) % n, a * n + (i + 1) % n], 1) for a in range(m - 1)]); W = np.zeros((len(G), 23)); W[:, B[bone]] = 1
    g, gf = D.subdivide(G, F, 1); p = Part(name, g, gf, interp(G, W, g, G), t0, t1, frames='head6', dens=.9, tint=kw.pop('tint', 0), **kw); p.low = gridlow(list(P), n, True, [(22, list(range(m))), (10, [0, 2, m // 2 + 1, m - 1])]); return p

def visor(bd, y0, r=.088, out=.05, drop=.018, wid=1.15, **kw):
    k = bd.k; a = np.linspace(-wid, wid, 25); rows = []
    for u, dy in ((0, .006), (.5, .006), (1, 0), (1, -.004), (.5, .001), (0, .001)):
        w = np.cos(a / wid * np.pi / 2) ** .6; rr = r + out * u * w; rows.append(np.stack([np.sin(a) * rr * .98 * k, y0 + (dy - drop * u * w * u) * k, bd.C[2] - .004 + np.cos(a) * rr * 1.2 * k], 1))
    G = np.concatenate(rows); n = 25; i = np.arange(n - 1); F = np.concatenate([np.stack([q * n + i, (q + 1) * n + i, (q + 1) * n + i + 1, q * n + i + 1], 1) for q in range(5)]); W = np.zeros((len(G), 23)); W[:, B['head']] = 1
    p = Part('visor', G, F, W, 90, 16, frames='head6', dens=.8, **kw); p.low = gridlow(rows, n, False, [(11, [0, 1, 2, 3, 4, 5]), (5, [0, 2, 5])]); return p

def beard(bd, thick=.012, stache_only=False, t0=420, t1=50, **kw):
    V = bd.V; q0 = np.unique(bd.bodyF); m = bd.mouth; k = bd.k; e = bd.eyey; P = V; jaw = (P[:, 1] < m[1] + .028 * k) & (P[:, 1] > m[1] - .085 * k) & (P[:, 2] > bd.C[2] - .005) & (bd.W[:, B['head']] > .55)
    if stache_only: jaw &= (np.abs(P[:, 0]) < .036 * k) & (P[:, 1] > m[1] - .004 * k) & (P[:, 1] < m[1] + .022 * k)
    q, f = region(V, bd.bodyF, jaw); G, N = V[q], bd.Nb[q]; dm = np.sqrt(((G[:, 0]) / (.027 * k)) ** 2 + ((G[:, 1] - m[1] + .002) / (.010 * k)) ** 2); dm = np.sqrt((G[:, 0] / (.021 * k)) ** 2 + ((G[:, 1] - m[1] + .0045) / (.0062 * k)) ** 2); open_ = ss(.8, 1.3, dm) if not stache_only else ss(m[1] + .001, m[1] + .007, G[:, 1])
    side = ss(m[1] + .028 * k, m[1] + .010 * k, G[:, 1]) if not stache_only else ss(.037 * k, .028 * k, np.abs(G[:, 0])) * ss(m[1] + .021 * k, m[1] + .015 * k, G[:, 1])
    nz = fbm(G * [420, 130, 420], 3) - .5; G = G + N * ((thick * open_ * side) * (1 + nz * .7) - .0025)[:, None] + np.array([0, -1, 0]) * (thick * .45 * open_ * side * ss(m[1], m[1] - .05, G[:, 1]))[:, None]
    g, gf = D.subdivide(G, f, 1); W = np.zeros((len(g), 23)); W[:, B['head']] = 1; return Part('beard', g, gf, W, t0, t1, frames='head', dens=1.1, tint=kw.pop('tint', 3), **kw)

def blob(c, r, bone, name='bun', rot=None, n=20, m=12, t0=120, t1=24, wob=0, **kw):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); e = np.linspace(-np.pi / 2 + .05, np.pi / 2 - .05, m); G = np.array([[np.cos(y) * np.sin(x), np.sin(y), np.cos(y) * np.cos(x)] for y in e for x in a]); G = G * (1 + wob * (fbm(G * [9, 2, 9]) - .5)[:, None]) * r
    if rot is not None: G = G @ rot
    G = G + c; i = np.arange(n); F = np.concatenate([np.stack([q * n + i, q * n + (i + 1) % n, (q + 1) * n + (i + 1) % n, (q + 1) * n + i], 1) for q in range(m - 1)]); W = np.zeros((len(G), 23)); W[:, B[bone]] = 1
    return Part(name, G, F, W, t0, t1, frames='head6', dens=.8, **kw)

def band(bd, y0, y1, colliders, ease=.006, n=64, name='belt', t0=150, t1=30, **kw):
    P = np.concatenate([c for c in colliders]); k = bd.k; th = np.linspace(0, 2 * np.pi, n, endpoint=False); u = np.stack([np.sin(th), np.cos(th)], 1); ym = (y0 + y1) / 2; s = P[(np.abs(P[:, 1] - ym) < .02) & (np.abs(P[:, 0]) < .3 * k)]; cz = s[:, 2].mean(); r = ((s[:, [0, 2]] - [0, cz]) @ u.T).max(0)
    rows = [(y0, -.004), (y0, ease), (y1, ease), (y1, -.004)]; G = np.concatenate([np.stack([np.sin(th) * (r + e), np.full(n, y), cz + np.cos(th) * (r + e)], 1) for y, e in rows]); i = np.arange(n); F = np.concatenate([np.stack([a * n + i, a * n + (i + 1) % n, (a + 1) * n + (i + 1) % n, (a + 1) * n + i], 1) for a in range(3)])
    p = Part(name, G, F, bd.lookup(G), t0, t1, frames='body4', dens=.8, **kw); p.low = gridlow([G[a * n:(a + 1) * n] for a in range(4)], n, True, [(24, [0, 1, 2, 3]), (10, [0, 1, 2, 3])]); p.low = [(a, t[:, ::-1], l) for a, t, l in p.low]; return p

def head(bd, cut, t0=1300, t1=150, **kw):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    V = bd.V; q, f = region(V, bd.bodyF, (V[:, 1] > cut) & (bd.W[:, [B['clavL'], B['clavR'], B['armL'], B['armR']]].sum(1) < .97) & (np.abs(V[:, 0]) < .115 * bd.k)); solid = np.concatenate([tri(bd.bodyF)] + [tri(e) for e in bd.eF]); rm = RayMeshIntersector(trimesh.Trimesh(V, solid, process=False)); g = V[q]; c = g[f].mean(1); n = nrm(np.cross(g[f[:, 2]] - g[f[:, 0]], g[f[:, 3]] - g[f[:, 1]])); k = 96; h = np.random.default_rng(1).normal(size=(len(c), k, 3)); h = nrm(nrm(h) + n[:, None] * 1.01); vis = (~rm.intersects_any(np.repeat(c + n * .0006, k, 0), h.reshape(-1, 3))).reshape(-1, k).mean(1); f = f[vis > .045]; u = np.unique(f); r = np.full(len(g), -1); r[u] = np.arange(len(u)); p = Part('head', g[u], r[f], bd.W[q][u], t0, t1, frames='face', dens=1.75, rough=.62, **kw); P = p.V; k = bd.k; e = bd.eyes[0]; m = bd.mouth
    q = P - np.stack([np.where(P[:, 0] > 0, 1, -1) * abs(e[0]), np.full(len(P), e[1]), np.full(len(P), e[2])], 1); de = np.linalg.norm(q, axis=1) / bd.eye_r; up = q[:, 1] / np.maximum(1e-6, np.linalg.norm(q, axis=1)); lid = ss(1.62, 1.16, de) * ss(-.02, .16, up) * (P[:, 2] > e[2]); y = P[:, 1] - m[1]; jaw = ss(.0006, -.0016, y + .0006) * ss(-.075 * k, -.030 * k, y) * ss(bd.C[2] - .005, bd.C[2] + .045, P[:, 2]) * ss(.060 * k, .030 * k, np.abs(P[:, 0])); p.fid = np.where(lid > .04, 20 + np.round(lid * 20), np.where(jaw > .03, 50 + np.round(jaw * 60), 0)).astype(int); bd.facej = [float(abs(e[0])), float(e[1]), float(e[2]), float(bd.eyey - .030 * k), float(bd.C[2] + .004)]; return p
def mouth(bd):
    m = bd.mouth; return blob(np.array([0, m[1] - .001, m[2] - .017 * bd.k]), np.array([.021, .0085, .010]) * bd.k, 'head', name='mouth', t0=60, t1=8, paint=lambda bd_, P, N, W, honly=False: (np.tile([.16, .05, .045], (len(P), 1)), None, None))
def fingers(bd):
    """Which finger each body vertex belongs to (1-5 left, 6-10 right, thumb first) and, per finger: knuckle, direction, length, the way it curls, root of the thumb."""
    b = Body.base; w = np.zeros((len(bd.V), 11)); T = []
    for name, l in b.w.items():
        if name.startswith('finger'):
            for i, x in l: w[int(i), int(name[6]) + (0 if name.endswith('.L') else 5)] += x
    J = lambda n, e='head': b.joint(bd.V, f'{n}____{e}')
    for x in 'LR':
        W, K2, K5, tip = J(f'wrist.{x}'), J(f'finger2-1.{x}'), J(f'finger5-1.{x}'), J(f'finger1-3.{x}', 'tail'); n = nrm(np.cross(K2 - W, K5 - W)); n = n * np.sign((tip - (K2 + K5) / 2) @ n)
        for i in range(1, 6):
            root = J(f'finger{i}-1.{x}'); K = J(f'finger1-2.{x}') if i == 1 else root; e = J(f'finger{i}-3.{x}', 'tail'); F = nrm(e - K); q = nrm((K2 * .35 + K5 * .65) + n * .035 - K) if i == 1 else n; q = nrm(q - F * (F @ q)); T.append(np.concatenate([K, F, [np.linalg.norm(e - K)], q, root]))
    return np.where(w.sum(1) > .5, w.argmax(1), 0), np.round(np.array(T), 5).tolist()
def hands(bd, t=.86, t0=1500, t1=56, **kw):
    V = bd.V; a = np.where(bd.arm('L') > .5, bd.along(V, 'foreL', 'handL'), np.where(bd.arm('R') > .5, bd.along(V, 'foreR', 'handR'), -1)); q, f = region(V, bd.bodyF, a > t); fid, bd.hand = fingers(bd); p = Part('hand', V[q], f, bd.W[q], t0, t1, frames='hands', dens=.85, rough=.62, **kw); p.fid = fid[q]; return p
def eyes(bd, **kw):
    out = []
    for f in bd.eF: q = np.unique(f); r = np.full(len(bd.V), -1); r[q] = np.arange(len(q)); g, gf = D.subdivide(bd.V[q], r[f], 1); W = np.zeros((len(g), 23)); W[:, B['head']] = 1; out.append((g, tri(gf), W))
    V = np.concatenate([o[0] for o in out]); F = np.concatenate([out[0][1], out[1][1] + len(out[0][0])]); keep = V[F].mean(1)[:, 2] > bd.eyes[0][2] - .002; return Part('eye', V, F[keep], np.concatenate([o[2] for o in out]), 90, 14, frames='head', dens=2.2, rough=.12, **kw)

# ---------- baking ----------
def frames_for(kind, bd):
    I = np.eye(3); J = bd.J
    def limb(a, b, sgn):
        v = nrm(J[a] - J[b]); n = np.array([0, 0, 1.]); u = nrm(np.cross(v, n)); n = np.cross(u, v); return np.stack([u, v, n])
    if kind in ('top',): return [('t', I), ('L', limb('armL', 'handL', 1)), ('R', limb('armR', 'handR', 1))], [0, 1, 2, 3]
    if kind == 'legs': return [('L', I), ('R', I)], [0, 1, 2, 3]
    if kind == 'feet': return [('L', I), ('R', I)], [0, 1, 2, 3, 4]
    if kind == 'hands': return [('L', limb('handL', 'fingL', 1)), ('R', limb('handR', 'fingR', 1))], [0, 1, 2, 3]
    if kind == 'head': return [('t', I)], [0, 1, 2, 3, 4]
    if kind == 'face': return [('t', I), ('n', I)], [0, 1, 2, 3, 4, 5]
    if kind == 'head6': return [('t', I)], [0, 1, 2, 3, 4, 5]
    return [('t', I)], [0, 1, 2, 3]
DIRS = np.array([[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]], float)
def axes(d):  # chart u, v axes for a facing direction
    return [(np.array([1, 0, 0.]), np.array([0, 1, 0.])), (np.array([-1, 0, 0.]), np.array([0, 1, 0.])), (np.array([0, 0, -1.]), np.array([0, 1, 0.])), (np.array([0, 0, 1.]), np.array([0, 1, 0.])), (np.array([1, 0, 0.]), np.array([0, 0, -1.])), (np.array([1, 0, 0.]), np.array([0, 0, 1.]))][d]

def simplify(p, n):
    if n >= len(p.T): return p.V.copy(), p.T.copy()
    v, f = fast_simplification.simplify(p.V.astype(np.float32), p.T.astype(np.int32), target_count=int(n), agg=4); f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; u = np.unique(f); r = np.full(len(v), -1); r[u] = np.arange(len(u)); return v[u].astype(float), r[f]

def bake(name, bd, parts, size, spec):
    charts = {}; lods = [[], []]; t0 = time.time()
    cards = [p for p in parts if hasattr(p, 'card')]; parts = [p for p in parts if not hasattr(p, 'card')]
    for pi, p in enumerate(parts):
        fr, dirs = frames_for(p.frames, bd); tr = cKDTree(p.V)
        for l, n in ((0, p.t0), (1, p.t1)):
            V, T, lay = (*simplify(p, n * spec.get('detail', 1) if l == 0 else n), None) if p.low is None else p.low[l]; N = tnormals(V, T); _, i = tr.query(V, k=1); flip = (N * p.N[i]).sum(1) < -.2; N[flip] = p.N[i][flip]; N = p.N[i].copy() if getattr(p, 'exact', None) is not None else N; W = p.W[i]; c = V[T].mean(1); fn = nrm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])); fn = nrm(fn + nrm(N[T].mean(1)))
            if p.frames == 'top': w = W[T].mean(1); s = np.where(w[:, [B['armL'], B['foreL'], B['handL']]].sum(1) > .5, 1, np.where(w[:, [B['armR'], B['foreR'], B['handR']]].sum(1) > .5, 2, 0))
            elif p.frames == 'face': s = (W[T].mean(1)[:, B['head']] < .5).astype(int)
            elif len(fr) == 2: s = (c[:, 0] < 0).astype(int)
            else: s = np.zeros(len(T), int)
            R = np.array([f[1] for f in fr])[s]; s = s if lay is None else s + 10 * lay; ln = np.einsum('nij,nj->ni', R, fn); bias = np.array([1.25, 1.25, 1, 1, 1.0, 1.0]); sc = ln @ (DIRS[dirs] * bias[dirs][:, None]).T; d = np.array(dirs)[sc.argmax(1)]
            # smooth out single stray triangles
            for _ in range(2):
                ed = {}; 
                for ti, t in enumerate(T):
                    for a, b in ((0, 1), (1, 2), (2, 0)): ed.setdefault((min(t[a], t[b]), max(t[a], t[b])), []).append(ti)
                nb = [[] for _ in T]
                for q in ed.values():
                    if len(q) == 2: nb[q[0]].append(q[1]); nb[q[1]].append(q[0])
                nd = d.copy()
                for ti, q in enumerate(nb):
                    dd = [d[x] for x in q if s[x] == s[ti]]
                    if len(dd) >= 2 and d[ti] not in dd: nd[ti] = dd[0]
                d = nd
            for key in set(zip(s.tolist(), d.tolist())):
                m = (s == key[0]) & (d == key[1]); Rf = fr[key[0] % 10][1]; u, v = axes(key[1]); Q = V[T[m]].reshape(-1, 3) @ Rf.T; uv = np.stack([Q @ u, Q @ v], 1); ch = charts.setdefault((pi,) + key, dict(lo=np.full(2, 1e9), hi=np.full(2, -1e9), dens=p.dens, U=u @ Rf, V=v @ Rf)); ch['lo'] = np.minimum(ch['lo'], uv.min(0)); ch['hi'] = np.maximum(ch['hi'], uv.max(0))
            lods[l].append((pi, V, T, N, W, s, d, p.fid[i] if hasattr(p, 'fid') else np.zeros(len(V), int)))
    # shelf packing
    keys = sorted(charts, key=lambda k: -(charts[k]['hi'] - charts[k]['lo'])[1] * charts[k]['dens']); pad = 3
    def pack(ppm):
        x = y = pad; sh = 0
        for k in keys:
            c = charts[k]; w, h = np.ceil((c['hi'] - c['lo']) * ppm * c['dens']) + 1
            if x + w + pad > size: x = pad; y += sh + pad; sh = 0
            if y + h + pad > size or w + 2 * pad > size: return False
            c['x'], c['y'] = x, y; x += w + pad; sh = max(sh, h)
        return True
    lo, hi = 50, 4000
    for _ in range(18):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if pack(mid) else (lo, mid)
    pack(lo); ppm = lo
    # occlusion on the detailed surface
    allV = np.concatenate([p.V for p in parts]); off = np.cumsum([0] + [len(p.V) for p in parts]); allT = np.concatenate([p.T + o for p, o in zip(parts, off)]); from trimesh.ray.ray_pyembree import RayMeshIntersector
    rm = RayMeshIntersector(trimesh.Trimesh(allV, allT, process=False)); rng = np.random.default_rng(3); ao = []
    for p in parts:
        k = 40; h = rng.normal(size=(len(p.V), k, 3)); h = nrm(nrm(h) + p.N[:, None] * 1.02); o = np.repeat(p.V + p.N * .0025, k, 0); hit = rm.intersects_any(o, h.reshape(-1, 3)); loc = hit.reshape(-1, k).mean(1); ao.append(1 - loc * .92)
    # paint
    col = np.zeros((size, size, 3)); nm = np.tile([.5, .5, 1.], (size, size, 1)); rgh = np.zeros((size, size)); done = np.zeros((size, size), bool); out = []
    for l in (0, 1):
        VV, NN, UV, WW, TT, TI, FI = [], [], [], [], [], [], []; base = 0; HU = []; SU = []
        for pi, V, T, N, W, s, d, fi in lods[l]:
            p = parts[pi]
            for key in sorted(set(zip(s.tolist(), d.tolist()))):
                c = charts[(pi,) + key]; m = (s == key[0]) & (d == key[1]); t = T[m]; q = np.unique(t); r = np.full(len(V), -1); r[q] = np.arange(len(q)); sc = ppm * c['dens']; px = np.stack([(V[q] @ c['U'] - c['lo'][0]) * sc + c['x'], (V[q] @ c['V'] - c['lo'][1]) * sc + c['y']], 1); VV.append(V[q]); NN.append(N[q]); WW.append(W[q]); UV.append(px / size); TT.append(r[t] + base); TI.append(np.tile([p.tint, int(p.rough * 255)], (len(q), 1))); FI.append(fi[q]); SU.append(np.zeros(len(q), int)); HU.append((pi, V[q], px / size)); base += len(q)
                if l == 0: raster(px, r[t], V[q], N[q], p, ao[pi], c, col, nm, rgh, done, bd, spec, size)
        for p in cards if l == 0 else []:
            h = parts.index(p.host); hv = np.concatenate([a for k, a, _ in HU if k == h]); hu = np.concatenate([b for k, _, b in HU if k == h]); m = len(p.V); VV.append(p.V); NN.append(p.N); UV.append(hu[cKDTree(hv).query(p.root)[1]]); WW.append(p.W); TT.append(p.T + base); TI.append(np.tile([p.tint, int(p.rough * 255)], (m, 1))); FI.append(np.round(128 + p.card[:, 1] * 127).astype(int)); SU.append(np.round(p.card[:, 0] * 255).astype(int)); base += m
        out.append((np.concatenate(VV), np.concatenate(NN), np.concatenate(UV), np.concatenate(WW), np.concatenate(TT), np.concatenate(TI), np.concatenate(FI), np.concatenate(SU)))
    # bleed edges outward
    from scipy.ndimage import distance_transform_edt
    _, (iy, ix) = distance_transform_edt(~done, return_indices=True); col = col[iy, ix]; nm = nm[iy, ix]; rgh = rgh[iy, ix]
    img = lambda a: Image.fromarray((np.clip(a[::-1], 0, 1) * 255 + .5).astype(np.uint8)); img(col).save(f'{OUT}/{name}.jpg', quality=88, subsampling=0); nr = nm.copy(); nr[..., 2] = rgh; img(nr).save(f'{OUT}/{name}_n.jpg', quality=88, subsampling=0)
    J = np.array([bd.J[n] for n in BONES]); L = []
    for V, N, U, W, T, TI, FI, SU in out:
        top4 = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, top4, 1); w = w / w.sum(1, keepdims=True); wi = np.round(w * 255).astype(int); wi[:, 0] += 255 - wi.sum(1); b = lambda a, t: base64.b64encode(np.ascontiguousarray(a, t).tobytes()).decode()
        L.append(dict(n=len(V), t=len(T), p=b(np.round(V * 16000).clip(-32767, 32767), '<i2'), nr=b(np.round(N * 127), 'i1'), uv=b(np.round(U * 65535).clip(0, 65535), '<u2'), j=b(top4, 'u1'), w=b(wi, 'u1'), ti=b(TI, 'u1'), fi=b(FI, 'u1'), su=b(SU, 'u1'), i=b(T, '<u2')))
    json.dump(dict(name=name, joints=np.round(J, 4).tolist(), height=float(bd.top), hand=getattr(bd, 'hand', None), face=getattr(bd, 'facej', None), lods=L), open(f'{OUT}/{name}.json', 'w')); print(f'{name}: tris {len(out[0][4])}/{len(out[1][4])} px/m {ppm:.0f} bake {time.time() - t0:.1f}s', flush=True)

def soft(p, i, w, P, Vm, Rm, dV, dR):
    I3 = np.eye(3) * 2e-7
    S = Rm + np.einsum('nij,nj->ni', (np.einsum('nk,nki,nkj->nij', w, dR, dV) + I3) @ np.linalg.inv(np.einsum('nk,nki,nkj->nij', w, dV, dV) + I3), P - Vm) if p.R is not p.V else P
    return S, (p.W[i] * w[..., None]).sum(1)

def raster(px, T, V, N, p, ao, c, col, nm, rgh, done, bd, spec, size):
    ys, xs, bc, ti = [], [], [], []
    for k, t in enumerate(T):
        a, b, d = px[t]; x0, y0 = np.floor(np.minimum(np.minimum(a, b), d) - 1).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), d) + 1).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, size - 1), min(y1, size - 1); gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); gx = gx.ravel(); gy = gy.ravel(); q = np.stack([gx + .5, gy + .5], 1); D0 = (b - a)[0] * (d - a)[1] - (b - a)[1] * (d - a)[0]
        if abs(D0) < 1e-9: continue
        e = q - a; u = (e[:, 0] * (d - a)[1] - e[:, 1] * (d - a)[0]) / D0; v = ((b - a)[0] * e[:, 1] - (b - a)[1] * e[:, 0]) / D0; tol = 1.1 / np.sqrt(abs(D0) + .01); m = (u > -tol) & (v > -tol) & (u + v < 1 + tol)
        ys.append(gy[m]); xs.append(gx[m]); bc.append(np.stack([1 - u - v, u, v], 1)[m]); ti.append(np.full(m.sum(), k))
    if not ys: return
    ys, xs, bc, ti = np.concatenate(ys), np.concatenate(xs), np.concatenate(bc), np.concatenate(ti); inside = np.minimum(bc.min(1), 0); dep = (V[T].mean(1) @ np.cross(c['U'], c['V']))[ti]; o = np.lexsort((dep, np.round(inside * 50))); ys, xs, bc, ti = ys[o], xs[o], bc[o], ti[o]; id_ = ys * size + xs; _, l = np.unique(id_[::-1], return_index=True); l = len(id_) - 1 - l; ys, xs, bc, ti = ys[l], xs[l], bc[l], ti[l]
    P = (V[T[ti]] * bc[..., None]).sum(1); n = nrm((N[T[ti]] * bc[..., None]).sum(1)); dd, i = cKDTree(p.V).query(P, k=7); w = 1 / (dd + 3e-3) ** 2; w /= w.sum(1, keepdims=True); hN = nrm((p.N[i] * w[..., None]).sum(1)); A = np.maximum((ao[i] * w).sum(1), .62 if p.name in ('collar', 'beard', 'hat') else 0); Vm = (p.V[i] * w[..., None]).sum(1); Rm = (p.R[i] * w[..., None]).sum(1); dV = p.V[i] - Vm[:, None]; dR = p.R[i] - Rm[:, None]; I3 = np.eye(3) * 2e-7
    if getattr(p, 'exact', None) is not None:  # hard surfaces: true normals, wear by distance to the nearest edge, shade traced per pixel
        hN = n; k = 20; h = nrm(nrm(np.random.default_rng(5).normal(size=(len(P), k, 3))) + n[:, None] * 1.02); A = 1 - p.rm.intersects_any(np.repeat(P + n * .00025, k, 0), h.reshape(-1, 3)).reshape(-1, k).mean(1) * .85; W = (p.W[i] * w[..., None]).sum(1); W[:, 0] = np.exp(-(p.exact.query(P)[0] / .0011) ** 1.2); S = P
    else: S, W = soft(p, i, w, P, Vm, Rm, dV, dR)
    cl, h, rg = p.paint(bd, S, hN, W); U = c['U'] - n * (n @ c['U'])[:, None]; Vv = c['V'] - n * (n @ c['V'])[:, None]
    if h is not None:
        e = spec.get('eps', .0012); tu, tv = nrm(U), nrm(Vv); du = (p.paint(bd, S + tu * e, hN, W, True) - h) / e; dv = (p.paint(bd, S + tv * e, hN, W, True) - h) / e; hN = nrm(hN - tu * du[:, None].clip(-1.2, 1.2) - tv * dv[:, None].clip(-1.2, 1.2))
    k = 1 / np.sqrt(np.maximum((U ** 2).sum(1), (Vv ** 2).sum(1)) + 1e-9); M = np.stack([U * k[:, None], Vv * k[:, None], n], 2); tn = np.linalg.solve(M + np.eye(3) * 1e-4, hN[..., None])[..., 0]; tn[:, 2] = np.maximum(tn[:, 2], .25); tn = nrm(tn)
    cav = A[:, None]; col[ys, xs] = np.clip(cl * lerp(1, cav, .75), 0, 1); nm[ys, xs] = tn * .5 + .5; rgh[ys, xs] = (1.0 if p.tint else 0.0) if rg is None else rg; done[ys, xs] = True
