"""Shared helpers: load the CC0 MakeHuman base mesh, morph it, and read its rig."""
import json, os, sys
import numpy as np

SRC = os.environ.get('MH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/makehuman/data'))

class Base:
    def __init__(s):
        V, VT, F, FT, G = [], [], [], [], []
        g = None; names = {}
        for ln in open(f'{SRC}/3dobjs/base.obj'):
            if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
            elif ln.startswith('vt '): VT.append([float(x) for x in ln.split()[1:3]])
            elif ln.startswith('g '): g = names.setdefault(ln.split()[1], len(names))
            elif ln.startswith('f '):
                p = [t.split('/') for t in ln.split()[1:]]
                a = [int(t[0]) - 1 for t in p]; b = [int(t[1]) - 1 if len(t) > 1 and t[1] else 0 for t in p]
                if len(a) == 3: a.append(a[2]); b.append(b[2])
                F.append(a); FT.append(b); G.append(g)
        s.V = np.array(V) * 0.1            # decimetres to metres
        s.VT = np.array(VT); s.F = np.array(F); s.FT = np.array(FT); s.G = np.array(G); s.names = names
        s.rig = json.load(open(f'{SRC}/rigs/default.mhskel'))
        s.w = json.load(open(f'{SRC}/rigs/default_weights.mhw'))['weights']
        s.cache = {}

    def target(s, name):
        if name not in s.cache:
            i, d = [], []
            for ln in open(f'{SRC}/targets/macrodetails/{name}.target'):
                if ln[0] in '#"' or not ln.strip(): continue
                p = ln.split(); i.append(int(p[0])); d.append([float(x) for x in p[1:4]])
            s.cache[name] = (np.array(i, int), np.array(d, float).reshape(-1, 3) * 0.1)
        return s.cache[name]

    def morph(s, mix):
        V = s.V.copy()
        for name, w in mix.items():
            i, d = s.target(name); V[i] += d * w
        return V

    def joint(s, V, name): return V[s.rig['joints'][name]].mean(0)

BONES = ['hips','spine','chest','neck','head','clavL','armL','foreL','handL','clavR','armR','foreR','handR',
         'thighL','shinL','footL','toeL','thighR','shinR','footR','toeR','fingL','fingR']
PARENT = [-1,0,1,2,3, 2,5,6,7, 2,9,10,11, 0,13,14,15, 0,17,18,19, 8,12]
JOINT = dict(hips='root____head', spine='spine04____head', chest='spine02____head', neck='neck01____head', head='head____head',
    clavL='clavicle.L____head', armL='upperarm01.L____head', foreL='lowerarm01.L____head', handL='wrist.L____head', fingL='finger3-1.L____head',
    thighL='upperleg01.L____head', shinL='lowerleg01.L____head', footL='foot.L____head', toeL='toe2-1.L____head')
for k in list(JOINT):
    if k.endswith('L'): JOINT[k[:-1] + 'R'] = JOINT[k].replace('.L', '.R')

def bone_of(name):
    side = 'L' if name.endswith('.L') else 'R' if name.endswith('.R') else ''
    n = name.split('.')[0]
    for pre, b in (('finger1','hand'),('finger','fing'),('metacarpal','hand'),('wrist','hand'),('lowerarm','fore'),('upperarm','arm'),
                   ('shoulder','clav'),('clavicle','clav'),('toe','toe'),('foot','foot'),('lowerleg','shin'),('upperleg','thigh')):
        if n.startswith(pre): return b + side
    if n.startswith(('pelvis','root','spine05')): return 'hips'
    if n in ('spine04','spine03'): return 'spine'
    if n in ('spine02','spine01') or n.startswith('breast'): return 'chest'
    if n.startswith('neck'): return 'neck'
    return 'head'

def weights(base):
    W = np.zeros((len(base.V), len(BONES)))
    for b, lst in base.w.items():
        j = BONES.index(bone_of(b))
        for i, w in lst: W[int(i), j] += w
    t = W.sum(1, keepdims=True); W = np.where(t > 0, W / np.maximum(t, 1e-9), 0)
    return W

def vnormals(V, F):
    n = np.zeros_like(V)
    a, b, c, d = (V[F[:, k]] for k in range(4))
    fn = np.cross(c - a, d - b)
    for k in range(4): np.add.at(n, F[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
