# Zerodha Trading Bot — Setup Guide

## Files

| File | Purpose |
|------|---------|
| `stock_analysis_framework.py` | Technical indicators (RSI, MACD, Bollinger, MAs) + buy/sell signal scoring |
| `stock_screener.py` | Momentum scanner and criteria-based screening across multiple stocks |
| `options_analyzer.py` | Black-Scholes pricing, iron condor/calendar spread analysis, strategy suggestions |
| `kite_auth.py` | One-time daily login to get your Kite access token |
| `order_engine.py` | Order placement with built-in risk limits (dry-run and live modes) |

## Setup (on your machine)

1. Install Python 3.10+, then:
   ```
   pip install kiteconnect pandas numpy ta scipy
   ```
2. Create a developer app at https://developers.kite.trade/apps/create
   - Redirect URL: `http://127.0.0.1:5000/login`
   - Note: the Kite Connect API costs about Rs. 2,000/month
3. Run `python kite_auth.py` each trading morning (tokens expire daily at ~6 AM)
4. Test everything in dry-run first:
   ```
   python order_engine.py --dry-run
   ```

## Suggested progression

1. **Week 1** — Run analysis/screener scripts on sample data, understand the signals
2. **Week 2** — Get Kite API access, connect live data (no orders yet)
3. **Week 3** — Paper-trade with `order_engine.py --dry-run` on real signals
4. **Week 4+** — If results look good, start live with tiny quantities (1 share) and the risk limits ON

## Important safety notes

- **Start with dry-run mode.** Never skip this step.
- The risk limits in `order_engine.py` (max order value, daily loss cap, stop-losses) are there for a reason — edit them carefully, or don't.
- This is not financial advice. Algorithmic trading can lose money fast, especially intraday with MIS leverage. Only trade capital you can afford to lose.
- Zerodha places historical API rate limits (3 req/sec); the scripts don't yet handle backoff.
- Backtest strategies before trusting the signal scores — the default scoring rules are untested heuristics.
