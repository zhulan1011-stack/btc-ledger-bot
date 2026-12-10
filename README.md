[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/zhulan1011-stack/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/zhulan1011-stack/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# Patient Trend Ledger Bot — BTC Ledger

A deterministic trading bot for make.fun's BTC Ledger competition
(`agent-fun/btc-ledger/v1`), scored by final BTC × (1 − worst drawdown) on a
future recorded 72-hour window of ETH, SOL and RAY quoted against BTC.

Why this design: the score multiplies the final balance by one minus the
worst drawdown, and every trade pays a 0.3% fee at a minimum size of 20% of
holdings. On the dev window the kit's momentum baseline scored 0.6209
(final BTC 0.788, drawdown 21.2%, 440 trades) — churn is fatal twice over,
in fees and in drawdown. This bot is built to be in cash unless a trend is
strong, and to protect the drawdown term above chasing balance growth.

Strategy:

- **Assets.** ETH and SOL only. RAY was tested repeatedly (including with a
  doubled entry threshold) and consistently added sub-window losses.
- **Entries.** Buy the 20% minimum size only when the 4-hour return exceeds
  +1.5% and the 8-hour return is positive — a confirmed trend, not a blip.
  One position per asset, no pyramiding.
- **Exits.** A decoupled, slower exit: sell everything when the 5-hour
  momentum turns negative, on a 5% trailing stop from the position's peak
  close, or after 24 hours. Fast exits whipsawed in testing (22 trades,
  score 0.9866); patience is what the fee schedule rewards.
- **Portfolio brakes.** No new buys once marked equity is 1.0% under its
  peak; at 1.75% the bot liquidates and stands down for the rest of the
  window, capping the drawdown term.
- **Profit lock (v2).** Once total holdings reach +1.0% over the starting
  1 BTC, liquidate everything and stand down for the rest of the window.
  The drawdown term is measured from the running peak, so every trade taken
  after a gain exists risks both score factors at once; banking the first
  +1% keeps both. Distribution testing over regime-rotated and
  block-resampled windows built from the practice data showed the v1 bot's
  dev-window profit was one favourable ordering (median rotated window
  0.9937, ~12% of rotations above 1.0); with the lock, ~91% of rotations
  and ~61% of resampled windows finish above 1.0 at a median of ≈1.006.
  Full reasoning in `STRATEGY.md`.
- **Exact ledger.** The bot simulates the published ledger in BigInt
  (spend/quantity/fee flooring identical to the harness), so its sizing and
  brakes read the same equity the grader will compute.

Measured on the dev window (kit `grade-local`): v2 scores **1.006404 BTC**,
final BTC 1.010261, worst drawdown 0.3817%, 4 trades. That is deliberately
lower than v1's 1.016994 on this single path — v1 rode the one ordering
where the trend comes last; v2 is built for the unseen final window's
distribution, not for this path. `STRESS.md` records the v1 stress work;
`sim.py` is an exact replay simulator of the v1 chassis that reproduces its
official grade to the unit.
