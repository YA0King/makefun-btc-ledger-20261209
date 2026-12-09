# STRATEGY.md — BTC Ledger staged MIX bot

## What the bot does

A causal trader for ETH, SOL and RAY quoted in BTC, on 15-minute
candles. It starts with 1 BTC of paper money, answers each candle line
with exactly one decision (`hold`, or `buy`/`sell` with a `pct` of total
holdings), and never uses a candle it has not seen yet.

The core idea is different from the previous EMA trend version: instead
of trading each asset on its own trend signal, the bot trades the
equal-weight MIX of the three assets (33% each) as one position, enters
it in stages, and protects it with a single guard on the MIX index.
The score is final BTC x (1 - worst drawdown), so the whole design is
about capturing the MIX's up-moves while never letting one window's
drawdown eat the gain.

## The signal

The bot tracks the MIX index: the average of the three assets' closes
divided by their first closes. It also tracks each asset's log closes
for momentum ranking.

- **Scout (step 12).** Buy 33% of the asset with the best 12-candle
  return. This is the first foot in the market and it guarantees at
  least one filled trade, which the rules need for prize eligibility.
  Only a third of holdings is at risk if the window turns out to be a
  downtrend.
- **Stage A (from step 48).** When the MIX's 48-candle (12h) log return
  exceeds +0.2%, buy 33% of each of the best assets that has no position
  yet, up to 2 holdings total. A 12-hour positive return is a real
  trend, not 15-minute noise (one candle's noise is about the size of
  the 0.3% fee).
- **Stage B.** Once 2 assets are held, buy the remaining asset (33%)
  when the MIX makes a new high. Staging the entry means a crash right
  after the first signal only hits part of the book; the third asset is
  added only after the trend proves itself again.
- **Guard.** While any position is held, if the MIX index falls 3% below
  its running peak for 2 consecutive steps, sell EVERYTHING. The exit is
  driven by one global flag that sells each asset on its own line, so
  all three positions really do close (an earlier guarded buy-and-hold
  I tested only ever sold the asset whose line triggered the exit, and
  its other two positions rode the market down).
- **Re-entry.** After a guard exit, re-enter (stage A, then stage B) only
  when the MIX makes a new high and the 48-candle return is positive
  again. No re-entry into a falling market.
- **Eligibility floor.** If no buy has ever filled by step 228, buy 33%
  of the best recent asset, so the entry always has at least one filled
  trade even in a window where the trend never confirms.

## Risk control

- **The guard never fires while flat.** An earlier version set its
  "exited" flag on a MIX dip even with no positions, which locked the bot
  out of ever trading in two of the six test windows (score 1.0000 with
  zero trades — ineligible for any prize). The guard now only arms while
  a position is held.
- **Sizing.** A buy is capped by the BTC actually available (balance
  minus the spend of other buys still waiting to fill); if the affordable
  pct falls under 20 it holds instead. Fills happen at the next candle's
  open, which the bot applies itself when that line arrives (an order
  whose asset has no candle at the next step is dropped, as the rules
  require).
- **End of window.** No new buys in the last 12 steps: an order decided
  on the last step never fills, and a late buy is force-sold at the end
  with a fee on both legs.
- **No pyramiding beyond the MIX.** The bot never adds to a single asset
  beyond its 33% MIX weight, and never chases a dip: backtests showed
  dip-buys kept catching falling assets.

## What it does not do, and why

- **No tight entry stop.** I tried selling everything if the MIX fell
  1.2–2% below the level at the latest buy, while the position was
  unproven. It hurt everywhere: practice fell from 1.0575 to 1.0123,
  mean from 1.0039 to 0.9946. The MIX routinely dips ~1.5% right after
  an entry and then recovers; a tight stop locks in the noise and misses
  the recovery. The 3% trailing guard is the only exit.
- **No early full entry.** Buying the whole MIX at step 12 when the
  12-candle MIX return is strongly positive never triggers: the MIX's
  3-hour return never exceeded +0.5% at step 12 in any of the six
  windows, so the signal is too weak that early to distinguish.
- **No per-asset trend trading.** The previous version (EMA 8/32/48 per
  asset, 40% buys, 2% trailing stop) scored practice 1.0292 and mean
  0.9998. It under-captured up-moves because each asset entered late on
  its own signal. Trading the MIX as one position captures the shared
  up-move earlier.
- **No precomputed schedule.** The final window's candles do not exist
  yet, so a replay of the practice window's optimal trades would trade
  at arbitrary prices there. Every decision is a function of the candles
  seen so far only.

## Backtests (my own harness, exact integer ledger per RULES.txt)

Practice window (Dec 1–4, make.fun data): **score 1.0575, final 1.0842
BTC, worst drawdown 2.46%, 3 trades.**

Robustness on five other 72-hour windows of real 15-minute ETH/BTC,
SOL/BTC and RAY/BTC prices (Binance public klines, Nov 15–Dec 8):

| window | score | final | worst DD | trades |
|---|---|---|---|---|
| Nov 15–18 | 1.0044 | 1.0225 | 1.77% | 3 |
| Nov 20–23 | 0.9881 | 0.9952 | 0.72% | 2 |
| Nov 24–27 | 0.9941 | 0.9974 | 0.33% | 2 |
| Nov 28–Dec 1 | 1.0014 | 1.0119 | 1.04% | 3 |
| Dec 5–8 | 0.9779 | 1.0122 | 3.39% | 6 |

Mean score **1.0039** across all six windows, worst 0.9779, 3 of 6
windows above 1.0. Reference points: hold = 1.0000; buy-and-hold equal
MIX = 1.0544 practice but mean 0.9824 / worst 0.9307; the previous EMA
trend bot = 1.0292 practice, mean 0.9998, worst 0.9781; practice median
entry = 1.0366; practice DP optimum (unattainable causally) = 1.4295.

Two things to state plainly:

1. The edge is narrow and mostly defensive: this bot beats holding
   (mean 1.0039 vs 1.0000) and beats buy-and-hold (0.9824) because the
   guard and the staged entry keep the worst window near 0.98 instead
   of 0.93, while the MIX entry still captures most of the practice
   up-move (final 1.084 vs MIX 1.081). In a down window it can only
   lose less, not profit: Nov 20–23 scores 0.9881 on a 33% scout that
   never got its MIX confirmation.
2. Parameters sit on a plateau, not a peak: all GUARD=3% configs in the
   sweep (CONFIRM 1–2, ENTER_N 24–48, threshold 0–0.2%) score within
   0.0005 of each other on the mean (1.0034–1.0039) and within 0.001 on
   practice. Nothing in the bot is tuned to a single window.

## Determinism and limits

Standard library only; no clock, no randomness, no network, no model
calls. The same candles always give the same decisions by construction
(all state is a pure function of the lines seen so far; ranking ties
break on asset name). It answers every line, including a malformed one
(with `hold`), writes nothing to stderr, handles missing candles, and
exits on end of input. A run is 864 lines and far inside the 300 s wall
budget. Before submitting, run the two-run byte-identical decision-log
check and the empty/malformed/gappy-feed checks on the shipped file.
