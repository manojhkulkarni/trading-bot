#!/usr/bin/env python3
"""
Kite Connect Authentication Helper
Run this locally on your machine to get an access token.

Setup steps (one-time):
1. Create a Kite Connect app at https://developers.kite.trade/apps/create
   (costs Rs. 2000/month for the API subscription)
2. Set the Redirect URL to http://127.0.0.1:5000/login
3. Note your API key and API secret
4. pip install kiteconnect pyotp

Usage:
    python kite_auth.py
    -> Opens browser, you log in, token is saved to kite_token.json
"""

import json
import os
from datetime import datetime

try:
    from kiteconnect import KiteConnect
except ImportError:
    raise SystemExit("Install first: pip install kiteconnect")

CREDENTIALS_FILE = "kite_credentials.json"   # {api_key, api_secret}
TOKEN_FILE = "kite_token.json"               # {access_token, generated_at}


def save_credentials(api_key, api_secret):
    with open(CREDENTIALS_FILE, "w") as f:
        json.dump({"api_key": api_key, "api_secret": api_secret}, f)
    print(f"Credentials saved to {CREDENTIALS_FILE}")


def load_credentials():
    if not os.path.exists(CREDENTIALS_FILE):
        api_key = input("Enter your API key: ").strip()
        api_secret = input("Enter your API secret: ").strip()
        save_credentials(api_key, api_secret)
    with open(CREDENTIALS_FILE) as f:
        return json.load(f)


def generate_session():
    """Interactive login flow. Run this once every morning (tokens expire daily)."""
    creds = load_credentials()
    kite = KiteConnect(api_key=creds["api_key"])

    login_url = kite.login_url()
    print("\n1. Open this URL in your browser and log in:")
    print(f"   {login_url}")
    print("\n2. After login, you'll be redirected to a URL like:")
    print("   http://127.0.0.1:5000/login?request_token=XXXX&status=success")
    request_token = input("\n3. Paste the request_token here: ").strip()

    try:
        data = kite.generate_session(request_token, api_secret=creds["api_secret"])
        access_token = data["access_token"]
    except Exception as e:
        raise SystemExit(f"Failed to generate session: {e}")

    with open(TOKEN_FILE, "w") as f:
        json.dump({"access_token": access_token,
                   "generated_at": datetime.now().isoformat()}, f)

    kite.set_access_token(access_token)
    profile = kite.profile()
    print(f"\nSuccess! Logged in as: {profile.get('user_name')}")
    print(f"Access token saved to {TOKEN_FILE} (valid until ~6 AM tomorrow).")


def get_kite():
    """Load a ready-to-use KiteConnect client. Call this from your bot."""
    if not os.path.exists(TOKEN_FILE):
        raise SystemExit("No token found. Run: python kite_auth.py (generate_session)")
    with open(TOKEN_FILE) as f:
        tok = json.load(f)
    creds = load_credentials()
    kite = KiteConnect(api_key=creds["api_key"])
    kite.set_access_token(tok["access_token"])
    try:
        kite.profile()  # validate token
    except Exception:
        raise SystemExit("Token expired. Run: python kite_auth.py to re-login.")
    return kite


if __name__ == "__main__":
    generate_session()
