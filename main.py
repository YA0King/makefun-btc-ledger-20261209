"""Strategy v8: staged MIX entry + guard, with the v7 bugs fixed.

Design (all causal, stdlib only, deterministic):
  * Scout: at step SCOUT_STEP buy 33% of the asset with the best
    SCOUT_N-candle return. This guarantees >= 1 filled trade (the rules
    need one for prize eligibility) with only 1/3 of holdings at risk.
  * Stage A: when the MIX ENTER_N-candle log return exceeds ENTER_THR
    (step >= ENTER_MIN), buy 33% of each of the best assets that has no
    position yet, up to 2 holdings total.
  * Stage B: once 2 assets are held, buy the remaining asset (33%) when
    the MIX makes a new high. Staging the entry means a crash right after
    the first signal only hits part of the book.
  * Guard: while any position is held, if the MIX index falls GUARD
    below its running peak for CONFIRM consecutive steps, sell EVERYTHING
    (a global exiting flag sells each asset on its own line; unlike the
    old bhx, this really does sell all three). The guard never fires
    while flat, so it cannot lock the bot out of ever trading (the v7
    bug that left W2/W3 with zero trades).
  * Re-entry: after a guard exit, wait REENTRY_COOL steps, then stage A
    again on a new MIX high plus confirmation; stage B on the next new
    high. If no buy has ever filled by FORCE_STEP, buy a 33% scout in
    the best recent asset (eligibility floor).
  * No buys in the last NO_BUY_LAST steps.
"""
import json
import math
import os
import sys

STEP_MS = 15 * 60_000
SCALE = 10 ** 12
START = 1_000_000_000_000
ASSETS = ('ETH', 'SOL', 'RAY')


def _env(name, default, cast):
    return cast(os.environ.get(name, default))


BUY_PCT = _env('BUY_PCT', 33, int)
GUARD = _env('GUARD', 0.03, float)
CONFIRM = _env('CONFIRM', 2, int)
ENTER_N = _env('ENTER_N', 48, int)
ENTER_THR = _env('ENTER_THR', 0.002, float)
ENTER_MIN = _env('ENTER_MIN', 48, int)
SCOUT_STEP = _env('SCOUT_STEP', 12, int)
SCOUT_N = _env('SCOUT_N', 12, int)
REENTRY_COOL = _env('REENTRY_COOL', 0, int)
FORCE_STEP = _env('FORCE_STEP', 228, int)
NO_BUY_LAST = _env('NO_BUY_LAST', 12, int)
MAX_STEPS = 288


class AssetState:
    def __init__(self):
        self.closes = []
        self.qty = 0
        self.entry = None
        self.pending = None
        self.last_close = None
        self.first_close = None


def main():
    st = {a: AssetState() for a in ASSETS}
    balance = START
    step = -1
    last_t = None
    mix_peak = None
    mix_hist = []
    mix_done_step = -1
    exited = False
    exiting = False
    exit_step = -1
    reentry_step = -1       # step on which a re-entry buy was decided
    below_count = 0
    traded = False
    scout_done = False
    out = sys.stdout

    def total_holdings():
        e = balance
        for a in ASSETS:
            s = st[a]
            if s.qty and s.last_close:
                e += s.qty * s.last_close // SCALE
        return e

    def mix_index():
        vals = []
        for a in ASSETS:
            s = st[a]
            if s.first_close and s.last_close:
                vals.append(s.last_close / s.first_close)
        return sum(vals) / len(vals) if vals else None

    def mix_ret(n):
        if len(mix_hist) > n:
            return math.log(mix_hist[-1] / mix_hist[-1 - n])
        return None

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

    def held_count():
        return sum(1 for a in ASSETS
                   if st[a].qty > 0 or (st[a].pending is not None
                                        and st[a].pending[0] == 'buy'))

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

    def buy_best(E, t, n, want, exclude_held=True):
        """Buy the best `want` assets by n-candle return that have no
        position (and no pending buy). Returns a decision for this line's
        asset if it is one of them, else None."""
        order = ranked(n)
        targets = []
        for a in order:
            if len(targets) >= want:
                break
            if exclude_held and (st[a].qty > 0 or (st[a].pending is not None
                                                   and st[a].pending[0] == 'buy')):
                continue
            targets.append(a)
        return targets

    for raw in sys.stdin.buffer:
        line = raw.decode('utf-8', 'replace').rstrip('\r\n')
        try:
            c = json.loads(line)
            asset = c['asset']
            t = c['t']
            op = int(c['open'])
            cl = int(c['close'])
            if asset not in st or type(t) is not int or cl <= 0:
                raise ValueError('bad line')
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue

        s = st[asset]
        if last_t is None or t != last_t:
            step += 1
            last_t = t
        # A re-entry buy decided last step takes effect from this step:
        # until then the whole re-entry step stays in the exited branch
        # so all three lines buy under the same staging.
        if exited and reentry_step >= 0 and step > reentry_step:
            exited = False
            reentry_step = -1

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
                else:
                    qty = min(amt, s.qty)
                    if qty > 0:
                        balance += qty * op // SCALE * 9970 // 10000
                        s.qty -= qty
                        if s.qty == 0:
                            s.entry = None
            s.pending = None

        s.last_close = cl
        if s.first_close is None:
            s.first_close = cl
        s.closes.append(math.log(cl))

        if asset == 'RAY' and mix_done_step != step:
            mi = mix_index()
            if mi is not None:
                mix_hist.append(mi)
                mix_done_step = step
                mix_peak = mi if mix_peak is None else max(mix_peak, mi)

        E = total_holdings()
        mi_now = mix_hist[-1] if mix_hist else None
        holding = held_count() > 0 or any(st[a].qty > 0 for a in ASSETS)

        # Guard: only while holding positions. Fires after CONFIRM
        # consecutive steps with the MIX GUARD below its running peak.
        dec = {"action": "hold"}
        if holding and not exited and not exiting and mi_now is not None and mix_peak is not None:
            below = mi_now < mix_peak * (1 - GUARD)
            if asset == 'RAY':
                below_count = below_count + 1 if below else 0
            if below_count >= CONFIRM:
                exiting = True
                below_count = 0

        if exiting:
            if s.qty > 0 and s.pending is None:
                dec = do_sell(s, t)
            still = any(st[a].qty > 0 or st[a].pending is not None
                        for a in ASSETS)
            if not still:
                exiting = False
                exited = True
                exit_step = step
        else:
            can_buy = step < MAX_STEPS - NO_BUY_LAST
            if exited:
                # Re-entry: new MIX high + confirmation + cooldown.
                if (can_buy and mi_now is not None and mix_peak is not None
                        and mi_now >= mix_peak and step >= exit_step + REENTRY_COOL):
                    r = mix_ret(ENTER_N)
                    if r is not None and r > ENTER_THR:
                        targets = buy_best(E, t, ENTER_N, 2 - held_count())
                        if asset in targets:
                            d = try_buy(E, BUY_PCT)
                            if d is not None:
                                dec = d
                                s.pending = ('buy', E * d['pct'] // 100, t)
                                reentry_step = step
            else:
                if (not scout_done and step == SCOUT_STEP and s.qty == 0
                        and s.pending is None):
                    order = ranked(SCOUT_N)
                    if order and asset == order[0]:
                        d = try_buy(E, BUY_PCT)
                        if d is not None:
                            dec = d
                            s.pending = ('buy', E * d['pct'] // 100, t)
                            scout_done = True
                elif (not traded and step >= FORCE_STEP and can_buy
                        and s.qty == 0 and s.pending is None):
                    order = ranked(ENTER_N)
                    if order and asset == order[0]:
                        d = try_buy(E, BUY_PCT)
                        if d is not None:
                            dec = d
                            s.pending = ('buy', E * d['pct'] // 100, t)
                elif can_buy and step >= ENTER_MIN:
                    held = held_count()
                    r = mix_ret(ENTER_N)
                    if held < 2 and r is not None and r > ENTER_THR:
                        targets = buy_best(E, t, ENTER_N, 2 - held)
                        if asset in targets:
                            d = try_buy(E, BUY_PCT)
                            if d is not None:
                                dec = d
                                s.pending = ('buy', E * d['pct'] // 100, t)
                    elif (held == 2 and mi_now is not None and mix_peak is not None
                            and mi_now >= mix_peak and r is not None and r > ENTER_THR):
                        targets = buy_best(E, t, ENTER_N, 1)
                        if asset in targets:
                            d = try_buy(E, BUY_PCT)
                            if d is not None:
                                dec = d
                                s.pending = ('buy', E * d['pct'] // 100, t)

        out.write(json.dumps(dec, separators=(',', ':')) + '\n')
        out.flush()


main()
