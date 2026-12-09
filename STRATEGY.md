# STRATEGY.md — BTC Ledger minimal-exposure bot (version a)

## What the bot does

A causal trader for ETH, SOL and RAY quoted in BTC, on 15-minute
candles. It starts with 1 BTC of paper money, answers each candle line
with exactly one decision (`hold`, or `buy` with a `pct` of total
holdings), and never uses a candle it has not seen yet.

The core idea is the opposite of the earlier bots: instead of trading
through the window and paying drawdown for it, this bot barely trades
at all. It holds BTC for the first 276 steps, then makes exactly one
buy — 20% of the best 48-candle asset — and holds that position to the
end. The score is final BTC x (1 - worst drawdown), so the whole design
is about keeping the worst drawdown near zero while still making the
one filled trade the rules need for prize eligibility.

## The signal

The bot tracks each asset's log closes for a 48-candle momentum
ranking, and nothing else.

- **Hold (steps 0–275).** Answer `hold` to every candle. No position,
  no drawdown, no fees. The equity curve is flat at 1 BTC.
- **Rank (step 276, first line).** Rank the three assets by their
  48-candle (12-hour) log return, computed from closes through the
  previous complete step so all three assets are known. The best asset
  is the target. The ranking uses the same `ranked(48)` measure as the
  earlier bots, so the pick is the strongest recent asset, not a guess.
- **Buy (step 276, target asset's line).** Buy 20% of total holdings
  of the target asset. The order fills at the next step's open, which
  is legal: only a decision on the last step (287) never fills.
- **Hold to the end (steps 277–287).** No sells, no second entry, no
  guard. The position rides the last 12 steps to the end of the window
  and is valued at the final close.

## Why one trade, and why step 276

Every family tested over 240+ configurations trades return for
drawdown on a near-linear line: more exposure buys more upside in
trend windows and pays for it in down windows. The 20%-at-step-276
shape is the floor end of that line. Buying at step 276 leaves only 12
candles of exposure, so the worst case is bounded by what 20% of
holdings can do in 3 hours — about 0.7% in the worst tested window.
Buying earlier (step 228, the version tested as "b") scores higher on
the practice window (1.0113) but gives back the floor advantage
(14-window worst 0.9883), because 48 more candles of exposure is 48
more chances to be wrong. Buying and immediately selling (version "c")
is steadier on the Binance windows but scores lower on practice
(0.9906) and pays a second fee for nothing.

## Backtest

Practice window (Dec 1–4, make.fun data), exact integer ledger per
`RULES.txt`: **score 0.9931, final 0.9974, drawdown 0.43%, 1 trade**
(the practice-window pick is ETH). Across thirteen further 72-hour
windows of real 15-minute prices (Oct 15 – Dec 5): mean 0.9973, worst
0.9930, 2 of 14 windows above 1.0. All 14 windows together: mean
0.9970, worst 0.9930 — the highest floor and the highest mean of any
version tested. Compare the raymr bot it replaces: practice 0.9959,
14-window mean 0.9962, worst 0.9886. This bot is better on mean
(+0.0008) and on the worst window (+0.0044), and worse on the practice
window (−0.0028): it trades the ceiling for the floor on purpose.

## Safety

Same hardening as the earlier bots: reject `op <= 0` (a zero open used
to crash the buy fill with ZeroDivisionError and fail the whole run);
no environment-variable reads; timestamps coerced with `int()`; the
per-line body wrapped in try/except (one bad line answers hold instead
of exiting early); a pending order is cleared unconditionally when
the asset's next line arrives (a missing candle cannot wedge it
forever); and the ranking is taken once and stored, so a repeated line at step
276 cannot re-rank or double-order.
