"""
Continuous scanner loop. Run this as a long-lived process (foreground,
background, or as a systemd service -- see README for both a laptop and a
VPS setup).

Behavior:
- Sleeps through nights/weekends/holidays, waking up periodically to check
  whether the market is open.
- During market hours, wakes up just after each 5-minute bar closes, pulls
  fresh intraday data, runs the pattern detector on every ticker, and sends
  a Discord alert for any new signal.
- Persists a small state.json so restarts don't cause duplicate alerts for
  a signal already sent.
"""

import datetime
import json
import os
import time

import config
import data
import detector
from notifier import send_discord_alert

STATE_PATH = os.path.join(os.path.dirname(__file__), config.STATE_FILE)


def load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_state(state):
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)


def prune_state(state):
    cutoff = datetime.datetime.now(data.NY_TZ) - datetime.timedelta(days=config.STATE_PRUNE_DAYS)
    kept = {}
    for key, val in state.items():
        try:
            ts_part = key.split(":", 1)[1].rsplit(":", 1)[0]
            ts = datetime.datetime.fromisoformat(ts_part)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=data.NY_TZ)
            if ts >= cutoff:
                kept[key] = val
        except Exception:
            kept[key] = val  # keep anything we can't parse, rather than losing it
    return kept


def scan_once(state):
    histories = data.fetch_intraday_history()
    if not histories:
        print("[loop] No usable intraday data this cycle (too early in session or fetch issue).")
        return state

    new_alerts = 0
    for ticker, df in histories.items():
        try:
            signal = detector.detect_pattern(df)
        except Exception as e:
            print(f"[loop] Error detecting pattern for {ticker}: {e}")
            continue

        if not signal:
            continue

        key = f"{ticker}:{signal['breakout_time']}:{signal['direction']}"
        if state.get(key):
            continue

        print(f"[loop] Signal: {ticker} {signal}")
        send_discord_alert(config.DISCORD_WEBHOOK_URL, ticker, signal)
        state[key] = True
        new_alerts += 1

    if new_alerts:
        state = prune_state(state)
        save_state(state)

    print(f"[loop] Scanned {len(histories)} tickers, {new_alerts} new alert(s).")
    return state


def seconds_until_next_bar(now_ny):
    interval = config.BAR_INTERVAL_MINUTES
    minute_bucket = (now_ny.minute // interval + 1) * interval
    next_bar = now_ny.replace(second=0, microsecond=0)
    if minute_bucket >= 60:
        next_bar = next_bar.replace(minute=0) + datetime.timedelta(hours=1)
    else:
        next_bar = next_bar.replace(minute=minute_bucket)
    # small buffer so the bar's data has actually landed upstream by the time we fetch
    next_bar += datetime.timedelta(seconds=25)
    return max((next_bar - now_ny).total_seconds(), 15)


def main():
    print("[loop] Intraday scanner starting up.")
    state = load_state()

    while True:
        now_ny = datetime.datetime.now(data.NY_TZ)
        open_now, market_open, market_close = data.is_market_open(now_ny)

        if not open_now:
            print(f"[loop] {now_ny.strftime('%Y-%m-%d %H:%M %Z')} -- market closed, sleeping 5 min.")
            time.sleep(300)
            continue

        try:
            state = scan_once(state)
        except Exception as e:
            print(f"[loop] Unexpected error during scan cycle: {e}")

        now_ny = datetime.datetime.now(data.NY_TZ)
        sleep_s = seconds_until_next_bar(now_ny)
        time.sleep(sleep_s)


if __name__ == "__main__":
    main()
