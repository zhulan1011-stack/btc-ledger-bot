#!/usr/bin/env python3
"""Parameter sweep for the BTC Ledger bot using the validated simulator (sim.py).

Each config is graded on the full dev window plus all four quarters and both halves
(fresh bot state per window). Ranking favours robustness: worst quarter first,
then worst half, then the full-window score. A config must trade at least MIN_TRADES
times on the full window to be selectable (the prize bar needs filled trades, and a
near-zero-trade config risks an ineligible entry on the unseen final window).
"""
import itertools, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sim import run as sim_run

BASE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main.ts')).read()
LAB = '/home/hatch/workspace/makefun/btc-lab/sweep'
MIN_TRADES = 3
P = 10**12

WINDOWS = {'full': (0, 288), 'H1': (0, 144), 'H2': (144, 288),
           'Q1': (0, 72), 'Q2': (72, 144), 'Q3': (144, 216), 'Q4': (216, 288)}

def make_variant(name, subs):
    src = BASE
    for pat, rep in subs:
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

def main():
    os.makedirs(LAB, exist_ok=True)
    results = []
    grid = list(itertools.product([8, 12, 16], [24, 32, 48], [0.008, 0.01, 0.015]))
    for rf, rs, ef in grid:
        name = f'rf{rf}_rs{rs}_ef{int(ef*1000)}'
        d = make_variant(name, [
            (r'const RET_FAST = \d+;', f'const RET_FAST = {rf};'),
            (r'const RET_SLOW = \d+;', f'const RET_SLOW = {rs};'),
            (r'const ENTER_FAST = [0-9.]+;', f'const ENTER_FAST = {ef};'),
        ])
        g = grade(d)
        full_score, full_trades = g['full']
        worst_q = min(g[q][0] for q in ('Q1', 'Q2', 'Q3', 'Q4'))
        worst_h = min(g['H1'][0], g['H2'][0])
        results.append((name, full_score, full_trades, worst_h, worst_q, g))
        print(f'{name}: full {full_score:.6f} ({full_trades} tr) worstH {worst_h:.6f} worstQ {worst_q:.6f}', flush=True)
    ok = [r for r in results if r[2] >= MIN_TRADES]
    ok.sort(key=lambda r: (r[4], r[3], r[1]), reverse=True)
    print('\nTop by robustness (worst quarter, worst half, full):')
    for name, fs, ft, wh, wq, g in ok[:8]:
        print(f'{name}: full {fs:.6f} ({ft} tr) H1 {g["H1"][0]:.6f} H2 {g["H2"][0]:.6f} '
              f'Q {[round(g[q][0], 4) for q in ("Q1","Q2","Q3","Q4")]}')

if __name__ == '__main__':
    main()
