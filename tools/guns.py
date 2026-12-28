"""The three guns of Porto Verano, modelled as mechanisms and baked with wear, engraving and wood grain.
Axes: z towards the muzzle, y up, x to the left of the shooter. The origin sits inside the grip. Millimetres in, metres out.
Run:  python guns.py [pistol smg shotgun shells]"""
import sys, os, json, base64
os.environ.setdefault('OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/guns'))
import numpy as np, bpy, bmesh
import people as PP
from people import Part, bake, nrm, ss, fbm, noise, hexc, lerp
from PIL import Image, ImageDraw, ImageFont
import trimesh
from scipy.spatial import cKDTree
from trimesh.ray.ray_pyembree import RayMeshIntersector
MM = .001

# ---------- shapes ----------
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def make(V, F):
    me = bpy.data.meshes.new('m'); me.from_pydata([tuple(v) for v in V], [], [list(f) for f in F]); me.update(); o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o)
    b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free(); return o
def bev(o, w, seg=2, ang=32):
    m = o.modifiers.new('b', 'BEVEL'); m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = np.radians(ang); m.miter_outer = 'MITER_ARC'; return o
def cut(o, *cs):
    for c in cs: m = o.modifiers.new('c', 'BOOLEAN'); m.object = c; m.operation = 'DIFFERENCE'; m.solver = 'EXACT'; c.hide_render = True
    return o
def got(*os_):
    """Triangles, with normals led by the big flat faces so that only the bevels look round."""
    dg = bpy.context.evaluated_depsgraph_get(); V, T, N, n = [], [], [], 0
    for o in os_:
        e = o.evaluated_get(dg); me = e.to_mesh(); b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=.004); b.normal_update(); b.verts.index_update(); q = np.zeros((len(b.verts), 3))
        for f in b.faces:
            fn, a = np.array(f.normal), f.calc_area() ** 1.5 + 1e-6
            for v in f.verts: q[v.index] += fn * a
        bmesh.ops.triangulate(b, faces=b.faces); V.append(np.array([v.co[:] for v in b.verts])); T.append(np.array([[v.index for v in f.verts] for f in b.faces]) + n); N.append(nrm(q)); n += len(V[-1]); b.free(); e.to_mesh_clear()
    return np.concatenate(V) * MM, np.concatenate(T), np.concatenate(N)
def plate(pts, x0, x1, w=1.0, seg=2):
    """A side profile [(z, y), ...] given a thickness."""
    n = len(pts); V = [(x0, y, z) for z, y in pts] + [(x1, y, z) for z, y in pts]; F = [list(range(n)), list(range(2 * n - 1, n - 1, -1))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]; o = make(V, F); return bev(o, w, seg) if w else o
def loft(rings, caps=True):
    n = len(rings[0]); V = [p for r in rings for p in r]; F = [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(len(rings) - 1) for i in range(n)]
    if caps: F += [list(range(n)), list(range((len(rings) - 1) * n, len(rings) * n))]
    return make(V, F)
def turn(prof, n=24, c=(0, 0), axis='z'):
    """Turned shape along z: prof [(z, r), ...]."""
    R = []
    for z, r in prof: a = np.linspace(0, 2 * np.pi, n, endpoint=False); q = np.stack([c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, np.full(n, float(z))], 1); R.append(q if axis == 'z' else q[:, [2, 1, 0]] if axis == 'x' else q[:, [0, 2, 1]])
    return loft(R)
def curve(P, m=8):
    P = np.array(P, float); Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]); out = []
    for i in range(1, len(Q) - 2):
        for t in np.linspace(0, 1, m, endpoint=False): a, b, c, d = Q[i - 1:i + 3]; out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [P[-1]])
def sweep(path, w, h, n=10, power=2.6):
    """A rounded bar along a path in the side plane [(z, y)] or in space [(x, y, z)]."""
    P = np.array(path, float); P = np.stack([np.zeros(len(P)), P[:, 1], P[:, 0]], 1) if P.shape[1] == 2 else P; R = []
    for i in range(len(P)):
        t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; t /= np.linalg.norm(t); s = np.array([1., 0, 0]) if abs(t[0]) < .8 else np.array([0, 1., 0]); s = s - t * (s @ t); s /= np.linalg.norm(s); u = np.cross(t, s); a = np.linspace(0, 2 * np.pi, n, endpoint=False); c, d = np.cos(a), np.sin(a); R.append(P[i] + np.outer(np.sign(c) * np.abs(c) ** (2 / power) * w / 2, s) + np.outer(np.sign(d) * np.abs(d) ** (2 / power) * h / 2, u))
    return loft(R)
def boxy(x0, y0, z0, x1, y1, z1, w=.6, seg=2): return plate([(z0, y0), (z1, y0), (z1, y1), (z0, y1)], x0, x1, w, seg)

# ---------- finishes ----------
def finish(cf, hf=None, rf=None, metal=False):
    def f(bd, P, N, W, honly=False):
        if honly: return hf(P, N, W)
        r = np.clip(rf(P, N, W) if rf else np.full(len(P), .5), .02, .98); return np.clip(cf(P, N, W), 0, 1), (hf(P, N, W) if hf else None), r * .44 if metal else .56 + r * .44
    return f
def mix(a, b, m): return a + (np.asarray(b) - a) * np.asarray(m)[:, None]
def solid(c, P): return np.tile(hexc(c), (len(P), 1))
def worn(P, W, k=1.0): return ss(.42, .95, W[:, 0] * k + (fbm(P * 330, 3) - .5) * .9) * .8
def steel(base='#50555c', bare='#a9adb1', rough=.36, h=None, k=1.0, grime=.25, over=None):
    def cf(P, N, W): c = solid(base, P) * (1 + (fbm(P * 420, 3) - .5) * .20)[:, None]; c = mix(c, hexc(bare), worn(P, W, k)); c = mix(c, c * .7, grime * ss(.5, .8, fbm(P * 90 + 5, 3))); return over(P, N, W, c) if over else c
    return finish(cf, h, lambda P, N, W: rough + (fbm(P * 120, 3) - .5) * .14 - worn(P, W, k) * .10, True)
def walnut(a='#4a2a19', b='#8b5631', h=None, rough=.38, ax=2, over=None):
    def g(P): Q = P.copy(); Q[:, ax] *= .10; w = fbm(Q * 170 + 3, 4); return Q, w
    def cf(P, N, W): Q, w = g(P); r = .5 + .5 * np.sin((w * 9 + Q[:, 0] * 160 + Q[:, 1] * 90) * 2.4); c = mix(solid(a, P), hexc(b), r * .75 + .15); c = mix(c, hexc('#26140c'), ss(.60, .78, fbm(Q * np.array([420, 420, 420]) + 9, 3)) * .65); c = mix(c, c * 1.35, worn(P, W) * .35); return over(P, N, W, c) if over else c
    return finish(cf, h or (lambda P, N, W: -ss(.62, .75, noise(g(P)[0] * 900)) * .00006), lambda P, N, W: rough + (fbm(P * 150, 2) - .5) * .2)
def plain(c, rough=.5, metal=False, h=None, amt=.12): return finish(lambda P, N, W: solid(c, P) * (1 + (fbm(P * 300, 3) - .5) * amt * 2)[:, None], h, lambda P, N, W: np.full(len(P), rough), metal)
def checker(P, u, v, pitch=.0013, depth=.00034):
    a, b = (u + v) / pitch, (u - v) / pitch; t = lambda q: np.abs(np.mod(q, 1) - .5) * 2; return np.minimum(t(a), t(b)) * depth
def poly(u, v, pts, soft=.0006):
    """Signed distance to a convex outline: positive inside."""
    d = np.full(len(u), 1e9); n = len(pts); c = np.mean(pts, 0)
    for i in range(n): a, b = np.array(pts[i], float) * MM, np.array(pts[(i + 1) % n], float) * MM; e = b - a; m = np.array([-e[1], e[0]]) / np.linalg.norm(e); m = m * np.sign((c * MM - a) @ m); d = np.minimum(d, (u - a[0]) * m[0] + (v - a[1]) * m[1])
    return d
def lettering(lines, px=64):
    f = ImageFont.load_default(px); w = max(int(f.getlength(t)) for t in lines) + 8; im = Image.new('L', (w, int(px * 1.25) * len(lines) + 8)); d = ImageDraw.Draw(im)
    for i, t in enumerate(lines): d.text((4, 2 + i * px * 1.25), t, fill=255, font=f)
    return np.asarray(im).astype(float) / 255
def stamp(P, N, img, z0, y0, h, side=1):
    """Text pressed into one side: 1 where the metal is cut. Reads left to right for whoever looks at that side."""
    H, W_ = img.shape; s = h / H; u = (z0 * MM - P[:, 2] if side > 0 else P[:, 2] - z0 * MM) / (s * MM); v = (y0 * MM - P[:, 1]) / (s * MM); ok = (u >= 0) & (u < W_ - 1) & (v >= 0) & (v < H - 1) & (N[:, 0] * side > .6); r = np.zeros(len(P)); r[ok] = img[v[ok].astype(int), u[ok].astype(int)]; return r

class Kit:
    def __init__(s): s.parts = []
    def add(s, pid, objs, paint, dens=1.0, t1=None, rough=.4):
        V, T, N = got(*(objs if isinstance(objs, (list, tuple)) else [objs])); p = Part('gun', V, T, np.zeros((len(V), 2)), 10 ** 7, 0, frames='head6', dens=dens, tint=pid, paint=paint, rough=rough); p.N = N
        m = trimesh.Trimesh(V, T, process=False); a = m.face_adjacency_angles > np.radians(17); a &= m.face_adjacency_convex; e = V[m.face_adjacency_edges[a]]; Q = [np.full((1, 3), 9.)]
        if len(e): L = np.linalg.norm(e[:, 1] - e[:, 0], axis=1); Q += [e[:, 0] + (e[:, 1] - e[:, 0]) * t for t in np.linspace(0, 1, 5)] + [e[L > .003][:, 0] + (e[L > .003][:, 1] - e[L > .003][:, 0]) * t for t in np.linspace(0, 1, 120)]
        p.exact = cKDTree(np.concatenate(Q)); p.area = m.area; p.t1 = t1; s.parts.append(p); return p
class Stub:
    J = {n: np.zeros(3) for n in PP.BONES}; top = 1.; hand = None
def export(name, kit, names, size=1024, far=420, eps=.00022):
    A = sum(p.area for p in kit.parts); o = np.cumsum([0] + [len(p.V) for p in kit.parts]); rm = RayMeshIntersector(trimesh.Trimesh(np.concatenate([p.V for p in kit.parts]), np.concatenate([p.T + k for p, k in zip(kit.parts, o)]), process=False))
    for p in kit.parts: p.rm = rm
    for p in kit.parts: p.t1 = p.t1 if p.t1 is not None else max(8, int(far * p.area / A))
    bake(name, Stub(), kit.parts, size, dict(detail=1.0, eps=eps)); f = f"{os.environ['OUT']}/{name}.json"; j = json.load(open(f)); L = []
    for l in j['lods']: ti = np.frombuffer(base64.b64decode(l['ti']), np.uint8).reshape(-1, 2); L.append(dict(n=l['n'], t=l['t'], p=l['p'], nr=l['nr'], uv=l['uv'], id=base64.b64encode(ti[:, 0].tobytes()).decode(), i=l['i']))
    json.dump(dict(name=name, parts=names, lods=L), open(f, 'w')); print(name, 'tris', [l['t'] for l in L], 'bytes', os.path.getsize(f), flush=True)

BLUE = dict(base='#4a4f57', bare='#aeb1b4')
# ---------- the service pistol ----------
def pistol():
    fresh(); K = Kit(); tilt = lambda y: -.325 * y  # the grip rakes back
    frame = plate([(116, 51), (116, 41), (100, 38), (66, 36), (60, 33), (30, 31), (23, 24), (21, 14), (-3, -60), (-7, -64), (-46, -57), (-50, -52), (-33, -8), (-29, 8), (-31, 20), (-40, 30), (-53, 38), (-54, 43), (-47, 51)], -10, 10, 1.4, 3); cut(frame, boxy(-4.5, 28, 26, 4.5, 60, 60, 0)); guard = sweep(curve([(65, 38), (66, 26), (61, 13), (48, 6), (33, 6), (22, 13)], 6), 9, 3.6, 10)
    lan = sweep(curve([(-47, -50), (-55, -54), (-55, -62), (-46, -62)], 5), 3.4, 3.4, 8); txt = lettering(['OFFICINE BELLOMARE', 'PORTO VERANO  MOD.57']); num = lettering(['P 04417'])
    K.add(0, [frame, guard, lan], steel(**BLUE, rough=.40, h=lambda P, N, W: -1. * (stamp(P, N, num, 44, 47.5, 4.2) + stamp(P, N, num, -40, 47.5, 4.2, -1)) * .00016 + ((np.abs(P[:, 0]) < .0075) & (P[:, 2] - tilt(P[:, 1]) > .004) & (P[:, 1] < .010)) * np.abs(np.mod(P[:, 1] / .0021, 1) - .5) * .0006))
    # slide: open on top so the barrel shows, with a round rear and a front band
    sl = plate([(-47, 52), (129, 52), (131, 56), (131, 64), (127, 71), (104, 71), (99, 65), (14, 65), (8, 72), (4, 75), (-41, 75), (-47, 69)], -13, 13, 2.2, 3); cut(sl, turn([(6, 9.4), (102, 9.4)], 28, (0, 62)), turn([(90, 7.9), (140, 7.9)], 28, (0, 62)), plate([(30, 58), (10, 58), (10, 80), (30, 80)], -16, -4, 0))
    ser = lambda P, N, W: -1. * ((P[:, 2] < -.017) & (P[:, 2] > -.043) & (np.abs(N[:, 0]) > .5) & (P[:, 1] < .0695)) * (np.abs(np.mod(P[:, 2] / .0024 + P[:, 1] * 70, 1) - .5) * 2) * .00085 - stamp(P, N, txt, 98, 63.2, 7.6) * .00018
    fs = plate([(112, 70), (127, 70), (125, 77), (116, 76)], -1.6, 1.6, .5); rs = cut(boxy(-7, 74, -38, 7, 80.5, -28, .8), boxy(-1.7, 77, -40, 1.7, 84, -26, 0)); ext = boxy(-14.1, 60, 6, -12, 64.5, 34, .5)
    K.add(1, [sl, fs, rs, ext], steel(**BLUE, rough=.32, h=ser))
    bar = cut(turn([(-4, 9), (24, 9), (27, 7.3), (147, 7.3), (149, 6.4), (149.5, 5)], 28, (0, 62)), turn([(110, 4.7), (160, 4.7)], 20, (0, 62))); K.add(0, bar, steel('#6d7278', '#c9ccce', .24, k=.7)); K.add(0, turn([(112, 4.6), (113, 4.6)], 16, (0, 62)), plain('#050506', .9))
    tr = plate([tuple(p) for p in np.concatenate([curve([(40, 37), (43, 28), (41, 19), (37, 12)], 5), curve([(34, 13), (37, 20), (38, 28), (33, 37)], 5)])], -3.6, 3.6, .8); K.add(4, tr, steel(**BLUE, rough=.3))
    ham = turn([(-3.4, 4.0), (-3.4, 7.4), (-2.4, 8.2), (2.4, 8.2), (3.4, 7.4), (3.4, 4.0), (-3.4, 4.0)], 22, (0, 0)); 
    for v in ham.data.vertices: x, y, z = v.co; v.co = (z, y + 66, x - 57)
    K.add(3, [ham, plate([(-52, 61), (-45, 46), (-38, 46), (-46, 65)], -3.2, 3.2, .7)], steel(**BLUE, rough=.34))
    gp = [(17, 12), (-5, -55), (-9, -58), (-42, -52), (-45, -48), (-29, -6), (-25, 9), (-22, 14), (8, 17)]
    def chk(P, N, W): d = poly(P[:, 2], P[:, 1], [(11, 6), (-9, -51), (-40, -46), (-22, 6)]); r = np.hypot(P[:, 2] + .0148, P[:, 1] + .0225); return np.where((d > .0012) & (np.abs(N[:, 0]) > .5) & (r > .0078), checker(P, P[:, 2], P[:, 1]), 0) - 1. * (np.abs(d - .0006) < .0005) * .0002
    K.add(0, [plate(gp, 9.5, 16.6, 3.4, 4), plate(gp, -16.6, -9.5, 3.4, 4)], walnut(h=chk, ax=1, over=lambda P, N, W, c: mix(c, c * .62, (checker(P, P[:, 2], P[:, 1]) < .00009) * (poly(P[:, 2], P[:, 1], [(11, 6), (-9, -51), (-40, -46), (-22, 6)]) > .0012) * (np.hypot(P[:, 2] + .0148, P[:, 1] + .0225) > .0078) * .8)))
    K.add(0, [turn([(16.0, 0.1), (16.0, 6.6), (17.0, 6.2), (17.2, 0.1)], 20, (-14.8, -22.5), 'x'), turn([(-17.2, .1), (-17.0, 6.2), (-16.0, 6.6), (-16.0, .1)], 20, (-14.8, -22.5), 'x')], steel('#a48b52', '#d9c48a', .3, h=lambda P, N, W: -np.abs(np.sin(np.arctan2(P[:, 1] + .0225, P[:, 2] + .0148) * 8)) * .0002 * (np.hypot(P[:, 2] + .0148, P[:, 1] + .0225) > .003)))
    ctl = [plate([(-10, 46), (24, 47), (31, 51), (30, 54), (20, 52), (-10, 51)], 10, 12.6, .6), turn([(9.8, 3.6), (12.8, 3.6), (13.2, 2.8)], 16, (24, 22), 'x'), plate([(-30, 40), (-20, 41), (-18, 45), (-22, 49), (-31, 46)], 10, 13.2, .7), turn([(-12.4, 2.9), (-9.6, 2.9)], 14, (34, 44), 'x')]; K.add(0, ctl, steel(**BLUE, rough=.3))
    # magazine, drawn in place: it leaves along the rake of the grip
    ax = np.array([0, -1, 0.325]) * -1; body = plate([(9, 26), (15, 20), (-8.5, -60), (-40, -53), (-19, 18), (-14, 26)], -7.8, 7.8, 1.2); K.add(2, body, steel('#5b6067', '#b9bcbe', .34, h=lambda P, N, W: -1. * ((np.abs(N[:, 0]) > .5) & (np.hypot(np.mod(P[:, 1] + .004, .013) - .0065, P[:, 2] + .325 * P[:, 1] + .012) < .0022)) * .0006))
    K.add(2, plate([(-5, -61), (-1, -66), (0, -71), (-4, -73), (-47, -64), (-46, -58), (-42, -53), (-8, -60)], -11, 11, 1.4, 3), steel(**BLUE, rough=.42)); rnd = turn([(-13, 4.4), (-12, 4.9), (6, 4.9), (6.5, 4.5), (11, 4.0), (14.5, 2.2), (15.6, .2)], 14, (0, 29)); K.add(2, rnd, finish(lambda P, N, W: np.where((P[:, 2] > .006)[:, None], hexc('#a9643f'), hexc('#b8924a')), None, lambda P, N, W: np.full(len(P), .28), True))
    export('pistol', K, ['frame', 'slide', 'mag', 'hammer', 'trigger'])

# ---------- the machine pistol ----------
def smg():
    fresh(); K = Kit(); A = (0, 58); txt = lettering(['OFFICINE BELLOMARE  PORTO VERANO', 'CAL.9  MOD.61  N.2290'])
    rec = turn([(-74, 13), (-72, 17.5), (-68, 19), (196, 19), (198, 18)], 32, A); cut(rec, plate([(92, 60), (132, 60), (132, 74), (92, 74)], -30, -9, 0), plate([(56, 60.6), (168, 60.6), (168, 66), (56, 66)], 9, 30, 0)); ribs = lambda P, N, W: -1. * ((P[:, 2] > -.060) & (P[:, 2] < .040)) * ss(.35, .6, np.abs(np.mod(P[:, 2] / .0125, 1) - .5) * 2) * .0011 * (np.abs(P[:, 0]) > .006) - stamp(P, N, txt, 168, 54, 8.5) * .00018
    low = plate([(-46, 42), (176, 42), (180, 36), (180, 20), (174, 14), (126, 13), (124, -8), (86, -8), (84, 13), (-34, 15), (-47, 24)], -15, 15, 2, 3); cut(low, boxy(-5, 0, 28, 5, 24, 52, 0)); nut = turn([(197, 17), (199, 21), (219, 21), (222, 18), (223, 10)], 32, A); brl = cut(turn([(220, 9.2), (236, 9.2), (238, 8), (318, 8), (320, 9.6), (330, 9.6), (331, 8.6), (331.5, 5)], 24, A), turn([(296, 4.7), (340, 4.7)], 18, A))
    K.add(0, [rec, low], steel(**BLUE, rough=.42, h=ribs)); K.add(0, [nut, brl], steel('#5a5f66', '#b9bcbf', .33, h=lambda P, N, W: -1. * ((P[:, 2] > .200) & (P[:, 2] < .2185)) * np.abs(np.sin(np.arctan2(P[:, 1] - .058, P[:, 0]) * 14)) * .0008)); K.add(0, turn([(298, 4.6), (299, 4.6)], 14, A), plain('#050506', .9)); K.add(0, turn([(60, 14.5), (92, 14.5), (92, 16), (134, 16), (134, 14.5), (165, 14.5)], 24, A), steel('#7a7f85', '#c4c7c9', .26))
    fs = [plate([(306, 64), (320, 64), (316, 88), (310, 88)], -1.5, 1.5, .4), plate([(302, 62), (324, 62), (322, 92), (312, 95), (304, 90)], 6.2, 8.4, .6), plate([(302, 62), (324, 62), (322, 92), (312, 95), (304, 90)], -8.4, -6.2, .6), boxy(-8.4, 62, 303, 8.4, 68, 323, 1)]; rs = cut(boxy(-8, 75, -44, 8, 88, -32, 1), boxy(-1.8, 82, -50, 1.8, 94, -20, 0)); K.add(0, fs + [rs], steel(**BLUE, rough=.38))
    guard = sweep(curve([(80, 14), (81, 4), (74, -9), (58, -14), (38, -13), (24, -5)], 6), 9, 3.4, 10); K.add(0, guard, steel(**BLUE, rough=.36)); K.add(3, plate([tuple(p) for p in np.concatenate([curve([(48, 20), (51, 10), (48, 0), (43, -7)], 5), curve([(40, -6), (44, 1), (46, 10), (40, 20)], 5)])], -3.8, 3.8, .8), steel(**BLUE, rough=.3))
    def ringed(z0, y0, y1, lean, w, d, n=11, bump=0):
        R = []
        for i in range(n):
            t = i / (n - 1); y = lerp(y0, y1, t); c = z0 + lean * t; k = 1 - .10 * np.sin(t * np.pi) + (.10 if i in (0, n - 1) else 0) - (.12 if i in (0, n - 1) else 0) + bump * np.cos(t * np.pi * 2 * 3.2); a = np.linspace(0, 2 * np.pi, 22, endpoint=False); q = lambda v: np.sign(v) * np.abs(v) ** .78; R.append(np.stack([q(np.cos(a)) * w / 2 * (1 - .05 * (i in (0, n - 1))), np.full(22, y), c + q(np.sin(a)) * d / 2 * k], 1))
        return loft(R)
    grip = lambda zc, l: (lambda P, N, W: np.where((P[:, 1] < .004) & (P[:, 1] > -.056) & (np.abs(N[:, 0]) > .55), checker(P, P[:, 2] - l * P[:, 1], P[:, 1], .0015, .0004), 0)); dk = lambda l: (lambda P, N, W, c: mix(c, c * .6, (checker(P, P[:, 2] - l * P[:, 1], P[:, 1], .0015, .0004) < .0001) * (P[:, 1] < .004) * (P[:, 1] > -.056) * (np.abs(N[:, 0]) > .55) * .8))
    K.add(0, ringed(4, 18, -66, -17, 30, 44), walnut(h=grip(0, .2), ax=1, over=dk(.2))); K.add(0, ringed(156, 16, -62, -6, 30, 34, 23, .045), walnut(ax=1)); K.add(0, [turn([(-70.5, 9), (-66, 13), (-64.5, 13)], 20, (0, -13), 'y'), turn([(-66, 8), (-62.5, 12), (-61, 12)], 20, (0, 150), 'y')], steel(**BLUE, rough=.35))
    # folding stock: one bent rod and a shoulder plate
    sp = lambda x: curve([(x, 58, -70), (x, 57, -110), (x, 50, -210), (x, 45, -262)], 6); K.add(0, [sweep(sp(13), 8, 8, 10, 2), sweep(sp(-13), 8, 8, 10, 2), turn([(-16, 7.5), (16, 7.5)], 16, (-76, 58), 'x'), turn([(-17, 6), (17, 6)], 14, (-160, 53.5), 'x')], steel('#565b62', '#b5b8ba', .36)); K.add(0, plate([(-262, 62), (-258, 66), (-266, 70), (-274, 40), (-274, -10), (-268, -44), (-259, -46), (-263, -20), (-265, 20)], -17, 17, 2.4, 3), steel(**BLUE, rough=.45, h=lambda P, N, W: -1. * (N[:, 2] < -.4) * np.abs(np.mod(P[:, 1] / .005, 1) - .5) * .0012))
    ctl = [turn([(14.5, 4.2), (19, 4.2), (20, 3)], 16, (24, 26), 'x'), turn([(-19, 4.2), (-14.5, 4.2)], 16, (24, 26), 'x'), plate([(80, -8), (74, -20), (77, -23), (86, -14), (86, -6)], -6, 6, .8)]; K.add(0, ctl, steel(**BLUE, rough=.3)); K.add(1, [turn([(12, 4.6), (24, 4.6), (25, 6.6), (39, 7.2), (41, 5.5)], 18, (150, 63.3), 'x')], steel('#6a6f75', '#c5c8ca', .28))
    body = plate([(88, 12), (121, 12), (121, -150), (88, -150)], -10.6, 10.6, 1.6, 2); K.add(2, body, steel('#535860', '#b4b7ba', .36, h=lambda P, N, W: -1. * (np.abs(N[:, 0]) > .6) * (ss(.0014, .0006, np.abs(P[:, 2] - .098)) + ss(.0014, .0006, np.abs(P[:, 2] - .111))) * .0006 - ((np.abs(N[:, 2]) > .6) & (np.hypot(P[:, 0], np.mod(P[:, 1], .018) - .009) < .0021)) * .0007)); K.add(2, plate([(84, -148), (125, -148), (126, -154), (120, -158), (88, -158), (83, -154)], -12.6, 12.6, 1.4, 2), steel(**BLUE, rough=.42)); K.add(2, turn([(92, 4.4), (93, 4.9), (110, 4.9), (110.6, 4.5), (116, 4.0), (119.5, 2.2), (120.6, .2)], 14, (0, 16)), finish(lambda P, N, W: np.where((P[:, 2] > .110)[:, None], hexc('#a9643f'), hexc('#b8924a')), None, lambda P, N, W: np.full(len(P), .28), True))
    export('smg', K, ['body', 'bolt', 'mag', 'trigger'], far=520)

# ---------- the doppietta ----------
def scroll(P, N, W, a, b):
    """Leafy engraving inside a border: contour lines of a noise field."""
    q = np.stack([P[:, 2], P[:, 1], P[:, 0] * .5], 1); f = fbm(q * 105 + 3, 2); g = np.abs(np.sin(f * 46)); return ss(.34, .10, g) * (a < 1) * b
def shotgun():
    fresh(); K = Kit(); Y = 46; e = 11.4
    # stock: ellipses along a dropping line, slim at the wrist
    S = [(40, 31, 34, 40), (30, 30, 34, 40), (14, 26.5, 32, 37), (-6, 19, 31, 34.5), (-30, 9.5, 31, 34), (-55, 1, 32, 37), (-85, -7, 34, 46), (-125, -16, 37, 60), (-180, -27, 40, 78), (-240, -38, 42, 95), (-300, -48.5, 43, 109), (-338, -55, 43, 116), (-346, -56.5, 42, 114)]; R = []
    for z, y, w, h in S: a = np.linspace(0, 2 * np.pi, 30, endpoint=False); c, s = np.cos(a), np.sin(a); p = 2.25; q = lambda v: np.sign(v) * np.abs(v) ** (2 / p); up = 1 - .16 * ss(-60, -140, z) * (s > 0) * np.abs(s); R.append(np.stack([q(c) * w / 2 * np.where(s > 0, 1 - .30 * s * ss(-70, -150, z), 1), y + q(s) * h / 2, np.full(30, float(z)) + (y + q(s) * h / 2) * .10 * ss(-200, -340, z)], 1))
    def wchk(P, N, W): m = (P[:, 2] < .010) & (P[:, 2] > -.066) & (np.abs(N[:, 0]) > .45); u = P[:, 2] * .9; d = np.abs(P[:, 1] - np.interp(P[:, 2], [-.085, -.03, .014], [-.007, .0095, .0265])); return np.where(m & (d < .0128), checker(P, u, P[:, 1], .0015, .00036), 0) - 1. * (m & (np.abs(d - .0134) < .0005)) * .0002
    wdk = lambda P, N, W, c: mix(c, c * .60, ((wchk(P, N, W) < .00009) & (wchk(P, N, W) >= 0) & (P[:, 2] < .010) & (P[:, 2] > -.066) & (np.abs(N[:, 0]) > .45) & (np.abs(P[:, 1] - np.interp(P[:, 2], [-.085, -.03, .014], [-.007, .0095, .0265])) < .0128)) * .8)
    st = loft(R); K.add(0, st, walnut('#4a2614', '#94592f', h=wchk, over=wdk, rough=.32), dens=.62); V = R[-1].copy(); B1 = V.copy(); B1[:, 2] -= 3; B2 = V.copy(); B2[:, 2] -= 12; B2[:, :2] = (B2[:, :2] - [0, -56]) * .97 + [0, -56]; K.add(0, loft([V, B1, B2]), plain('#2b1512', .75, h=lambda P, N, W: -1. * (np.abs(np.mod(P[:, 1] / .006, 1) - .5) < .12) * .0005), dens=.5)
    act = plate([(38, 14), (34, 26), (33, 44), (40, 54), (52, 59), (92, 60), (95, 58), (95, 25), (137, 25), (140, 20), (137, 12), (128, 9), (46, 9)], -23, 23, 3, 3); fence = [turn([(72, 6), (78, 13), (88, 15.5), (95, 15.5)], 22, (e, Y)), turn([(72, 6), (78, 13), (88, 15.5), (95, 15.5)], 22, (-e, Y))]; sig = lettering(['BELLOMARE'])
    def eng(P, N, W): s = np.abs(N[:, 0]) > .6; d = poly(P[:, 2], P[:, 1], [(43, 14), (39, 44), (52, 54), (90, 54), (90, 14)]); f = scroll(P, N, W, (~s).astype(float), (d > .0022)) * (1 - ss(.2, .6, stamp(P, N, np.ones((4, 20)), 82, 35, 8) + stamp(P, N, np.ones((4, 20)), 46, 35, 8, -1))); return -(f * .00022 + (s & (np.abs(d - .0014) < .0003)) * .0002 + (stamp(P, N, sig, 82, 34.5, 7) + stamp(P, N, sig, 47, 34.5, 7, -1)) * .0002)
    K.add(0, [act] + fence, steel('#a9a89f', '#d6d5cd', .30, h=eng, grime=.1, over=lambda P, N, W, c: mix(c, hexc('#3b3a36'), np.clip(-eng(P, N, W) / .0002, 0, 1) * .75)), dens=1.5)
    K.add(0, [sweep(curve([(52, 10), (56, -4), (48, -17), (30, -20), (12, -15), (0, -8)], 6), 10, 3.2, 10), plate([(3, -5), (-3, -7), (-42, -14), (-43, -10), (-4, -2)], -5, 5, .8)], steel(**BLUE, rough=.34)); tg = lambda z: plate([tuple(p) for p in np.concatenate([curve([(z, 10), (z + 3, 2), (z + 1, -6), (z - 3, -12)], 5), curve([(z - 5, -11), (z - 2, -5), (z - 1, 2), (z - 6, 10)], 5)])], -2.8, 2.8, .7); K.add(5, [tg(44), tg(28)], steel('#9d9a90', '#d0cec5', .26))
    # exposed hammers, one either side, and the top lever
    hm = lambda x: plate([tuple(p) for p in np.concatenate([curve([(52, 30), (47, 44), (42, 56), (36, 66), (30, 72)], 5), curve([(35, 76), (44, 71), (53, 63), (64, 60), (70, 58)], 5), curve([(70, 52), (62, 48), (62, 38), (62, 30)], 5)])], x - 3.6, x + 3.6, 1.1, 2); K.add(3, [hm(25), hm(-25), turn([(-30, 5), (-20, 5)], 16, (57, 34), 'x'), turn([(20, 5), (30, 5)], 16, (57, 34), 'x')], steel('#8d8b83', '#cfcdc5', .30)); K.add(4, plate([(66, 60), (66, 64), (40, 62), (22, 55), (14, 49), (17, 46), (26, 51), (42, 57)], -3.6, 3.6, .9), steel(**BLUE, rough=.3))
    # barrels: two tubes, ribs, lump, fore-end; everything here swings on the hinge pin
    tb = lambda x: cut(turn([(95.6, 14.6), (150, 14.0), (230, 12.2), (420, 10.9), (740, 10.4), (753, 10.6), (754.5, 9.6)], 26, (x, Y)), turn([(90, 10.4), (158, 10.4), (164, 9.3), (170, 9.3)], 22, (x, Y)), turn([(700, 9.2), (770, 9.2)], 22, (x, Y))); T = [tb(e), tb(-e)]; K.add(1, T, steel('#3f444c', '#a5a9ad', .22, k=.8), dens=.8); K.add(1, [plate([(97, Y + 12), (230, Y + 9), (752, Y + 6.5), (752, Y + 9.4), (230, Y + 12.6), (97, Y + 15.5)], -4, 4, .6), plate([(140, Y - 12), (752, Y - 9), (752, Y - 5), (140, Y - 5)], -3, 3, .5)], steel('#3f444c', '#a5a9ad', .34, h=lambda P, N, W: -1. * (N[:, 1] > .7) * np.abs(np.mod(P[:, 2] / .0018, 1) - .5) * .0004), dens=.6)
    K.add(1, [turn([(690, 9.1), (691, 9.1)], 16, (e, Y)), turn([(690, 9.1), (691, 9.1)], 16, (-e, Y)), turn([(169, 9.2), (170, 9.2)], 16, (e, Y)), turn([(169, 9.2), (170, 9.2)], 16, (-e, Y))], plain('#050506', .9), dens=.3); K.add(1, turn([(744, .2), (744, 1.8), (746, 2.4), (749, 1.8), (750, .2)], 12, (0, Y + 11)), plain('#c9a24a', .25, True), dens=1); K.add(1, plate([(97, 34), (134, 34), (134, 26), (122, 25), (112, 12), (104, 12), (97, 26)], -8, 8, 1), steel('#8f9297', '#c8cacc', .3))
    F = []
    for z, w, h in [(143, 34, 22), (150, 38, 27), (180, 40, 30), (240, 40, 29), (300, 37, 26), (336, 32, 20), (350, 22, 11)]: a = np.linspace(0, 2 * np.pi, 26, endpoint=False); c, s = np.cos(a), np.sin(a); F.append(np.stack([np.sign(c) * np.abs(c) ** .8 * w / 2, Y - 12 + np.where(s > 0, s * 9, s * h), np.full(26, float(z))], 1))
    fchk = lambda P, N, W: np.where((P[:, 2] > .172) & (P[:, 2] < .318) & (N[:, 1] < .5) & (P[:, 1] < .031), checker(P, P[:, 2], np.arctan2(P[:, 0], .034 - P[:, 1]) * .017, .0015, .00034), 0); K.add(1, loft(F), walnut('#4a2614', '#94592f', h=fchk, over=lambda P, N, W, c: mix(c, c * .62, (fchk(P, N, W) < .00009) * (P[:, 2] > .172) * (P[:, 2] < .318) * (N[:, 1] < .5) * (P[:, 1] < .031) * .8), rough=.32), dens=.9); K.add(1, turn([(-20.4, 3.4), (20.4, 3.4)], 14, (196, 31), 'x'), steel(**BLUE, rough=.3))
    sh = lambda x: turn([(96, .2), (96, 11.2), (97.6, 11.4), (98, 10.2), (112, 10.2), (113, 9.9), (157, 9.8), (158, 8.6), (157, .2)], 20, (x, Y)); K.add(2, [sh(e), sh(-e)], finish(lambda P, N, W: np.where((P[:, 2] < .1125)[:, None], hexc('#bd9950'), hexc('#8f2a20')) * (1 + (fbm(P * 400, 2) - .5) * .2)[:, None], lambda P, N, W: -1. * (P[:, 2] > .114) * np.abs(np.sin(np.arctan2(P[:, 1] - .046, np.abs(P[:, 0]) - .0114) * 12)) * .0002, None), dens=.8)
    export('shotgun', K, ['stock', 'barrels', 'shells', 'hammers', 'lever', 'triggers'], far=560)

# ---------- things that fall on the ground ----------
def shells():
    fresh(); K = Kit(); br = lambda c='#c09a4e': plain(c, .26, True); K.add(0, cut(turn([(-9.5, .2), (-9.5, 4.9), (-8.6, 4.9), (-8.2, 4.1), (-7.4, 4.9), (9.5, 4.8), (9.5, 4.3)], 16), turn([(-6, 4.2), (12, 4.2)], 14)), br(), t1=24)
    K.add(1, cut(turn([(-30, .2), (-30, 11.2), (-28.4, 11.4), (-28, 10.2), (-14, 10.2), (-13, 9.9), (33, 9.8), (33.5, 9.2)], 18), turn([(-12, 9.2), (40, 9.2)], 16)), finish(lambda P, N, W: np.where((P[:, 2] < -.0135)[:, None], hexc('#bd9950'), hexc('#8f2a20')) * (1 + (fbm(P * 400, 2) - .5) * .25)[:, None], None, lambda P, N, W: np.full(len(P), .42)), t1=30); export('shells', K, ['case', 'hull'], size=256, eps=.0004)

if __name__ == '__main__':
    os.makedirs(os.environ['OUT'], exist_ok=True)
    for n in sys.argv[1:] or ['pistol', 'smg', 'shotgun', 'shells']: globals()[n]()
