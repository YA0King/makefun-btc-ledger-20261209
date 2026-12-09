"""Minimal-exposure qualification bot (version a).

Strategy: hold BTC for almost the whole window. At step 276 buy 20% of
the asset with the best 48-candle log return and hold it to the end of
the window. Exactly one filled trade, so the entry is prize-eligible,
and only the last 12 candles carry any market exposure.

Why this shape: the score is final BTC x (1 - worst drawdown), and every
family tested over 240+ configurations trades return for drawdown on a
near-linear line. This bot takes the floor end of that line on purpose.
Holding BTC for the first 276 steps keeps the score glued near 1.0 in
any regime; the single 20% position in the last 12 steps can only move
the final BTC by a fraction of one percent either way. Backtest over the
practice window plus 13 further 72-hour windows of real 15-minute
prices (Oct 15 - Dec 5): practice 0.9931, 14-window mean 0.9970, worst
window 0.9930 - the highest floor and the highest mean of any version
tested. It gives up the trending-window upside (the practice-window
median submission is 1.0366, which this bot does not reach) for the
smallest worst case: in a down or flat final window it scores around
0.99 while momentum bots score 0.93-0.97. This is the defensive choice
for a final window that continues the Dec 6-9 alt downtrend (MIX -3.52%).

Mechanics: the ranking is taken once, on the first candle line of step
276, from closes through the previous complete step (all three assets
known then), so the pick is the best 48-candle asset at that point. The
buy order fills at the next step's open. No sells, no second entry, no
guard - the position simply rides the last 12 steps to the end.

Safety (same as the earlier bots): op<=0 rejected, t coerced with int(),
per-line try/except answering hold, pending cleared unconditionally on
the asset's next line (a missing candle cannot wedge it forever), no
environment reads, no clock/random/network, deterministic. Standard
library only. Parameters hardcoded.
"""
import json
import math
import sys

STEP_MS = 15 * 60_000
SCALE = 10 ** 12
START = 1_000_000_000_000
ASSETS = ('ETH', 'SOL', 'RAY')
TARGET_STEP = 276
RANK_N = 48
PCT = 20


class AssetState:
    def __init__(self):
        self.closes = []
        self.qty = 0
        self.pending = None
        self.last_close = None


def main():
    st = {a: AssetState() for a in ASSETS}
    balance = START
    step = -1
    last_t = None
    target_asset = None
    ordered = False
    out = sys.stdout

    def total_holdings():
        e = balance
        for a in ASSETS:
            s = st[a]
            if s.qty and s.last_close:
                e += s.qty * s.last_close // SCALE
        return e

    def ranked(n):
        rs = []
        for a in ASSETS:
            s = st[a]
            if len(s.closes) > n:
                rs.append((s.closes[-1] - s.closes[-1 - n], a))
        rs.sort(reverse=True)
        return [a for _, a in rs]

    for raw in sys.stdin.buffer:
        line = raw.decode('utf-8', 'replace').rstrip('\r\n')
        try:
            c = json.loads(line)
            asset = c['asset']
            t = int(c['t'])
            op = int(c['open'])
            cl = int(c['close'])
            if asset not in st or op <= 0 or cl <= 0:
                raise ValueError('bad line')
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue

        s = st[asset]
        dec = {"action": "hold"}
        try:
            if last_t is None or t != last_t:
                step += 1
                last_t = t

            # Rank once, on the first line of the target step, from closes
            # through the previous step (all three assets known then).
            if step == TARGET_STEP and target_asset is None:
                order = ranked(RANK_N)
                if order:
                    target_asset = order[0]

            if s.pending is not None:
                side, amt, pt = s.pending
                if t == pt + STEP_MS:
                    if side == 'buy':
                        qty = (amt * 9970 // 10000) * SCALE // op
                        if qty > 0:
                            balance -= amt
                            s.qty += qty
                s.pending = None

            s.last_close = cl
            s.closes.append(math.log(cl))

            if (not ordered and step == TARGET_STEP and asset == target_asset
                    and s.pending is None):
                E = total_holdings()
                spend = E * PCT // 100
                if spend <= balance:
                    dec = {"action": "buy", "pct": PCT}
                    s.pending = ('buy', spend, t)
                    ordered = True
        except Exception:
            dec = {"action": "hold"}

        out.write(json.dumps(dec, separators=(',', ':')) + '\n')
        out.flush()


main()
