# BTC Ledger trend bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/YA0King/makefun-btc-ledger-20261209/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A causal trend-following bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty on make.fun: it starts with 1 BTC of paper money and trades ETH,
SOL and RAY against BTC on 15-minute candles, judged on the BTC it finishes
with times (1 − worst drawdown).

## How it works

`main.py` (Python 3, standard library only) reads one candle line at a time
on stdin and answers each with one decision line on stdout. Per asset it
tracks log-price EMAs (8 / 32 / 48 candles) and buys 40% of total holdings
on a confirmed multi-hour uptrend; it sells on a 2% trailing stop, a trend
break, or a hard 3% stop. A 2% portfolio drawdown guard forces it flat,
and it waits 16 steps after an exit before re-buying the same asset. No
clock, no randomness, no network — the same candles always give the same
decisions. See [STRATEGY.md](STRATEGY.md) for the full description and
backtest results.

## Backtest

Practice window (Dec 1–4, make.fun data), exact integer ledger per
`RULES.txt`: **score 1.0292, final 1.0466 BTC, worst drawdown 1.66%,
8 trades.** Across five further 72-hour windows of real 15-minute prices
the mean score is 0.9998 (worst 0.9781). Details in
[STRATEGY.md](STRATEGY.md).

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
