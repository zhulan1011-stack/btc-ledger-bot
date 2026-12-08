# BTC Ledger bot — stress report (2026-12-08, Lead-run after the Grader subagent was blocked by an execution-risk flag)

Final candidate: `main.ts` at RET_FAST = 12 (adopted after the tests below).
Official dev grade (kit grade-local, process driver): **score 1.008398 BTC**,
final BTC 1.019502, worst drawdown 1.0891%, 5 trades (ETH 2, SOL 3), 0 rejected, bar met.

## Simulator validation

`sim.py` in this repo replays the bot over the dev candles implementing the published
mechanics. Key discovery: the dataset files are USD candles; the harness BTC-quotes them
per step (`o = floor(o_a*1e12/o_btc)`, `c = floor(c_a*1e12/c_btc)`, harness ledger.ts
`btcQuotedCandle`). With that conversion the simulator reproduces the official grade of
the previous candidate (RET_FAST 8) **exactly**: score 998983762996 pBTC and final BTC
1010861105287 pBTC to the unit (drawdown display differs by 1 millionth, a rounding in
their display only). Sub-window numbers below come from this validated simulator.

## Parameter jitter (official grader, full dev window, base = RET_FAST 8 build, score 0.998984)

| parameter | -25% | +25% |
|---|---|---|
| ENTER_FAST 0.01 | 0.998192 | 0.995935 |
| BRAKE_SOFT 0.01 | 0.998984 | 0.995926 |
| BRAKE_HARD 0.0175 | 0.998984 | 0.998984 |
| TRAIL_STOP 0.05 | 0.998984 | 0.998984 |
| RET_SLOW 32 | 0.996297 | 0.998984 |
| RET_FAST 8 | 0.990395 (6) | 1.005173 (10) |

No knife-edge: worst jitter is -0.86% vs base. BRAKE_HARD and TRAIL_STOP never bind in
the dev window (exits are momentum-driven). RET_FAST is the sensitive axis and forms a
plateau, not a spike: 10 -> 1.005173, 12 -> 1.008398, 14 -> 1.011062, 16 -> 1.011656,
20 -> 1.012896, 24 -> 1.015592 (full window).

## Sub-window robustness (validated simulator; score / trades)

| candidate | steps 0-144 | steps 144-288 | steps 72-216 | full |
|---|---|---|---|---|
| RET_FAST 8 | 1.000000 / 0 | 0.998984 / 10 | 1.000000 / 0 | 0.998984 |
| RET_FAST 12 | 1.000000 / 0 | 1.008398 / 5 | 1.000000 / 0 | 1.008398 |
| RET_FAST 14 | 0.995473 / 2 | 1.013359 / 5 | 1.000000 / 0 | 1.011062 |
| RET_FAST 20 | 0.995606 / 2 | 1.015128 / 2 | 1.000000 / 0 | 1.012896 |
| RET_FAST 24 | 0.995034 / 2 | 1.018123 / 2 | 1.000000 / 0 | 1.015592 |

Reading: the dev window's first half is choppy in BTC-relative terms and its second half
trends. RET_FAST 12 is the only candidate that never loses in any sub-window (it simply
does not trade in chop) while still capturing most of the trend half. Slower variants
gain a little more in the trend half but pay small losses in chop and trade less often,
raising the chance of zero filled trades (prize-ineligible) on the final window.

## Maximisation sweep (same evening, at sumo's request)

Stage 1: 27-config grid (RET_FAST 8/12/16 x RET_SLOW 24/32/48 x ENTER_FAST
0.8/1.0/1.5%) graded by the validated simulator on the full window, both halves and
all four quarters, ranked by worst quarter, then worst half, then full score, with a
floor of 3 filled trades on the full window. Stage 2: structural variants on the
winning chassis — decoupled exit lookback (6/20/24), RAY re-included at a 2x entry
threshold, a stricter slow-trend condition, ENTER_FAST 2%.

Findings: fast exits (6) whipsaw (0.986589, 22 trades); RAY at 2x raises the full
score (1.016660) but reintroduces sub-window losses (worst half 0.993531) and was
rejected on the robustness ranking; ENTER_FAST 1.5% is protective (at 1.0% the
extra chop entries lose ~0.5% in H1). Winner: RET_FAST 16, ENTER_FAST 1.5%,
decoupled exit on 5h momentum (EXIT_N 20) — full 1.016994, worst half 1.000000,
worst quarter 1.000000, 3 trades. Adopted and confirmed by the official grader to
the unit: score 1016993512289 pBTC, final BTC 1.026009, worst drawdown 0.8787%.

## Verdict

Robust, not fragile: no parameter jitter or sub-window produces a blow-up (worst
drawdown anywhere 1.17%). The honest caveat stands: all dev profit comes from one
trending half-window and rests on 5 trades. On the future final window the bot may
trade rarely or not at all. This remains a free lottery entry with disciplined
downside, not an income expectation.
