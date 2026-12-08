# Strategy — Patient Trend Ledger Bot

## What decides each order

The bot answers every candle line for ETH, SOL and RAY with hold, except as
follows. It keeps an exact BigInt simulation of the published ledger
(balance, positions, pending fills at the next candle's open, 0.3% fees), so
every decision is sized against the same total holdings E the grader uses.

**Universe.** ETH and SOL only. RAY lines are always answered hold: in
testing RAY added losses in choppy sub-windows under every threshold tried,
including a doubled entry bar.

**Entry (per asset, only when flat and no order in flight).** Buy 20% of E
(the minimum size) when both momentum conditions hold on that asset's
closes:

- 4-hour return (16 closes) above +1.5%, and
- 8-hour return (32 closes) above 0.

**Exit (sell 100% of the position) when any of:**

- 5-hour momentum (20 closes) turns negative — a slower exit than the
  entry signal, deliberately: with a 0.3% fee per side, fast exits
  whipsawed in testing (22 trades, score 0.9866 on the dev window);
- the asset's close falls 5% from its peak close while held (trailing stop);
- the position has been held 96 steps (24 h time stop);
- the portfolio hard brake fires (below).

**Portfolio brakes (drawdown protection).** The bot tracks marked equity
against its peak at every line. At 1.0% below the peak it stops opening new
positions; at 1.75% it liquidates everything and stands down for the rest
of the window. Because the score is final BTC × (1 − worst drawdown), the
drawdown term is defended first and balance growth second.

## Why these parameters

They were selected by a 27-configuration sweep plus structural variants,
graded on the practice window with an exact replay simulator (validated to
reproduce the official grade to the unit), and ranked by the *worst*
sub-window score — halves and quarters — rather than the headline number,
with a floor of 3 filled trades. The chosen configuration is the one that
never scored below 1.000000 on any half or quarter of the dev window while
still capturing the trending half. Dev-window result (official grader):
score 1.016994 BTC, final BTC 1.026009, worst drawdown 0.8787%, 3 trades.

## Known limits

The bot trades rarely by design. In a final window without a sustained
ETH or SOL trend against BTC it may place few trades; it needs at least
one filled trade to be prize-eligible and is built to take only
high-conviction ones. Nothing here fits the dev window's specific path:
no parameter depends on dates, slots, or the dev window's prices.
