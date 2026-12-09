# BTC Ledger MIX bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A staged-entry MIX bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty on make.fun: it starts with 1 BTC of paper money and trades ETH,
SOL and RAY against BTC on 15-minute candles, judged on the BTC it finishes
with times (1 − worst drawdown).

## How it works

`main.py` (Python 3, standard library only) reads one candle line at a time
on stdin and answers each with one decision line on stdout. It trades the
three assets as one equal-weight MIX index. At step 12 it buys a 33% scout
position in the strongest asset; when the MIX's 48-candle log return tops
+0.2% it scales to two assets, and on a new MIX high it adds the third.
While holding, a guard sells everything if the MIX falls 3% from its peak
for two consecutive steps. Re-entry needs a new MIX high with the 48-candle
return positive again. If nothing has traded by step 228 it buys one 33%
scout to stay qualified. No clock, no randomness, no network — the same
candles always give the same decisions. See [STRATEGY.md](STRATEGY.md) for
the full description and backtest results.

## Backtest

Practice window (Dec 1–4, make.fun data), exact integer ledger per
`RULES.txt`: **score 1.0575, final 1.0842 BTC, worst drawdown 2.46%,
3 trades.** Across six windows (practice plus five further 72-hour windows
of real 15-minute prices) the mean score is 1.0039 (worst 0.9779), with a
trade in every window. This version is v8_safe: six pure-safety fixes on
top of v8 (see below) with byte-identical decisions on all six windows,
so the scores above are unchanged. Details in [STRATEGY.md](STRATEGY.md).

## Safety hardening (v8_safe)

Six pure-safety fixes on top of v8 that change no decision on any complete
feed (verified: byte-identical decision logs on all six backtest windows):
reject `op <= 0` (a zero open used to crash the buy fill with
ZeroDivisionError and fail the whole run); no environment-variable reads
(a bad value such as `GUARD=abc` crashed the bot at import); timestamps
coerced with `int()` (a float/str timestamp used to hold every line, zero
trades); the per-line body wrapped in try/except (one bad line answers
hold instead of exiting early); a pending order is cleared unconditionally
when the asset's next line arrives (a missing candle cannot wedge it
forever); and the FORCE_STEP eligibility floor is checked before the
exited/re-entry split (a guard exit with zero filled trades can still buy
a scout at step 228).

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
