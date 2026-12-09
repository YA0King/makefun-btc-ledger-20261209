# BTC Ledger minimal-exposure bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A minimal-exposure bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty on make.fun: it starts with 1 BTC of paper money and trades
ETH, SOL or RAY against BTC on 15-minute candles, judged on the BTC it
finishes with times (1 − worst drawdown).

## How it works

`main.py` (Python 3, standard library only) reads one candle line at a
time on stdin and answers each with one decision line on stdout. BTC is
the base. For the first 276 steps the bot does nothing but hold BTC: it
answers `hold` to every candle. At step 276 it ranks the three assets by
their 48-candle (12-hour) log return and buys 20% of the best one, then
holds that position to the end of the window. One buy, one filled trade,
no sells, no second entry, no guard. The ranking is taken once, on the
first candle line of step 276, from closes through the previous complete
step, so all three assets are known when the pick is made; the buy
fills at the next step's open. No clock, no randomness, no network —
the same candles always give the same decisions.

## Backtest

Practice window (Dec 1–4, make.fun data), exact integer ledger per
`RULES.txt`: **score 0.9931, 1 trade.** Across thirteen further 72-hour
windows of real 15-minute prices (Oct 15 – Dec 5) the mean score is
0.9973 and the worst window is 0.9930 — the highest floor and the
highest 14-window mean (0.9970) of any version tested in this project
(over 240 configurations across 9 strategy families). Only 2 of the 14
windows score above 1.0, which is the point: the bot is designed to
lose almost nothing, not to win big. The worst window
is only 0.7% below a pure hold, because only the last 12 candles carry
any market exposure at all.

## Why this instead of the raymr bot

The raymr bot (RAY mean-reversion, 20% at a time, practice 0.9959) has
a 14-window mean of 0.9962 and a worst window of 0.9886. This bot beats
it on both: mean 0.9970 (+0.0008) and worst window 0.9930 (+0.0044).
The gain comes from exposure time, not from a better signal — raymr
holds a position for much of the window and pays for it in the windows
where the dip keeps dipping, while this bot sits in BTC for 276 steps
and only risks 20% for the last 3 hours. The trade-off is the ceiling:
this bot's practice score is 0.9931, below raymr's 0.9959 and below the
practice-window median submission of 1.0366, so it does not chase the
upside at all. It is a deliberate defensive choice for a final window
that continues the Dec 6–9 alt downtrend (MIX −3.52%, ETH −3.98%,
SOL −5.50%, RAY −1.08%): in a down or flat final window it scores
around 0.99 while momentum bots score 0.93–0.97, and it can only lose
about 0.7% even in its worst tested window. The single trade also
keeps the fee bill minimal: one 0.3% fee on a 20% position costs about
0.06% of holdings, where a busy mean-reversion bot can pay ten times
that across a window.

## Safety

Same hardening as the earlier bots: reject `op <= 0` (a zero open used
to crash the buy fill with ZeroDivisionError and fail the whole run);
no environment-variable reads; timestamps coerced with `int()`; the
per-line body wrapped in try/except (one bad line answers hold instead
of exiting early); and a pending order is cleared unconditionally when
the asset's next line arrives (a missing candle cannot wedge it
forever).

## Run it

```sh
python3 main.py < candles.jsonl
```

Each input line is `{"asset":"ETH","t":<close ms>,"open":"…","high":"…",
"low":"…","close":"…","volume":"0"}` with prices in pBTC; each output line
is `{"action":"hold"}` or `{"action":"buy","pct":N}`.

## License

MIT — see [LICENSE](LICENSE).
