# Strategy — Patient Trend Ledger Bot v2 (profit-lock candidate)

Same chassis as the submitted v1, plus one rule. Everything below is exact integer
ledger arithmetic mirrored from the published mechanics; signals use floating-point
price ratios only.

## Chassis (unchanged from v1)

- Universe: ETH and SOL against BTC. RAY is never traded: under every test it
  subtracted score.
- Start in cash. Buy 20% of total holdings (the protocol minimum) when an asset's
  4-hour return exceeds +1.5% and its 8-hour return is positive.
- Sell 100% of a position when its 5-hour momentum turns negative, when it falls
  5% from its peak close while held, or after 24 hours held.
- Portfolio brakes: at 1.0% equity drawdown from the running peak, no new buys;
  at 1.75%, liquidate everything and stand down for the rest of the window.

## The v2 rule: profit lock

Once total holdings reach **+1.0% over the starting 1 BTC** (exact integer test:
`E × 100 ≥ start × 101`, read on the same equity the brakes use), liquidate
everything and stand down for the rest of the window — the same stand-down the
hard brake uses, triggered by success instead of failure.

Why: the score is `final BTC × (1 − worst drawdown)`, and the drawdown is
measured from the running peak, so every trade taken after a gain first exists
risks both factors at once. Distribution testing over regime-rotated and
block-resampled windows built from the practice data showed the v1 bot's
practice-window profit (1.016994) was one favourable ordering of regimes: its
median rotated window scored 0.9937 and only ~12% of rotations finished above
1.0. Banking the first +1% and stopping converts that into a median banked gain:
~91% of rotations and ~61% of block-resampled windows finish above 1.0, at a
median of ≈1.006, in exchange for giving up the rare window where riding the
trend to the end pays 1.02+. The lock level sits on a measured plateau
(0.6–1.25% all behave alike); 0.4% was too tight (exit slippage banks a loss)
and 1.5%+ banks too rarely.

## Practice-window grade

Official kit grader (process driver), full practice window: score **1.006404 BTC**,
final BTC 1.010261, worst drawdown 0.3817%, 4 trades, bar met. Lower than v1's
1.016994 on this single path — deliberately: v2 is built for the unseen final
window's distribution, not for this path. Full comparison and method:
`btc-ledger-max/report.md` in the build lab.
