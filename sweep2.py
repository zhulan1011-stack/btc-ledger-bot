#!/usr/bin/env python3
"""Stage-2 structural variants on the stage-1 winner chassis (RET_FAST 16, RET_SLOW 32, ENTER_FAST 0.015)."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import run as sim_run

BASE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.ts')).read()
LAB = '/home/hatch/workspace/makefun/btc-lab/sweep2'
P = 10**12
WINDOWS = {'full': (0, 288), 'H1': (0, 144), 'H2': (144, 288),
           'Q1': (0, 72), 'Q2': (72, 144), 'Q3': (144, 216), 'Q4': (216, 288)}

CHASSIS = [
    (r'const RET_FAST = \d+;', 'const RET_FAST = 16;'),
    (r'const ENTER_FAST = [0-9.]+;', 'const ENTER_FAST = 0.015;'),
]

def make_variant(name, subs):
    src = BASE
    for pat, rep in CHASSIS + subs:
        assert re.search(pat, src), f'{name}: pattern not found: {pat}'
        src = re.sub(pat, rep, src)
    d = os.path.join(LAB, name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'main.ts'), 'w').write(src)
    return d

def grade(d):
    out = {}
    for wname, (lo, hi) in WINDOWS.items():
        s, f, dd, tr = sim_run(d, lo, hi)
        out[wname] = (s / P, tr)
    return out

VARIANTS = {
    'base2': [],
    'exit6': [
        (r'const RET_SLOW = 32; // 8h lookback', 'const RET_SLOW = 32; // 8h lookback\nconst EXIT_N = 6; // exit momentum lookback (decoupled)'),
        (r'const retFast = last / s\.closes\[s\.closes\.length - 1 - RET_FAST\] - 1;',
         'const retFast = last / s.closes[s.closes.length - 1 - RET_FAST] - 1;\n    const retExit = s.closes.length > EXIT_N ? last / s.closes[s.closes.length - 1 - EXIT_N] - 1 : retFast;'),
        (r'if \(retFast < EXIT_FAST \|\| trail <= -TRAIL_STOP\)', 'if (retExit < 0 || trail <= -TRAIL_STOP)'),
    ],
    'exit24': [
        (r'const RET_SLOW = 32; // 8h lookback', 'const RET_SLOW = 32; // 8h lookback\nconst EXIT_N = 24; // exit momentum lookback (decoupled)'),
        (r'const retFast = last / s\.closes\[s\.closes\.length - 1 - RET_FAST\] - 1;',
         'const retFast = last / s.closes[s.closes.length - 1 - RET_FAST] - 1;\n    const retExit = s.closes.length > EXIT_N ? last / s.closes[s.closes.length - 1 - EXIT_N] - 1 : retFast;'),
        (r'if \(retFast < EXIT_FAST \|\| trail <= -TRAIL_STOP\)', 'if (retExit < 0 || trail <= -TRAIL_STOP)'),
    ],
    'ray2x': [
        (r"const SKIP = new Set\(\['RAY'\]\);", 'const SKIP = new Set([]);'),
        (r'if \(retFast > ENTER_FAST && retSlow > 0\) \{',
         "if (retFast > (asset === 'RAY' ? ENTER_FAST * 2 : ENTER_FAST) && retSlow > 0) {"),
    ],
    'slow005': [
        (r'if \(retFast > ENTER_FAST && retSlow > 0\) \{', 'if (retFast > ENTER_FAST && retSlow > 0.005) {'),
    ],
    'ef20': [
        (r'const ENTER_FAST = 0.015;', 'const ENTER_FAST = 0.02;'),
    ],
}

if __name__ == '__main__':
    os.makedirs(LAB, exist_ok=True)
    for name, subs in VARIANTS.items():
        try:
            d = make_variant(name, subs)
        except AssertionError as e:
            print(f'{name}: SKIP ({e})')
            continue
        g = grade(d)
        fs, ft = g['full']
        worst_q = min(g[q][0] for q in ('Q1', 'Q2', 'Q3', 'Q4'))
        worst_h = min(g['H1'][0], g['H2'][0])
        print(f'{name}: full {fs:.6f} ({ft} tr) worstH {worst_h:.6f} worstQ {worst_q:.6f} '
              f'H1 {g["H1"][0]:.6f} H2 {g["H2"][0]:.6f} Q {[round(g[q][0], 4) for q in ("Q1","Q2","Q3","Q4")]}', flush=True)
