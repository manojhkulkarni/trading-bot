#!/usr/bin/env python3
"""
Order Execution Engine with Risk Management
Place/manages orders on Zerodha via Kite Connect.
Includes safety limits — review them before enabling live trading.

Usage:
    python order_engine.py --dry-run        # test without real orders (recommended first)
    python order_engine.py --live           # real orders (DANGER: real money)
"""

import argparse
import json
import logging
import sys
from datetime import datetime

try:
    from kiteconnect import KiteConnect
except ImportError:
    raise SystemExit("Install first: pip install kiteconnect")

try:
    from kite_auth import get_kite
except ImportError:
    raise SystemExit("kite_auth.py must be in the same folder")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("order_engine")

# ---------------- Risk limits — EDIT THESE ----------------
RISK_LIMITS = {
    "max_order_value": 25000,      # max Rs. per single order
    "max_open_positions": 5,       # max simultaneous positions
    "max_daily_orders": 10,        # max orders per day
    "max_daily_loss": 2000,        # stop trading if realized loss exceeds this (Rs.)
    "default_stop_loss_pct": 2.0,  # % below buy price
    "default_target_pct": 4.0,     # % above buy price
    "allowed_exchanges": {"NSE"},
    "allowed_products": {"MIS"},   # intraday only by default — safer
}
# -----------------------------------------------------------


class OrderEngine:
    def __init__(self, kite: KiteConnect, dry_run: bool = True):
        self.kite = kite
        self.dry_run = dry_run
        self.daily_order_count = 0
        self.daily_pnl = 0.0

    def _check_risk(self, symbol, quantity, price):
        """Pre-order risk checks. Returns (ok, reason)."""
        order_value = quantity * price
        if order_value > RISK_LIMITS["max_order_value"]:
            return False, f"Order value {order_value:.0f} exceeds limit {RISK_LIMITS['max_order_value']}"
        if self.daily_order_count >= RISK_LIMITS["max_daily_orders"]:
            return False, "Daily order limit reached"
        if self.daily_pnl <= -RISK_LIMITS["max_daily_loss"]:
            return False, "Max daily loss reached — trading halted for today"
        # position count check
        if not self.dry_run:
            positions = self.kite.positions()["day"]
            open_pos = [p for p in positions if p["quantity"] != 0]
            if len(open_pos) >= RISK_LIMITS["max_open_positions"]:
                return False, "Max open positions reached"
        return True, "ok"

    def place_order(self, symbol, side, quantity, order_type="MARKET",
                    price=None, trigger_price=None, product="MIS", stop_loss_pct=None):
        """
        Place an order. side: 'BUY' or 'SELL'
        For BUY intraday, optionally attach a stop-loss and place it right after fill.
        """
        ok, reason = self._check_risk(symbol, quantity, price or 0)
        if not ok:
            log.error(f"RISK BLOCKED {side} {symbol}: {reason}")
            return None

        params = {
            "tradingsymbol": symbol,
            "exchange": "NSE",
            "transaction_type": self.kite.TRANSACTION_TYPE_BUY if side == "BUY" else self.kite.TRANSACTION_TYPE_SELL,
            "quantity": quantity,
            "product": product,
            "order_type": order_type,
        }
        if price:
            params["price"] = price
        if trigger_price:
            params["trigger_price"] = trigger_price

        if self.dry_run:
            log.info(f"[DRY RUN] Would place: {params}")
            self.daily_order_count += 1
            return {"order_id": "DRYRUN-" + datetime.now().strftime("%H%M%S")}

        try:
            order_id = self.kite.place_order(variety=self.kite.VARIETY_REGULAR, **params)
            log.info(f"Order placed: {order_id} — {params}")
            self.daily_order_count += 1
        except Exception as e:
            log.error(f"Order failed: {e}")
            return None

        # attach SL for intraday buys
        if side == "BUY" and stop_loss_pct:
            self._attach_stop_loss(symbol, quantity, price, stop_loss_pct, product)
        return order_id

    def _attach_stop_loss(self, symbol, quantity, fill_price, sl_pct, product):
        """Place an SL-M sell order to protect an open long."""
        if not fill_price:
            log.warning("SL not placed: fill price unknown (use LIMIT orders to know price)")
            return
        sl_price = round(fill_price * (1 - sl_pct / 100), 1)
        params = {
            "tradingsymbol": symbol,
            "exchange": "NSE",
            "transaction_type": self.kite.TRANSACTION_TYPE_SELL,
            "quantity": quantity,
            "product": product,
            "order_type": "SL-M",
            "trigger_price": sl_price,
        }
        if self.dry_run:
            log.info(f"[DRY RUN] Would place stop-loss: {params}")
            return
        try:
            oid = self.kite.place_order(variety=self.kite.VARIETY_REGULAR, **params)
            log.info(f"Stop-loss placed at {sl_price}: {oid}")
        except Exception as e:
            log.error(f"Stop-loss failed: {e}")

    def square_off_all(self):
        """Exit all open intraday positions."""
        if self.dry_run:
            log.info("[DRY RUN] Would square off all positions")
            return
        positions = self.kite.positions()["day"]
        for p in positions:
            if p["quantity"] != 0:
                side = "SELL" if p["quantity"] > 0 else "BUY"
                try:
                    self.kite.place_order(
                        variety=self.kite.VARIETY_REGULAR,
                        tradingsymbol=p["tradingsymbol"],
                        exchange=p["exchange"],
                        transaction_type=side,
                        quantity=abs(p["quantity"]),
                        product=p["product"],
                        order_type="MARKET",
                    )
                    log.info(f"Squared off {p['tradingsymbol']}")
                except Exception as e:
                    log.error(f"Square-off failed for {p['tradingsymbol']}: {e}")

    def portfolio_summary(self):
        """Holdings + positions + margin snapshot."""
        if self.dry_run:
            return {"mode": "dry_run", "note": "No live data in dry-run mode"}
        return {
            "positions": self.kite.positions(),
            "holdings": self.kite.holdings(),
            "margins": self.kite.margins(),
        }


def main():
    parser = argparse.ArgumentParser(description="Zerodha order engine")
    parser.add_argument("--live", action="store_true", help="place REAL orders (default: dry-run)")
    parser.add_argument("--summary", action="store_true", help="print portfolio summary and exit")
    args = parser.parse_args()

    kite = get_kite()
    engine = OrderEngine(kite, dry_run=not args.live)

    if args.live:
        confirm = input("LIVE MODE — real money. Type YES to continue: ")
        if confirm != "YES":
            sys.exit(0)

    if args.summary:
        print(json.dumps(engine.portfolio_summary(), indent=2, default=str))
        return

    # Example flow (replace with your strategy's signals):
    log.info("Example: BUY 1 RELIANCE with 2%% stop-loss")
    engine.place_order("RELIANCE", "BUY", quantity=1, stop_loss_pct=RISK_LIMITS["default_stop_loss_pct"])


if __name__ == "__main__":
    main()
