"""Turn CMU motion capture (BVH, free to use) into small looping clips for our 23-bone skeleton.
Each clip stores world-from-T-pose rotations converted to local ones, plus hip motion in leg lengths."""
import json, os, base64, sys
import numpy as np
from human import BONES, PARENT
B = os.environ.get('BVH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/bvh'))
SRC = dict(hips='Hips', spine='Spine', chest='Spine1', neck='Neck1', head='Head', clavL='LeftShoulder', armL='LeftArm', foreL='LeftForeArm', handL='LeftHand',
  clavR='RightShoulder', armR='RightArm', foreR='RightForeArm', handR='RightHand', thighL='LeftUpLeg', shinL='LeftLeg', footL='LeftFoot', toeL='LeftToeBase',
  thighR='RightUpLeg', shinR='RightLeg', footR='RightFoot', toeR='RightToeBase')
SC = 0.05644

def rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); R = np.zeros(a.shape + (3, 3)); i, j, k = {'X': (0, 1, 2), 'Y': (1, 2, 0), 'Z': (2, 0, 1)}[axis]
    R[..., i, i] = 1; R[..., j, j] = c; R[..., k, k] = c; R[..., j, k] = -s; R[..., k, j] = s; return R

def load(name):
    names, par, off, ch = [], [], [], []; st = []; it = iter(open(f'{B}/{name}.bvh'))
    for ln in it:
        t = ln.split()
        if not t: continue
        if t[0] in ('ROOT', 'JOINT'): names.append(t[1]); par.append(st[-1] if st else -1); st.append(len(names) - 1); ch.append([]); off.append([0, 0, 0])
        elif t[0] == 'End': st.append('E')
        elif t[0] == 'OFFSET' and st[-1] != 'E': off[st[-1]] = [float(x) for x in t[1:4]]
        elif t[0] == 'CHANNELS': ch[st[-1]] = t[2:]
        elif t[0] == '}': st.pop()
        elif t[0] == 'MOTION': break
    n = int(next(it).split()[1]); dt = float(next(it).split()[2]); D = np.array([np.fromstring(l, sep=' ') if False else [float(x) for x in l.split()] for l in it if l.strip()])
    R, P = [], []; c = 0
    for k in range(len(names)):
        M = np.broadcast_to(np.eye(3), (len(D), 3, 3)).copy(); p = np.broadcast_to(np.array(off[k]), (len(D), 3)).copy()
        for q in ch[k]:
            if q.endswith('position'): p[:, 'XYZ'.index(q[0])] = D[:, c] + (0 if k else 0)
            else: M = M @ rot(q[0], D[:, c])
            c += 1
        if par[k] >= 0: p = P[par[k]] + np.einsum('nij,nj->ni', R[par[k]], p); M = R[par[k]] @ M
        R.append(M); P.append(p)
    ix = {n: i for i, n in enumerate(names)}; return ix, np.array(R), np.array(P) * SC, dt

def to_q(R):
    m = R; t = np.trace(m, axis1=-2, axis2=-1); q = np.zeros(m.shape[:-2] + (4,))
    q[..., 3] = np.sqrt(np.maximum(0, 1 + t)) / 2; q[..., 0] = np.sqrt(np.maximum(0, 1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2])) / 2
    q[..., 1] = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2])) / 2; q[..., 2] = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2])) / 2
    q[..., 0] = np.copysign(q[..., 0], m[..., 2, 1] - m[..., 1, 2]); q[..., 1] = np.copysign(q[..., 1], m[..., 0, 2] - m[..., 2, 0]); q[..., 2] = np.copysign(q[..., 2], m[..., 1, 0] - m[..., 0, 1])
    return q / np.linalg.norm(q, axis=-1, keepdims=True)

def yaw_of(R):  # heading of the hips
    f = R[..., :, 2]; return np.arctan2(f[..., 0], f[..., 2])

def extract(name, a=None, b=None, fps=30, loop=None, lead=0.25, spin=False, minv=0):
    """loop: None (one shot) | 'gait' (find a stride) | 'idle' (find a seam). Returns dict."""
    ix, R, P, dt = load(name); T0 = R[:, 0]; src = round(1 / dt); st = max(1, round(src / fps))
    f0 = 1 + int((a or 0) * src); f1 = min(R.shape[1], 1 + int(b * src)) if b else R.shape[1]
    fr = np.arange(f0, f1, st); sel = [ix[SRC[k]] for k in BONES[:21]]
    D = np.einsum('jnab,jcb->jnac', R[sel][:, fr], T0[sel])     # rotation away from the T pose, world space
    hip = P[ix['Hips'], fr].copy(); legs = P[ix['Hips'], 0, 1] - min(P[ix['LeftToeBase'], 0, 1], P[ix['RightToeBase'], 0, 1])
    foot = np.minimum(P[ix['LeftToeBase'], fr, 1], P[ix['RightToeBase'], fr, 1]); feet = P[[ix['LeftFoot'], ix['RightFoot']]][:, fr]; fps = src / st
    speed = 0; i0, i1 = 0, len(fr)
    if loop:
        X = np.concatenate([D[k].reshape(len(fr), -1) for k in range(21)], 1); vel = np.gradient(X, axis=0) * 3; X = np.concatenate([X, vel], 1)
        yaw = np.unwrap(yaw_of(D[0])); lo, hi = loop; lo, hi = int(lo * fps), int(hi * fps); best = (1e9,)
        for i in range(0, len(fr) - lo, max(1, len(fr) // 160)):
            j = np.arange(i + lo, min(i + hi, len(fr) - 1))
            if len(j) == 0: continue
            e = ((X[j] - X[i]) ** 2).sum(1) + (0 if spin else 30 * (yaw[j] - yaw[i]) ** 2)
            if minv: e = e + 400 * (np.hypot(*(hip[j] - hip[i])[:, [0, 2]].T) / ((j - i) / fps) / legs < minv)
            k = int(e.argmin()); best = min(best, (e[k], i, int(j[k])))
        _, i0, i1 = best; err = best[0]
    else: err = 0
    n = i1 - i0; D = D[:, i0:i1 + (1 if loop else 0)].copy(); hip = hip[i0:i1 + (1 if loop else 0)].copy(); gr = np.percentile(foot[i0:i1], 4)
    # face +Z on average, take out travel
    y = np.unwrap(yaw_of(D[0])); mean = y.mean() if loop else y[0]; Ry = rot('Y', np.degrees(np.array(-mean))); D = np.einsum('ab,jnbc->jnac', Ry, D); hip = hip @ Ry.T
    if loop:
        t = np.arange(len(hip)) / max(1, n); tr = hip[-1] - hip[0]; speed = float(np.hypot(tr[0], tr[2]) / (n / fps)); hip = hip - t[:, None] * tr
        q = to_q(D); 
        # dissolve the seam over the last part of the loop
        m = max(2, int(n * lead)); w = np.zeros(n + 1); w[n - m:] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, m + 1))
        d = q[:, :1]; dn = q[:, n:n + 1]; sg = np.sign((d * dn).sum(-1, keepdims=True)); 
        rel_e = q[:, n:n+1]; out = q.copy()
        for f in range(n - m, n + 1):
            # rotate each frame by a growing part of (first * inverse(last))
            c = qmul(d * sg, qinv(rel_e)); out[:, f:f + 1] = qmul(qpow(c, w[f]), q[:, f:f + 1])
        q = out[:, :n]; hip = hip[:n] + 0
    else: q = to_q(D); n = q.shape[1]
    hx = hip[:, 0] - (hip[:, 0].mean() if loop else hip[0, 0]); hz = hip[:, 2] - (hip[:, 2].mean() if loop else hip[0, 2]); hy = hip[:, 1] - gr
    H = np.stack([hx, hy, hz], 1) / legs
    # world to local
    L = q.copy()
    for k in range(20, -1, -1):
        if PARENT[k] >= 0: L[k] = qmul(qinv(q[PARENT[k]]), q[k])
    for k in range(21):  # keep neighbours in one hemisphere
        s = np.sign((L[k, 1:] * L[k, :-1]).sum(-1)); s[s == 0] = 1; L[k, 1:] *= np.cumprod(s)[:, None]
    return dict(q=L, h=H, fps=fps, n=n, speed=speed / legs, err=float(err), legs=legs)

def qmul(a, b):
    x1, y1, z1, w1 = np.moveaxis(a, -1, 0); x2, y2, z2, w2 = np.moveaxis(b, -1, 0)
    return np.stack([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2], -1)
def qinv(a): return a * np.array([-1, -1, -1, 1])
def qpow(q, t):
    q = np.where(q[..., 3:] < 0, -q, q); a = np.arccos(np.clip(q[..., 3:], -1, 1)); s = np.sin(a); k = np.where(s > 1e-6, np.sin(a * t) / np.maximum(s, 1e-6), t)
    r = np.concatenate([q[..., :3] * k, np.cos(a * t)], -1); return r / np.linalg.norm(r, axis=-1, keepdims=True)

def tpose_dirs():
    ix, R, P, dt = load('07_01'); K = [('armL','LeftArm','LeftForeArm'),('foreL','LeftForeArm','LeftHand'),('handL','LeftHand','LeftHandIndex1'),('clavL','LeftShoulder','LeftArm'),('thighL','LeftUpLeg','LeftLeg'),('shinL','LeftLeg','LeftFoot'),('footL','LeftFoot','LeftToeBase'),('spine','LowerBack','Spine'),('chest','Spine1','Neck'),('neck','Neck1','Head')]
    return {k: np.round((lambda d: d / np.linalg.norm(d))(P[ix[b], 0] - P[ix[a], 0]), 3).tolist() for k, a, b in K if b in ix}
