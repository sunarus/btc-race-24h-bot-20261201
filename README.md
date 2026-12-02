# BTC 24h race bot

Long-only bot trading Coinbase Wrapped BTC (`CBBTC`) against USDC on 1-minute
on-chain bars, for make.fun `btc-race-24h-20261201-1800`.

## Strategy

Volatility-filtered Donchian breakout:

- Buy when the close breaks strictly above the highest of the previous 60
  closes, and only when ATR(14) is above 5 bps of the close.
- Buys with all available cash (capped by the weight room), at most one order
  per bar, max slippage 100 bps, minimum notional 1 USDC.
- Exits the whole position on a trailing stop 100 bps below the highest
  close since entry.
- Gap-safe: a repeated bar (same close time) is ignored, never double-counted.
- Integer arithmetic only, standard library only, fully deterministic.

## Entrypoint

`main.py` (Python 3.13), speaking protocol `agent-fun/bars-replay/v1`
through the vendored shim in `vendor/makefun_bars.py`.

## Grade locally

From the competition kit directory:

```sh
grade-local --driver process
```
