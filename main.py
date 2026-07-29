"""
IMAX Ticket Alert — Render Background Worker
=============================================
Polls Fandango for ticket availability and texts you via Twilio.
Runs forever on Render's free tier as a Background Worker.

ENV VARS (set in Render dashboard):
  TWILIO_ACCOUNT_SID
  TWILIO_AUTH_TOKEN
  TWILIO_FROM_NUMBER   (your Twilio number, e.g. +1234567890)
  YOUR_PHONE_NUMBER    (your cell, e.g. +1234567890)
  POLL_INTERVAL        (seconds between checks, default 60)
"""

import requests
import json
import time
import os
import sys
from datetime import datetime

# ============================================================
# CONFIG FROM ENV VARS
# ============================================================

TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
YOUR_PHONE_NUMBER = os.environ.get("YOUR_PHONE_NUMBER", "")
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL", "60"))

# ============================================================
# WATCHLIST — Edit this to add/remove movies
# ============================================================
# Find Fandango movie IDs from URLs:
#   https://www.fandango.com/godzilla-minus-zero-2026-243973/movie-overview
#                                                    ^^^^^^ = fandango_id

WATCHLIST = [
    {
        "name": "Godzilla Minus Zero",
        "fandango_id": "243973",
        "fandango_slug": "godzilla-minus-zero-2026",
        "theater_zip": "10023",  # Lincoln Square area
        "formats": ["IMAX"],
    },
    {
        "name": "Dune: Part Three (IMAX 70mm)",
        "fandango_id": "245188",
        "fandango_slug": "dune-part-three-the-imax-70mm-experience-2026",
        "theater_zip": "10023",
        "formats": ["IMAX 70mm", "IMAX"],
    },
    # Add more:
    # {
    #     "name": "Next Nolan",
    #     "fandango_id": "XXXXXX",
    #     "fandango_slug": "movie-slug-year",
    #     "theater_zip": "10023",
    #     "formats": ["IMAX 70mm"],
    # },
]

# ============================================================
# STATE — tracks what we've already alerted on
# ============================================================

STATE_FILE = "/tmp/alert_state.json"


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"alerted": []}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


# ============================================================
# FANDANGO CHECKER
# ============================================================

def check_fandango_page(movie):
    """
    Check the Fandango movie page for signs that tickets are on sale.
    Returns True if tickets appear available, False otherwise.
    """
    slug = movie["fandango_slug"]
    fid = movie["fandango_id"]
    url = f"https://www.fandango.com/{slug}-{fid}/movie-overview"

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        page_text = resp.text.lower()

        # Signals that tickets are NOT yet available
        not_available = [
            "know when tickets go on sale",
            "we'll notify you when tickets",
            "notify me",
        ]

        # Signals that tickets ARE available
        available = [
            "get tickets",
            "buy tickets",
            "select a showtime",
            "add to cart",
            "choose a showtime",
        ]

        has_not_available = any(s in page_text for s in not_available)
        has_available = any(s in page_text for s in available)

        if has_available and not has_not_available:
            return True

        return False

    except Exception as e:
        print(f"  [ERROR] {movie['name']}: {e}")
        return False


def check_fandango_api(movie):
    """
    Try Fandango's showtime API for the movie near the target zip.
    """
    fid = movie["fandango_id"]
    url = f"https://www.fandango.com/napi/mingresso/v1/movies/{fid}/showtimes"

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "application/json",
        "Referer": "https://www.fandango.com/",
    }

    params = {
        "zipCode": movie.get("theater_zip", "10023"),
        "radius": "10",
    }

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            showtimes = data.get("showtimes", data.get("theaters", []))
            if showtimes:
                return True
        return False
    except Exception:
        return False


# ============================================================
# SMS
# ============================================================

def send_sms(message):
    """Send SMS via Twilio REST API (no SDK needed)."""
    url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"

    data = {
        "To": YOUR_PHONE_NUMBER,
        "From": TWILIO_FROM_NUMBER,
        "Body": message,
    }

    resp = requests.post(url, data=data, auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN))

    if resp.status_code in (200, 201):
        print(f"  [SMS SENT] {message[:60]}...")
    else:
        print(f"  [SMS ERROR] {resp.status_code}: {resp.text[:200]}")


# ============================================================
# MAIN LOOP
# ============================================================

def check_all():
    state = load_state()
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n[{now}] Checking {len(WATCHLIST)} movie(s)...")

    for movie in WATCHLIST:
        key = movie["fandango_id"]
        print(f"  {movie['name']}...", end=" ")

        if key in state["alerted"]:
            print("(already alerted)")
            continue

        # Try both methods
        api_hit = check_fandango_api(movie)
        page_hit = check_fandango_page(movie)

        if api_hit or page_hit:
            print("🎬 TICKETS DETECTED!")
            slug = movie["fandango_slug"]
            fid = movie["fandango_id"]

            msg = (
                f"🎬 TICKETS LIVE: {movie['name']}\n"
                f"BUY NOW: https://www.fandango.com/{slug}-{fid}/movie-overview\n"
                f"AMC: https://www.amctheatres.com\n"
                f"Detected: {now}"
            )
            send_sms(msg)

            state["alerted"].append(key)
            save_state(state)
        else:
            print("not yet")


def main():
    # Validate env vars
    missing = []
    if not TWILIO_ACCOUNT_SID:
        missing.append("TWILIO_ACCOUNT_SID")
    if not TWILIO_AUTH_TOKEN:
        missing.append("TWILIO_AUTH_TOKEN")
    if not TWILIO_FROM_NUMBER:
        missing.append("TWILIO_FROM_NUMBER")
    if not YOUR_PHONE_NUMBER:
        missing.append("YOUR_PHONE_NUMBER")

    if missing:
        print(f"ERROR: Missing env vars: {', '.join(missing)}")
        print("Set these in your Render dashboard under Environment.")
        sys.exit(1)

    print(f"IMAX Ticket Alert starting...")
    print(f"Polling every {POLL_INTERVAL}s")
    print(f"Watching {len(WATCHLIST)} movie(s)")
    print(f"Will text: {YOUR_PHONE_NUMBER}")
    print("-" * 40)

    # Send startup confirmation
    send_sms("✅ IMAX Ticket Alert is running! I'll text you when tickets drop.")

    while True:
        try:
            check_all()
        except Exception as e:
            print(f"  [ERROR] Unhandled: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
