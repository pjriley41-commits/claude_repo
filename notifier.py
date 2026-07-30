"""
Sends a formatted alert to a Discord channel via an Incoming Webhook.
"""

import requests


def _fmt_time(iso_str):
    # Just show HH:MM for readability in the alert
    return iso_str[11:16] if len(iso_str) >= 16 else iso_str


def send_discord_alert(webhook_url, ticker, signal):
    if not webhook_url:
        print(f"[notifier] No webhook configured, skipping alert for {ticker}: {signal}")
        return

    arrow = "🟢⬆️" if signal["direction"] == "up" else "🔴⬇️"

    embed = {
        "title": f"{arrow} {ticker}: Move → Exhaustion → Continuation (intraday)",
        "color": 3066993 if signal["direction"] == "up" else 15158332,
        "fields": [
            {"name": "Direction", "value": signal["direction"].upper(), "inline": True},
            {"name": "Impulse move", "value": f"{signal['move_pct']}% ({_fmt_time(signal['move_start_time'])} → {_fmt_time(signal['move_end_time'])} ET)", "inline": False},
            {"name": "Exhaustion window", "value": f"{signal['exhaustion_bars']} bars ({_fmt_time(signal['exhaustion_start_time'])} → {_fmt_time(signal['exhaustion_end_time'])} ET)", "inline": False},
            {"name": "Breakout", "value": f"{_fmt_time(signal['breakout_time'])} ET @ {signal['breakout_close']} ({signal['breakout_volume_mult']}x avg volume)", "inline": False},
        ],
        "footer": {"text": "Heuristic signal from free/delayed data -- verify before acting, especially with leverage."},
    }

    payload = {"embeds": [embed]}

    try:
        resp = requests.post(webhook_url, json=payload, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"[notifier] Failed to send alert for {ticker}: {e}")
