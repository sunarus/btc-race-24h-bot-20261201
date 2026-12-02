"""Volatility-filtered Donchian breakout bot for the BTC 24h race.

Long-only CBBTC bot: buys a breakout above the 60-bar high of closes when
ATR(14) is above 5 bps of the close, and exits on a 100 bps trailing stop
below the highest close since entry. Integer arithmetic only, standard
library only, fully deterministic.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
DONCHIAN_LOOKBACK = 60
ATR_LOOKBACK = 14
ENTRY_FILTER_BPS = 5
TRAILING_STOP_BPS = 100
MAX_SLIPPAGE_BPS = 100
MIN_NOTIONAL = 1_000_000  # 1 USDC, in quote units
BPS = 10_000


class Bot:
    """Rolling state for the breakout strategy."""

    def __init__(self):
        self.closes = []  # closes seen so far, at most 60
        self.true_ranges = []  # true ranges seen so far, at most 14
        self.prev_close = None  # close of the last bar actually processed
        self.last_t = None  # close time of the last bar actually processed
        self.entry_close = None  # close of the bar on which we entered
        self.highest_close = None  # highest close since entry

    def on_batch(self, state, batch):
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []

        t = int(bar["t"])
        close = int(bar["c"])
        high = int(bar["h"])
        low = int(bar["l"])

        # Gap handling: a repeated bar (same close time) is the harness
        # re-sending the symbol's latest bar for a minute with no bar.
        # Ignore it entirely: no double-counted close, no zero true range.
        if t == self.last_t:
            return []

        # True range against the previous close (first bar: high - low).
        if self.prev_close is None:
            true_range = high - low
        else:
            true_range = max(
                high - low,
                abs(high - self.prev_close),
                abs(low - self.prev_close),
            )
        self.true_ranges.append(true_range)
        if len(self.true_ranges) > ATR_LOOKBACK:
            self.true_ranges.pop(0)

        orders = []
        if not state.warming_up:
            position = state.positions.get(SYMBOL)
            if position is None or position.qty == 0:
                # Flat: no trailing stop to track.
                self.highest_close = None
                if (
                    len(self.closes) >= DONCHIAN_LOOKBACK
                    and len(self.true_ranges) >= ATR_LOOKBACK
                ):
                    donchian_high = max(self.closes[-DONCHIAN_LOOKBACK:])
                    atr = sum(self.true_ranges[-ATR_LOOKBACK:]) // ATR_LOOKBACK
                    if close > donchian_high and atr * BPS > close * ENTRY_FILTER_BPS:
                        notional = min(state.cash, state.weight_room(SYMBOL))
                        if notional >= MIN_NOTIONAL:
                            orders.append(
                                {
                                    "side": "buy",
                                    "symbol": SYMBOL,
                                    "notional_quote_units": notional,
                                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                                }
                            )
                            self.entry_close = close
            else:
                # Holding: maintain the highest close since entry.
                if self.highest_close is None:
                    entry = self.entry_close if self.entry_close is not None else close
                    self.highest_close = entry if entry > close else close
                elif close > self.highest_close:
                    self.highest_close = close
                # Trailing stop: more than 100 bps below the highest close.
                if close * BPS < self.highest_close * (BPS - TRAILING_STOP_BPS):
                    orders.append(
                        {
                            "side": "sell",
                            "symbol": SYMBOL,
                            "qty": position.qty,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        }
                    )

        # Record this bar only after deciding, so the Donchian high above is
        # always the maximum of the closes BEFORE this bar.
        self.closes.append(close)
        if len(self.closes) > DONCHIAN_LOOKBACK:
            self.closes.pop(0)
        self.prev_close = close
        self.last_t = t
        return orders


BOT = Bot()
makefun_bars.run(BOT.on_batch)
