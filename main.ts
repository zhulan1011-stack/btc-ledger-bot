// BTC Ledger bot v2: conservative trend-following with exact ledger simulation,
// plus a profit lock (see LOCK_PROFIT below) added after distribution testing
// showed the v1 design's dev-window profit was one favourable path ordering.
//
// Protocol (agent-fun/btc-ledger/v1): one JSON candle line in per asset per 15-minute step,
// exactly one decision line out per line in. Prices are integer pBTC strings; all ledger
// arithmetic is BigInt and mirrors the published mechanics:
//   E        = BTC balance + sum of positions valued at their latest closes
//   buy N    = spend floor(E*N/100), fills at the asset's next candle open,
//              qty = floor(floor(spend*9970/10000) * 10^12 / open)
//   sell N   = amount floor(floor(E*N/100) * 10^12 / latest close), capped at the position,
//              fills at the next open, proceeds = floor(value(qty, open) * 9970/10000)
// Score = final BTC * (1 - worst drawdown of the step-close equity curve), so the design
// goal is: be in cash (drawdown 0) unless a trend is strong, keep allocations at the
// 20% minimum, exit fast, and stand down portfolio-wide if equity slips from its peak.
//
// Signals use floating point on price ratios only; every amount stays an exact integer.

const STEP_MS = 15 * 60_000;
const START_BTC = 1_000_000_000_000n; // 1 BTC in pBTC
const HOLD = { action: 'hold' } as const;
const SKIP = new Set(['RAY']);

// --- tunables (v1) ---
const BUY_PCT = 20; // minimum size: keeps any single asset's dip a small equity event
const RET_FAST = 16; // 4h lookback (entry momentum)
const RET_SLOW = 32; // 8h lookback
const ENTER_FAST = 0.015; // +1.5% over 4h
const EXIT_N = 20; // 5h lookback for the exit momentum (decoupled: slower exits cut fee churn)
const TRAIL_STOP = 0.05; // sell if the asset falls 5% from its peak close while held
const MAX_HOLD_STEPS = 96; // 24h time stop
const BRAKE_SOFT = 0.01; // equity 1.0% under peak: no new buys
const BRAKE_HARD = 0.0175; // equity 1.75% under peak: liquidate and stand down
const LOCK_PROFIT_PCT = 1; // profit lock: once total holdings reach +1% over the
// start (e * 100 >= START * 101, exact integer test), liquidate everything and
// stand down for the rest of the window. The score is final BTC x (1 - worst
// drawdown from the running peak), so a banked gain that is never exposed again
// keeps both factors: across resampled/regime-rotated windows this turns the
// v1 bot's median losing outcome into a median banked gain (see the lab report).

interface Pending {
  side: 'buy' | 'sell';
  t: number; // decision line's t; fills at the next candle whose t == t + STEP_MS
  spend: bigint; // buy: pBTC committed; sell: quantity committed (10^-12 units)
}

interface AssetState {
  qty: bigint; // position in 10^-12 units
  lastClose: bigint | null;
  closes: number[]; // recent closes as floats (signal math only), oldest first
  pending: Pending | null;
  peakCloseWhileHeld: number;
  stepsHeld: number;
}

let btc = START_BTC;
let peakEquity = START_BTC;
let stoodDown = false;
let caution = false;
const assets = new Map<string, AssetState>();

function state(asset: string): AssetState {
  let s = assets.get(asset);
  if (s === undefined) {
    s = { qty: 0n, lastClose: null, closes: [], pending: null, peakCloseWhileHeld: 0, stepsHeld: 0 };
    assets.set(asset, s);
  }
  return s;
}

function value(qty: bigint, price: bigint): bigint {
  return (qty * price) / 1_000_000_000_000n;
}

/** Total holdings E with every position at its latest close (current line's close included by caller order). */
function equity(): bigint {
  let e = btc;
  for (const s of assets.values()) {
    if (s.qty > 0n && s.lastClose !== null) e += value(s.qty, s.lastClose);
  }
  return e;
}

/** Apply the fill of a pending order at this candle's open, if this candle is the next step. */
function settlePending(s: AssetState, t: number, open: bigint): void {
  if (s.pending === null) return;
  if (t === s.pending.t + STEP_MS) {
    if (s.pending.side === 'buy') {
      const net = (s.pending.spend * 9970n) / 10000n;
      const qty = (net * 1_000_000_000_000n) / open;
      if (qty > 0n && s.pending.spend <= btc) {
        btc -= s.pending.spend;
        s.qty += qty;
        s.stepsHeld = 0;
      }
    } else {
      const qty = s.pending.spend < s.qty ? s.pending.spend : s.qty;
      if (qty > 0n) {
        const proceeds = (value(qty, open) * 9970n) / 10000n;
        btc += proceeds;
        s.qty -= qty;
      }
    }
  }
  // t later than the next step means the asset had no candle then: the order was rejected.
  s.pending = null;
}

function decide(line: string): object {
  let c: { asset?: unknown; t?: unknown; open?: unknown; close?: unknown };
  try {
    c = JSON.parse(line);
  } catch {
    return HOLD;
  }
  if (c === null || typeof c !== 'object') return HOLD;
  const { asset, t, open, close } = c;
  if (
    typeof asset !== 'string' ||
    !Number.isSafeInteger(t) ||
    typeof open !== 'string' ||
    typeof close !== 'string' ||
    !/^[0-9]{1,20}$/.test(open) ||
    !/^[0-9]{1,20}$/.test(close)
  ) {
    return HOLD;
  }
  const s = state(asset);
  const openB = BigInt(open);
  const closeB = BigInt(close);
  settlePending(s, t as number, openB);
  s.lastClose = closeB;
  const closeF = Number(closeB);
  s.closes.push(closeF);
  if (s.closes.length > 64) s.closes.shift();
  if (s.qty > 0n) {
    s.stepsHeld++;
    if (closeF > s.peakCloseWhileHeld) s.peakCloseWhileHeld = closeF;
  } else {
    s.peakCloseWhileHeld = 0;
  }

  // Portfolio brakes, read on the equity this line implies.
  const e = equity();
  if (e > peakEquity) peakEquity = e;
  const dd = peakEquity > 0n ? Number(peakEquity - e) / Number(peakEquity) : 0;
  if (dd >= BRAKE_HARD) stoodDown = true;
  if (e * 100n >= START_BTC * BigInt(100 + LOCK_PROFIT_PCT)) stoodDown = true; // profit lock
  caution = dd >= BRAKE_SOFT;

  if (SKIP.has(asset)) return HOLD;
  if (s.pending !== null) return HOLD; // one order in flight per asset

  const held = s.qty > 0n;
  if (held && (stoodDown || s.stepsHeld >= MAX_HOLD_STEPS)) {
    return placeSell(s, t as number, e, closeB, 100);
  }
  if (s.closes.length > RET_SLOW) {
    const last = s.closes[s.closes.length - 1];
    const retFast = last / s.closes[s.closes.length - 1 - RET_FAST] - 1;
    const retSlow = last / s.closes[s.closes.length - 1 - RET_SLOW] - 1;
    if (held) {
      const trail = s.peakCloseWhileHeld > 0 ? last / s.peakCloseWhileHeld - 1 : 0;
      const retExit = s.closes.length > EXIT_N ? last / s.closes[s.closes.length - 1 - EXIT_N] - 1 : retFast;
      if (retExit < 0 || trail <= -TRAIL_STOP) {
        return placeSell(s, t as number, e, closeB, 100);
      }
    } else if (!stoodDown && !caution) {
      if (retFast > ENTER_FAST && retSlow > 0) {
        return placeBuy(s, t as number, e);
      }
    }
  }
  return HOLD;
}

function placeBuy(s: AssetState, t: number, e: bigint): object {
  const spend = (e * BigInt(BUY_PCT)) / 100n;
  if (spend <= 0n || spend > btc) return HOLD; // keep sizing honest; the harness would reject anyway
  s.pending = { side: 'buy', t, spend };
  return { action: 'buy', pct: BUY_PCT };
}

function placeSell(s: AssetState, t: number, e: bigint, latestClose: bigint, pct: number): object {
  const amount = ((e * BigInt(pct)) / 100n) * 1_000_000_000_000n / latestClose;
  const qty = amount < s.qty ? amount : s.qty;
  if (qty <= 0n) return HOLD;
  s.pending = { side: 'sell', t, spend: qty };
  return { action: 'sell', pct };
}

async function* stdinLines(): AsyncGenerator<string> {
  let rest: Buffer = Buffer.alloc(0);
  for await (const chunk of process.stdin as AsyncIterable<Buffer>) {
    rest = rest.length === 0 ? chunk : Buffer.concat([rest, chunk]);
    for (let nl = rest.indexOf(0x0a); nl !== -1; nl = rest.indexOf(0x0a)) {
      yield rest.subarray(0, nl).toString('utf8');
      rest = rest.subarray(nl + 1);
    }
  }
  if (rest.length > 0) yield rest.toString('utf8');
}

for await (const line of stdinLines()) {
  if (!process.stdout.write(`${JSON.stringify(decide(line))}\n`)) {
    await new Promise<void>((resolve) => process.stdout.once('drain', resolve));
  }
}
