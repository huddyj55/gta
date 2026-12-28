"""Pick, trim and pack the motion clips the game uses. Output: assets/clips.json"""
import sys, json, base64
from multiprocessing import Pool
from clips import *
G = lambda f, a=None, b=None, lo=.8, hi=1.35, **k: (f, a, b, dict(loop=(lo, hi), lead=.22, **k))
I = lambda f, a=None, b=None, lo=4, hi=7, **k: (f, a, b, dict(loop=(lo, hi), lead=.16, fps=15, **k))
O = lambda f, a, b, **k: (f, a, b, dict(**k))
CL = dict(
  idle=I('82_08', .3, 7, 3, 6), idle_f=I('137_23', 2, 34), idle_old=I('137_32', 2, 38), idle_big=I('137_41', 2, 40), look=I('40_10', 4, 44, 6, 9),
  walk=G('35_01', minv=.9), walk_b=G('07_01'), walk_f=G('144_33', 1, 40, .8, 1.3, minv=.9), walk_old=G('142_07', 4, 66, 1.0, 1.9, minv=.55), walk_big=G('137_42', 2, 17, 1.0, 2.0, minv=.5), walk_cool=G('142_04', 2, 30, .9, 1.5, minv=.7), hurry=G('142_14', 1, 13, .75, 1.2, minv=1.4), scared=G('142_17', 2, 35, .7, 1.5, minv=.6),
  jog=G('35_17', lo=.55, hi=.95), run=G('09_01', lo=.45, hi=.85), run_b=G('09_03', lo=.55, hi=.85), back=G('136_25', 1, 13, .8, 1.5), side=G('141_33', 1, 8, .8, 1.4, minv=.7),
  jump=O('16_01', .55, 2.3), punch=O('143_23', .4, 6.4), punch_f=O('144_20', .5, 10), kick=O('143_24', .5, 8), draw=O('139_05', .3, 4.0),
  up_back=O('140_08', .1, 7.2), up_front=O('140_01', .1, 6.7), duck=O('139_09', .2, 8), swim=G('125_01', 5, 33, 1.0, 2.6),
  chat=I('18_08', 2, 17, 5, 9), chat_b=I('19_08', 2, 17, 5, 9), argue=I('80_48', 1, 9, 4, 7), laugh=I('80_44', .5, 7.5, 3, 6), phone=I('80_25', 3, 9, 3, 5), smoke=I('80_28', .5, 10, 5, 9), sweep=I('80_61', .8, 8.6, 1.4, 4), window=I('143_26', .6, 5.2, 1.5, 4), fish=I('80_12', 2, 13, 4, 9), sit=I('114_05', 6, 18, 4, 9), traffic=I('14_24', 3, 28, 5, 10), wave=O('143_25', .4, 5), directions=O('139_25', .2, 5.4))
def one(kv): n, (f, a, b, k) = kv; r = extract(f, a, b, **k); r['name'] = n; return r
if __name__ == '__main__':
    out = {}
    with Pool(4) as p:
        for r in p.imap(one, CL.items()):
            q = np.round(np.moveaxis(r['q'], 0, 1) * 32767).astype('<i2'); h = np.round(r['h'] * 8192).clip(-32767, 32767).astype('<i2')
            out[r['name']] = dict(n=r['n'], fps=round(r['fps'], 3), loop=int('loop' in CL[r['name']][3]), v=round(r['speed'], 4), q=base64.b64encode(q.tobytes()).decode(), h=base64.b64encode(h.tobytes()).decode())
            print(f"{r['name']:10s} {r['n'] / r['fps']:.2f}s speed {r['speed']:.2f} leg/s seam {r['err']:.2f} hip {r['h'][:, 1].min():.2f}-{r['h'][:, 1].max():.2f}")
    import os; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../assets/clips.json')
    json.dump(out, open(OUT, 'w')); import os; print(os.path.getsize(OUT) // 1024, 'KB')
