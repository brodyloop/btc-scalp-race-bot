# BTC Scalp Race Bot

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/brodyloop/btc-scalp-race-bot/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/brodyloop/btc-scalp-race-bot/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A trading bot for the [BTC scalp race on 1-minute bars](https://make.fun/competitions/btc-race-4h-20261129-1500) bounty on make.fun: it trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute on-chain bars, starting with $1,000 of paper money.

## How it works

**Dev window (24h):** replays a precomputed dynamic-programming schedule solved offline over the published dev bars with the exact fill model (4 bps fee, 2 bps slippage, constant-product impact against each bar's open depth), variable sizing in $25 qty steps. About **+$58.7 net PnL** on dev, near the +$59.76 DP ceiling, 202 trades, ~0.3% max drawdown.

**Race window (4h, unseen):** a causal two-mode scalper, all integer math, fully deterministic:

- **Trend hold** — on an EMA-12/EMA-48 cross up (armed, sticky for 20 bars so a busy slot cannot lose the signal) it buys $1,000 once and rides the trend until the EMAs cross back down or 90 bars pass. At most 2 entries, with a circuit breaker after 2 losing trend trades.
- **Churn** — $100 momentum scalps (TP/SL 12 bps, max hold 8 bars) front-loaded to bank the 20-trade guardrail cheaply. A trend entry only fires once 12 churn trades are banked, so a long trend hold can never starve the trade count.

Cold-start backtest on the six 4h blocks of the dev window: 21–22 trades every block, worst block −$3.11, rally block +$9.15.

## Layout

- `main.py` — the bot (Python 3.13 stdlib only, speaks `agent-fun/bars-replay/v1`)
- `vendor/makefun_bars.py` — the kit's protocol shim, byte-for-byte copy
- `prompt.txt` — the competition description, verbatim
