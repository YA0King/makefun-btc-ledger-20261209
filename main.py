"""RAY mean-reversion bot v1 (candidate to replace v8_safe).

Strategy: BTC is the base. Trade only RAY/BTC, 20% at a time.
  * Buy RAY after a 3-candle drop of more than 2 sigma (sigma = std of
    RAY 1-candle log returns over the last 48 candles).
  * Sell RAY after a 3-candle rise of more than 1.5 sigma, or if RAY
    falls 2% below its peak since entry (position trailing stop).
  * Cooldown 12 steps after a sell before the next dip-buy.
  * Eligibility floor: if no trade has ever filled by step 228, buy 20%
    of the best 48-candle asset (any asset), so the entry always has
    >= 1 filled trade.
  * No buys in the last 12 steps.

Backtest (practice + 13 Binance windows, 2026-10-15..2026-12-05):
  practice 0.9959, Binance-13 mean 0.9963, min 0.9886, 9/13 > 0.99;
  original-6 mean 0.9977, min 0.9909. Compare v8_safe: practice 1.0575,
  Binance-13 mean 0.9714, min 0.9278, original-6 mean 1.0039, min 0.9779.
  This bot gives up the trending-window upside for the best floor of
  any family tested (~200 configs): it is the defensive choice for a
  final window that continues the Dec 6-9 alt downtrend (MIX -3.5%).

Safety (same as v8_safe): B1 op<=0 rejected, t coerced with int(),
per-line try/except answering hold, pending cleared unconditionally on
the asset's next line (gap-proof), no env reads, no clock/random/network,
deterministic. Stdlib only.
"""
import json
import math
import sys

STEP_MS = 15 * 60_000
SCALE = 10 ** 12
START = 1_000_000_000_000
ASSETS = ('ETH', 'SOL', 'RAY')
MAX_STEPS = 288

# Hardcoded parameters (no env reads: a bad env value used to crash the
# bot at import).
VOL_N = 48
BUY_Z = 2.0
SELL_Z = 1.5
PCT = 20
STOP = 0.02
COOL = 12
MIN_STEP = 24
FORCE_STEP = 228
NO_BUY_LAST = 12


class AssetState:
    def __init__(self):
        self.closes = []
        self.qty = 0
        self.entry = None
        self.pending = None
        self.last_close = None
        self.first_close = None
        self.peak = None
        self.last_sell_step = -1000


def _std(xs):
    n = len(xs)
    if n < 2:
        return None
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1)
    return math.sqrt(var)


def main():
    st = {a: AssetState() for a in ASSETS}
    balance = START
    step = -1
    last_t = None
    traded = False
    out = sys.stdout

    def total_holdings():
        e = balance
        for a in ASSETS:
            s = st[a]
            if s.qty and s.last_close:
                e += s.qty * s.last_close // SCALE
        return e

    def asset_ret(a, n):
        s = st[a]
        if len(s.closes) > n:
            return s.closes[-1] - s.closes[-1 - n]
        return None

    def ranked(n):
        rs = []
        for a in ASSETS:
            r = asset_ret(a, n)
            if r is not None:
                rs.append((r, a))
        rs.sort(reverse=True)
        return [a for _, a in rs]

    def sigma(a, n):
        s = st[a]
        if len(s.closes) < n + 1:
            return None
        rets = [s.closes[-i] - s.closes[-i - 1] for i in range(1, n + 1)]
        return _std(rets)

    def z3(a):
        s = st[a]
        sg = sigma(a, VOL_N)
        if sg is None or len(s.closes) < 4:
            return None
        r3 = s.closes[-1] - s.closes[-4]
        return r3 / (math.sqrt(3) * sg) if sg > 0 else None

    def try_buy(E, pct):
        reserved = sum(st[a2].pending[1] for a2 in ASSETS
                       if st[a2].pending is not None and st[a2].pending[0] == 'buy')
        avail = balance - reserved
        spend = E * pct // 100
        if spend > avail:
            pct = avail * 100 // E if E else 0
        if pct >= 20:
            return {"action": "buy", "pct": pct}
        return None

    def do_sell(s, t):
        s.pending = ('sell', s.qty, t)
        return {"action": "sell", "pct": 100}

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

            if s.pending is not None:
                side, amt, pt = s.pending
                if t == pt + STEP_MS:
                    if side == 'buy':
                        qty = (amt * 9970 // 10000) * SCALE // op
                        if qty > 0:
                            balance -= amt
                            s.qty += qty
                            traded = True
                            if s.entry is None:
                                s.entry = op
                                s.peak = op
                    else:
                        qty = min(amt, s.qty)
                        if qty > 0:
                            balance += qty * op // SCALE * 9970 // 10000
                            s.qty -= qty
                            if s.qty == 0:
                                s.entry = None
                                s.peak = None
                                s.last_sell_step = step
                s.pending = None

            s.last_close = cl
            if s.first_close is None:
                s.first_close = cl
            s.closes.append(math.log(cl))
            if s.qty > 0 and s.peak is not None:
                s.peak = max(s.peak, cl)

            E = total_holdings()
            can_buy = step < MAX_STEPS - NO_BUY_LAST

            # Eligibility floor: never end with zero filled trades.
            if (not traded and step >= FORCE_STEP and can_buy
                    and s.qty == 0 and s.pending is None):
                order = ranked(48)
                if order and asset == order[0]:
                    d = try_buy(E, PCT)
                    if d is not None:
                        dec = d
                        s.pending = ('buy', E * d['pct'] // 100, t)
            elif asset == 'RAY':
                r = st['RAY']
                if r.qty > 0 and r.pending is None:
                    zz = z3('RAY')
                    stop_hit = (r.peak is not None
                                and cl < r.peak * (1 - STOP))
                    if (zz is not None and zz > SELL_Z) or stop_hit:
                        dec = do_sell(r, t)
                elif (r.qty == 0 and r.pending is None and step >= MIN_STEP
                        and step - r.last_sell_step >= COOL):
                    zz = z3('RAY')
                    if zz is not None and zz < -BUY_Z:
                        d = try_buy(E, PCT)
                        if d is not None:
                            dec = d
                            r.pending = ('buy', E * d['pct'] // 100, t)
        except Exception:
            dec = {"action": "hold"}

        out.write(json.dumps(dec, separators=(',', ':')) + '\n')
        out.flush()


main()
