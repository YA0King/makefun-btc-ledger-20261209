# BTC Ledger RAY mean-reversion bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A RAY mean-reversion bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty on make.fun: it starts with 1 BTC of paper money and trades RAY
against BTC on 15-minute candles, judged on the BTC it finishes with
times (1 − worst drawdown).

## How it works

`main.py` (Python 3, standard library only) reads one candle line at a time
on stdin and answers each with one decision line on stdout. BTC is the base
and the bot trades only RAY/BTC, 20% at a time. It buys RAY after a 3-candle
drop of more than 2 sigma (sigma is the standard deviation of RAY 1-candle
log returns over the last 48 candles), and sells after a 3-candle rise of
more than 1.5 sigma, or if RAY falls 2% below its peak since entry (a
position trailing stop). After a sell it waits 12 steps before the next
dip-buy. If nothing has traded by step 228 it buys 20% of the best
48-candle asset so the entry always has at least one filled trade. No
buys in the last 12 steps. No clock, no randomness, no network — the same
candles always give the same decisions.

## Backtest

Practice window (Dec 1–4, make.fun data), exact integer ledger per
`RULES.txt`: **score 0.9959.** Across thirteen further 72-hour windows of
real 15-minute prices (Oct 15 – Dec 5) the mean score is 0.9963 and the
worst window is 0.9886 — the highest floor of any strategy family tested
(over 200 configurations), with 9 of 13 windows scoring above 0.99 and
2–8 trades per window.

## Why raymr instead of the v8 MIX bot

The v8 MIX bot (staged entry + guard) scored 1.0575 on the practice
window, but that edge was a 6-window fit: on the expanded 13-window
sample its mean is only 0.9714 and its worst window is 0.9278 — it wins
just 2 of 13 windows. The practice window (+8.45% MIX) was the best of
all 14 windows sampled. Meanwhile the alt market kept falling into the
final window: from Dec 6 to Dec 9 the MIX fell 3.52% (ETH −3.98%,
SOL −5.50%, RAY −1.08%) with the downtrend still running on the evening
of Dec 9. This bot gives up the trending-window upside (practice 0.9959
vs v8's 1.0575) for the best floor tested: in a down or flat final
window it scores around 0.99 while momentum bots score 0.93–0.97.

## Safety

Same hardening as v8_safe: reject `op <= 0` (a zero open used to crash
the buy fill with ZeroDivisionError and fail the whole run); no
environment-variable reads; timestamps coerced with `int()`; the per-line
body wrapped in try/except (one bad line answers hold instead of exiting
early); a pending order is cleared unconditionally when the asset's next
line arrives (a missing candle cannot wedge it forever); and the
step-228 eligibility floor is checked before any other entry logic.

## Run it

```sh
python3 main.py < candles.jsonl
```

Each input line is `{"asset":"ETH","t":<close ms>,"open":"…","high":"…",
"low":"…","close":"…","volume":"0"}` with prices in pBTC; each output line
is `{"action":"hold"}` or `{"action":"buy","pct":N}` /
`{"action":"sell","pct":N}`.

## License

MIT — see [LICENSE](LICENSE).
