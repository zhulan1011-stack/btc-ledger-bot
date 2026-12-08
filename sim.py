#!/usr/bin/env python3
"""Exact replay simulator for the BTC Ledger competition (agent-fun/btc-ledger/v1).

Drives a bot (node main.ts) over the dev candles and implements the published ledger:
fills at the next step's open, 0.3% fee, end liquidation at latest close,
score = floor(F * e_w / peak_w) over the step-close equity curve.
Usage: sim.py <bot_dir> [lo hi]   (step range, default full 288)
"""
import gzip, json, subprocess, sys
from fractions import Fraction

KIT = '/home/hatch/workspace/makefun/btc-ledger-kit'
ASSETS = ['ETH', 'SOL', 'RAY']
P = 10**12

def load():
    # Dataset files are USD candles at scale 1e12; the harness BTC-quotes them per step:
    # o = floor(o_a * 1e12 / o_btc), c = floor(c_a * 1e12 / c_btc) (ledger.ts btcQuotedCandle).
    raw = {}
    for a in ASSETS + ['BTC']:
        rows = [json.loads(l) for l in gzip.open(f'{KIT}/dataset/candles/{a}.ndjson.gz', 'rt')]
        raw[a] = {r['t']: r for r in rows}
    data = {}
    for a in ASSETS:
        data[a] = {}
        for t, r in raw[a].items():
            b = raw['BTC'][t]
            data[a][t] = {'t': t,
                          'o': str(int(r['o']) * P // int(b['o'])),
                          'h': r['h'], 'l': r['l'],
                          'c': str(int(r['c']) * P // int(b['c']))}
    steps = sorted({t for a in ASSETS for t in data[a]})
    return data, steps

def run(bot_dir, lo=0, hi=288):
    data, steps = load()
    steps = steps[lo:hi]
    proc = subprocess.Popen(['node', f'{bot_dir}/main.ts'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    btc = P
    qty = {a: 0 for a in ASSETS}
    last_close = {}
    pending = []  # (asset, side, spend_or_amount, decided_step_idx)
    equity_curve = [P]
    trades = 0

    def value(q, p):
        return q * p // P

    def equity():
        return btc + sum(value(qty[a], last_close[a]) for a in ASSETS if qty[a] > 0 and a in last_close)

    for si, t in enumerate(steps):
        # fills at this step's opens, in decision order, before any line is sent
        still = []
        for (a, side, amt, dsi) in pending:
            if dsi != si - 1 or t not in data[a]:
                continue  # decided earlier or no candle at the next step: rejected/expired
            o = int(data[a][t]['o'])
            if side == 'buy':
                q = (amt * 9970 // 10000) * P // o
                if q > 0:
                    btc -= amt
                    qty[a] += q
                    trades += 1
            else:
                q = min(amt, qty[a])
                if q > 0:
                    btc += value(q, o) * 9970 // 10000
                    qty[a] -= q
                    trades += 1
        pending = still
        for a in ASSETS:
            if t not in data[a]:
                continue
            r = data[a][t]
            last_close[a] = int(r['c'])
            line = json.dumps({'asset': a, 't': t, 'open': r['o'], 'high': r['h'],
                               'low': r['l'], 'close': r['c'], 'volume': '0'})
            proc.stdin.write(line + '\n')
            proc.stdin.flush()
            out = proc.stdout.readline()
            try:
                d = json.loads(out)
            except Exception:
                d = {'action': 'hold'}
            act = d.get('action')
            pct = d.get('pct')
            if act not in ('buy', 'sell') or not isinstance(pct, int) or not (20 <= pct <= 100):
                continue
            e = equity()
            if act == 'buy':
                spend = e * pct // 100
                reserved = sum(amt for (aa, ss, amt, dsi) in pending if ss == 'buy')
                if spend <= 0 or spend > btc - reserved:
                    continue
                pending.append((a, 'buy', spend, si))
            else:
                if qty[a] <= 0:
                    continue
                amt = (e * pct // 100) * P // last_close[a]
                amt = min(amt, qty[a])
                if amt <= 0:
                    continue
                pending.append((a, 'sell', amt, si))
        equity_curve.append(equity())
    proc.stdin.close()
    proc.wait()
    f = btc + sum(value(qty[a], last_close[a]) * 9970 // 10000 for a in ASSETS if qty[a] > 0)
    equity_curve.append(f)
    peak = equity_curve[0]
    worst = Fraction(1, 1)
    for e in equity_curve:
        if e > peak:
            peak = e
        r = Fraction(e, peak)
        if r < worst:
            worst = r
    score = f * worst.numerator // worst.denominator
    dd_millionths = (1 - float(worst)) * 1e6
    return score, f, dd_millionths, trades

if __name__ == '__main__':
    bot = sys.argv[1]
    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else 288
    s, f, dd, tr = run(bot, lo, hi)
    print(f'steps {lo}-{hi}: score {s} ({s/P:.6f}) final {f} ({f/P:.6f}) DD {dd:.0f} millionths trades {tr}')
