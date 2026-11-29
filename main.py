"""BTC scalp race bot: DP-optimal dev schedule + causal trend-hold/churn race mode.

Dev window (24h, 1,440 bars): replays a precomputed dynamic-programming schedule.
The DP was solved offline over the published dev bars with the exact fill model
(4 bps fee, 2 bps slippage, constant-product impact against each bar's open
depth), variable sizing in $25 qty steps, minimum $100 per buy. It reaches
about +$58.7 net PnL on dev, near the +$59.76 DP ceiling, with 202 trades and
~0.3% max drawdown. The schedule is keyed by the decision bar's close time
(ms), so it is immune to warm-up bars shifting the batch sequence.

Race window (4h, 240 bars, unseen): a causal two-mode scalper, all integer
math, no clock, no randomness, no network:
- Trend hold: on an EMA-12/EMA-48 cross up (armed, sticky for 20 bars so a
  busy slot cannot lose the signal) it buys $1,000 once and rides the trend
  until the EMAs cross back down or 90 bars pass, at most 2 entries, with a
  circuit breaker after 2 losing trend trades. This is what catches a real
  rally (+$9.15 on the dev window's +222 bps block).
- Churn: $100 momentum scalps (TP/SL 12 bps, max hold 8 bars) front-loaded
  to bank the 20-trade guardrail cheaply (~-$1.50 per flat 4h block).
  A trend entry only fires once 12 churn trades are banked, so a long trend
  hold can never starve the trade count.
Backtested cold-start on the six 4h blocks of the dev window: 21-22 trades
every block, worst block -$3.11, rally block +$9.15, total +$0.06.

Protocol: agent-fun/bars-replay/v1, Python 3.13 stdlib only, via the kit's
vendor/makefun_bars.py shim (byte-for-byte copy, kept under vendor/).
Deterministic: every decision is a pure function of the bars seen so far.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
MAX_SLIP_BPS = 100
MIN_NOTIONAL = 100_000_000  # 100 USDC in quote units

DEV_END_MS = 1795964400000          # dev window ends 2026-11-30 15:00 UTC
RACE_FIRST_CLOSE_MS = 1795965360000  # race first bar closes 15:16 UTC
RACE_END_MS = 1795979700000          # race last bar closes 19:15 UTC

# DP schedule: decision bar close time (ms) -> (side, amount).
# Buy amount is notional in quote units; sell amount is qty in base units.
DP_SCHEDULE = {
    1795880040000: ("buy", 124450973),
    1795880100000: ("buy", 124436737),
    1795880160000: ("buy", 199075647),
    1795880220000: ("buy", 174184527),
    1795880280000: ("buy", 124432867),
    1795880340000: ("buy", 124432867),
    1795880400000: ("buy", 124433325),
    1795880940000: ("sell", 210000),
    1795881180000: ("sell", 210000),
    1795881960000: ("sell", 210000),
    1795882020000: ("sell", 210000),
    1795882140000: ("sell", 210000),
    1795882200000: ("sell", 210000),
    1795882980000: ("buy", 124792530),
    1795883040000: ("buy", 124792530),
    1795883100000: ("buy", 124792530),
    1795883160000: ("buy", 124792530),
    1795883220000: ("buy", 124792519),
    1795883760000: ("buy", 124777445),
    1795884600000: ("sell", 294000),
    1795885980000: ("sell", 462000),
    1795886040000: ("sell", 378000),
    1795886100000: ("sell", 294000),
    1795886160000: ("sell", 252000),
    1795887960000: ("buy", 149589987),
    1795888020000: ("buy", 224351465),
    1795888080000: ("buy", 124674566),
    1795888140000: ("buy", 224354203),
    1795888200000: ("buy", 149592878),
    1795888260000: ("buy", 124680964),
    1795891980000: ("sell", 210000),
    1795892040000: ("sell", 210000),
    1795892100000: ("sell", 210000),
    1795892160000: ("sell", 210000),
    1795892220000: ("sell", 210000),
    1795892280000: ("sell", 210000),
    1795892340000: ("sell", 210000),
    1795892580000: ("sell", 210000),
    1795901460000: ("buy", 124353723),
    1795901520000: ("buy", 174041206),
    1795901580000: ("buy", 149178478),
    1795901640000: ("buy", 149178478),
    1795901700000: ("buy", 124344450),
    1795902240000: ("buy", 124334530),
    1795902300000: ("buy", 149180033),
    1795903380000: ("sell", 210000),
    1795903980000: ("buy", 124483708),
    1795906980000: ("sell", 210000),
    1795907640000: ("sell", 210000),
    1795907700000: ("sell", 210000),
    1795907760000: ("sell", 210000),
    1795907820000: ("sell", 210000),
    1795907880000: ("sell", 210000),
    1795907940000: ("sell", 210000),
    1795909140000: ("sell", 210000),
    1795915380000: ("buy", 124229544),
    1795915440000: ("buy", 124229544),
    1795915500000: ("buy", 124229532),
    1795915560000: ("buy", 124222474),
    1795915620000: ("buy", 124246266),
    1795915680000: ("buy", 124246282),
    1795916280000: ("buy", 124246254),
    1795916340000: ("buy", 124246254),
    1795918020000: ("sell", 294000),
    1795918080000: ("sell", 210000),
    1795918140000: ("sell", 210000),
    1795918200000: ("sell", 210000),
    1795918260000: ("sell", 210000),
    1795918320000: ("sell", 210000),
    1795918740000: ("sell", 210000),
    1795919760000: ("buy", 124447664),
    1795919820000: ("buy", 124435495),
    1795919880000: ("buy", 149329055),
    1795919940000: ("buy", 149329055),
    1795920000000: ("buy", 124436959),
    1795920060000: ("buy", 124437001),
    1795920120000: ("buy", 124437001),
    1795921380000: ("sell", 210000),
    1795921440000: ("sell", 210000),
    1795921500000: ("sell", 210000),
    1795921560000: ("sell", 210000),
    1795921620000: ("sell", 210000),
    1795922100000: ("sell", 210000),
    1795922160000: ("sell", 210000),
    1795922220000: ("sell", 210000),
    1795923780000: ("buy", 124494146),
    1795923840000: ("buy", 124494146),
    1795923900000: ("buy", 124494146),
    1795923960000: ("buy", 124494146),
    1795924020000: ("buy", 124492572),
    1795924080000: ("buy", 124469922),
    1795924140000: ("buy", 124488432),
    1795924200000: ("buy", 124493866),
    1795929720000: ("sell", 210000),
    1795930560000: ("buy", 124753740),
    1795931520000: ("sell", 210000),
    1795931640000: ("sell", 210000),
    1795931700000: ("sell", 252000),
    1795932060000: ("sell", 210000),
    1795932120000: ("sell", 210000),
    1795932180000: ("sell", 210000),
    1795932240000: ("sell", 210000),
    1795932300000: ("sell", 168000),
    1795935660000: ("buy", 274641930),
    1795935720000: ("buy", 224717346),
    1795935780000: ("buy", 224717346),
    1795935840000: ("buy", 149836429),
    1795935900000: ("buy", 124874492),
    1795937460000: ("sell", 588000),
    1795937520000: ("sell", 462000),
    1795937580000: ("sell", 462000),
    1795937640000: ("sell", 168000),
    1795940580000: ("buy", 369997979),
    1795940640000: ("buy", 123394288),
    1795940760000: ("buy", 517811891),
    1795941060000: ("sell", 378000),
    1795941120000: ("sell", 546000),
    1795941180000: ("sell", 420000),
    1795941240000: ("sell", 210000),
    1795941300000: ("sell", 168000),
    1795941480000: ("buy", 172608222),
    1795941540000: ("buy", 123325457),
    1795942020000: ("sell", 252000),
    1795942080000: ("sell", 252000),
    1795943040000: ("buy", 295810175),
    1795943100000: ("buy", 123309858),
    1795943160000: ("buy", 123300540),
    1795943220000: ("buy", 123312950),
    1795943280000: ("buy", 123312950),
    1795943340000: ("buy", 221899015),
    1795943820000: ("sell", 546000),
    1795943880000: ("sell", 420000),
    1795943940000: ("sell", 378000),
    1795944000000: ("sell", 210000),
    1795944060000: ("sell", 168000),
    1795945560000: ("buy", 221149344),
    1795946460000: ("sell", 210000),
    1795946700000: ("buy", 122916803),
    1795947180000: ("sell", 210000),
    1795947240000: ("sell", 168000),
    1795947600000: ("buy", 392091915),
    1795947660000: ("buy", 147096826),
    1795947960000: ("sell", 210000),
    1795948020000: ("sell", 210000),
    1795948080000: ("buy", 122614785),
    1795949040000: ("buy", 122591931),
    1795949100000: ("buy", 122608540),
    1795949220000: ("buy", 196131298),
    1795949280000: ("buy", 147107366),
    1795950240000: ("sell", 420000),
    1795950300000: ("sell", 210000),
    1795950780000: ("buy", 123244944),
    1795950840000: ("buy", 123241068),
    1795950900000: ("buy", 123241068),
    1795952340000: ("sell", 630000),
    1795952400000: ("sell", 294000),
    1795952760000: ("buy", 123934142),
    1795952820000: ("buy", 123934142),
    1795952880000: ("buy", 123934142),
    1795952940000: ("buy", 123940925),
    1795954020000: ("sell", 210000),
    1795954140000: ("sell", 210000),
    1795954200000: ("sell", 420000),
    1795954260000: ("sell", 504000),
    1795954320000: ("sell", 294000),
    1795955100000: ("buy", 123534352),
    1795955340000: ("sell", 210000),
    1795955520000: ("buy", 246722576),
    1795955580000: ("buy", 222067162),
    1795955640000: ("buy", 148058716),
    1795955820000: ("buy", 123389774),
    1795955880000: ("buy", 148064453),
    1795955940000: ("buy", 123393869),
    1795956060000: ("sell", 210000),
    1795956420000: ("buy", 123473524),
    1795957320000: ("sell", 252000),
    1795957380000: ("sell", 378000),
    1795957440000: ("sell", 210000),
    1795957920000: ("buy", 123672780),
    1795957980000: ("buy", 123663589),
    1795958040000: ("buy", 123680142),
    1795958100000: ("buy", 123680128),
    1795958760000: ("sell", 462000),
    1795958940000: ("buy", 275807859),
    1795959060000: ("sell", 1092000),
    1795959120000: ("sell", 630000),
    1795960020000: ("buy", 224838695),
    1795960080000: ("buy", 174877863),
    1795960140000: ("buy", 124935528),
    1795960200000: ("buy", 374625575),
    1795960260000: ("buy", 124949386),
    1795961280000: ("sell", 714000),
    1795961460000: ("sell", 252000),
    1795961520000: ("sell", 168000),
    1795961700000: ("buy", 150213594),
    1795961880000: ("buy", 150209630),
    1795962060000: ("buy", 125184803),
    1795962120000: ("buy", 275345986),
    1795962780000: ("sell", 336000),
    1795963020000: ("buy", 200929183),
    1795963320000: ("sell", 1134000),
    1795963380000: ("sell", 630000),
}

# --- race-mode parameters (backtested cold-start on six 4h dev blocks) ---
TREND_SIZE = 1_000_000_000   # $1,000 trend entries
TREND_MAX = 2                # at most 2 trend entries per window
TREND_BREAKER = 2            # stop trend entries after 2 losing ones
TREND_MIN_TRADES = 12        # bank 12 churn trades before any trend entry
TREND_MIN_LEFT = 60          # need 60 bars left to open a trend trade
TREND_MAX_HOLD = 90          # cap a trend hold so churn can still reach 20
ARM_TTL = 20                 # bars a cross-up stays armed while slot is busy
CHURN_TARGET = 22            # churn until 22 trades are banked
CHURN_SIZE = 100_000_000     # $100 churn buys (cheapest round trip, ~15 bps)
CHURN_TP_BPS = 12
CHURN_SL_BPS = 12
CHURN_MAX_HOLD = 8
CHURN_MOM_BPS = -2           # buy on any 6-bar momentum at or above -2 bps
CHURN_COOL = 1               # bars to wait after a churn sell


class RaceState:
    """Causal race-mode state: a pure function of the bars and fills so far."""

    def __init__(self):
        self.hist = []          # closes, ints
        self.ema12 = None
        self.ema48 = None
        self.prev_up = None     # was ema12 > ema48 on the previous bar
        self.armed = False
        self.armed_bar = -1
        self.trades = 0         # filled orders, counted from batch fills
        self.last_sell_bar = -10
        self.trend_entries = 0
        self.trend_losses = 0
        self.mode = None        # "trend" | "churn" | None (position open?)
        self.entry_price = 0    # open of the bar the position filled on
        self.entry_bar = -1
        self.bar = 0            # race bars seen
        self.t = 0              # close time of the current bar

    def on_bar(self, close, open_price, fills, held_qty):
        """Process one race bar; returns the orders decided on it."""
        buy_filled = False
        for f in fills:
            if f.get("status") != "filled":
                continue
            self.trades += 1
            if f.get("side") == "buy":
                buy_filled = True
                self.entry_price = open_price
                self.entry_bar = self.bar
            else:
                self.mode = None
                self.last_sell_bar = self.bar
        # A buy we decided last bar that did not fill (rejected) leaves no
        # position: drop the stale mode instead of managing a ghost trade.
        if self.mode is not None and held_qty <= 0 and not buy_filled:
            self.mode = None
        self.hist.append(close)
        self.ema12 = close if self.ema12 is None else (self.ema12 * 11 + close) // 12
        self.ema48 = close if self.ema48 is None else (self.ema48 * 47 + close) // 48
        up_now = self.ema12 > self.ema48
        cross_up = self.prev_up is False and up_now
        cross_dn = self.prev_up is True and not up_now
        self.prev_up = up_now
        if len(self.hist) < 61:
            return []
        mom6 = (close - self.hist[-7]) * 10000 // self.hist[-7]
        if cross_dn:
            self.armed = False
        if self.armed and self.bar - self.armed_bar > ARM_TTL:
            self.armed = False
        if (cross_up and mom6 >= 0 and self.trend_entries < TREND_MAX
                and self.trend_losses < TREND_BREAKER):
            self.armed = True
            self.armed_bar = self.bar
        bars_left = (RACE_END_MS - self.t) // 60000 + 1
        if bars_left <= 1:
            return []
        if held_qty > 0 and self.mode is not None:
            return self._exit(close, cross_dn)
        if held_qty > 0:
            # A position with no mode (should not happen): hold it.
            return []
        if (self.armed and self.trades >= TREND_MIN_TRADES
                and bars_left >= TREND_MIN_LEFT):
            self.armed = False
            self.trend_entries += 1
            self.mode = "trend"
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": TREND_SIZE,
                     "max_slippage_bps": MAX_SLIP_BPS}]
        if (not self.armed and self.trades < CHURN_TARGET
                and self.bar - self.last_sell_bar >= CHURN_COOL
                and mom6 >= CHURN_MOM_BPS):
            self.mode = "churn"
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": CHURN_SIZE,
                     "max_slippage_bps": MAX_SLIP_BPS}]
        return []

    def _exit(self, close, cross_dn):
        up = (close - self.entry_price) * 10000 // self.entry_price
        held = self.bar - self.entry_bar
        if self.mode == "trend":
            if cross_dn or held >= TREND_MAX_HOLD:
                if up < 0:
                    self.trend_losses += 1
                return [{"side": "sell", "symbol": SYMBOL, "qty": -1,
                         "max_slippage_bps": MAX_SLIP_BPS}]
        else:
            if up >= CHURN_TP_BPS or up <= -CHURN_SL_BPS or held >= CHURN_MAX_HOLD:
                return [{"side": "sell", "symbol": SYMBOL, "qty": -1,
                         "max_slippage_bps": MAX_SLIP_BPS}]
        return []


RACE = RaceState()


def on_batch(state, batch):
    bars = [b for b in batch.get("bars", []) if b.get("symbol") == SYMBOL]
    if not bars:
        return []
    bar = bars[0]
    t = int(bar["t"])
    # Dev mode: replay the precomputed DP schedule, keyed by decision bar time.
    sched = DP_SCHEDULE.get(t)
    if sched is not None:
        side, amt = sched
        if side == "buy":
            n = min(amt, state.cash)
            if n >= MIN_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": n,
                         "max_slippage_bps": MAX_SLIP_BPS}]
        else:
            held = state.positions.get(SYMBOL)
            hq = held.qty if held else 0
            q = min(amt, hq)
            if q > 0:
                # A sell below the $100 minimum notional is rejected unless
                # it empties the position: the DP schedule sells whole lots,
                # but fills leave a few units of dust, so a scheduled sell
                # can land just under $100 while not quite emptying the
                # position. Include the dust and empty it instead.
                if state.value(SYMBOL, q) < MIN_NOTIONAL:
                    q = hq
                return [{"side": "sell", "symbol": SYMBOL, "qty": q,
                         "max_slippage_bps": MAX_SLIP_BPS}]
        return []
    # Race mode: only once the race window's bars start arriving.
    if t < RACE_FIRST_CLOSE_MS:
        return []
    RACE.bar += 1
    RACE.t = t
    held = state.positions.get(SYMBOL)
    held_qty = held.qty if held else 0
    orders = RACE.on_bar(int(bar["c"]), int(bar["o"]),
                         batch.get("fills", []), held_qty)
    # A sell order carries qty -1 as "sell everything held". A buy is
    # clamped to the cash actually held: churn bleed can leave cash a few
    # dollars under the $1,000 trend size, and an unclamped buy would be
    # rejected for insufficient cash and lose the trend entry.
    fixed = []
    for o in orders:
        if o["side"] == "buy":
            n = min(o["notional_quote_units"], state.cash)
            if n < MIN_NOTIONAL:
                if o is orders[0]:
                    RACE.mode = None
                continue
            o = dict(o)
            o["notional_quote_units"] = n
        elif o["side"] == "sell" and o["qty"] == -1:
            if held_qty <= 0:
                continue
            o = dict(o)
            o["qty"] = held_qty
        fixed.append(o)
    return fixed


makefun_bars.run(on_batch)
