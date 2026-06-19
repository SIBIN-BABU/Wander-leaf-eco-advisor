#!/usr/bin/env python3
"""
Diagnostic: does the Travelpayouts flight API return live fares on THIS machine?

Run from the project root (with your .env present):

    conda activate rasa
    cd "/path/to/chatbot design using Rasa"
    python scripts/check_flight_api.py

It (1) loads TRAVELPAYOUTS_TOKEN from .env, (2) resolves a few city names to
IATA codes via the free autocomplete API, and (3) queries cheapest cached fares
for several routes/months. Empty results for a given route are NORMAL for the
free 'prices_for_dates' endpoint (it only holds cached prices for routes/dates
that have recently been searched on Aviasales).
"""
import os
import sys
from datetime import date, timedelta

import requests

# --- load token from .env (simple parser; ignores quotes/comments) ----------
def load_env(path=".env"):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()
TOKEN = os.getenv("TRAVELPAYOUTS_TOKEN", "")
if not TOKEN:
    sys.exit("No TRAVELPAYOUTS_TOKEN found in .env — paste your token there first.")
print(f"Token loaded: {TOKEN[:6]}…\n")

AUTO = "https://autocomplete.travelpayouts.com/places2"
PRICES = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"


def resolve(term):
    """Resolve a free-text place to (code, type) via autocomplete."""
    try:
        r = requests.get(AUTO, params={"term": term, "locale": "en"}, timeout=10)
        r.raise_for_status()
        data = r.json() or []
        if data:
            top = data[0]
            return top.get("code", ""), top.get("type", "")
    except Exception as e:  # noqa: BLE001
        print(f"  autocomplete error for {term!r}: {e}")
    return "", ""


print("== 1) Place resolution (autocomplete) ==")
for place in ["Berlin", "Delhi", "Toronto", "germany", "canada", "Lisbon"]:
    code, kind = resolve(place)
    print(f"  {place:10} -> code={code or '—':4} type={kind or '—'}")

print("\n== 2) Live cached fares (prices_for_dates) ==")
month = (date.today() + timedelta(days=30)).strftime("%Y-%m")
routes = [("BER", "LIS"), ("DEL", "BKK"), ("LON", "BCN"),
          ("BER", "ROM"), ("DEL", "DPS"), ("PAR", "CPH")]
for o, d in routes:
    try:
        r = requests.get(PRICES, params={
            "origin": o, "destination": d, "departure_at": month,
            "currency": "eur", "sorting": "price", "limit": 3,
            "one_way": "true", "token": TOKEN}, timeout=15)
        rows = r.json().get("data", []) if r.ok else []
        if rows:
            best = min(rows, key=lambda x: x.get("price", 1e12))
            print(f"  {o}->{d} [{month}] status {r.status_code}: "
                  f"€{best.get('price')} {best.get('airline')} dep {best.get('departure_at','')[:10]}")
        else:
            print(f"  {o}->{d} [{month}] status {r.status_code}: no cached price (try another month/route)")
    except Exception as e:  # noqa: BLE001
        print(f"  {o}->{d}: request error: {e}")

print("\nDone. If you see € prices above, the integration works end-to-end.")
print("If a route shows 'no cached price', that route/date simply isn't cached "
      "by the free API right now — the bot still links to live results.")
