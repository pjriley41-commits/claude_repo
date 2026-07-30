# Intraday Stock Pattern Alert Scanner (5-minute bars)

Same Move → Exhaustion → Continuation idea as the daily version, rescaled to
5-minute bars so signals can fire same-day. Runs continuously during market
hours and pings Discord when a pattern completes.

## What changed from the daily version
- **Bars instead of days**: move = 3-8 bars (15-40 min), exhaustion = 3-12
  bars (15-60 min), thresholds rescaled down accordingly (`config.py`).
- **Session-aware**: only ever looks at *today's* bars — the overnight gap
  is never treated as part of a move.
- **Continuous polling loop** (`main_loop.py`) instead of a once-daily cron
  job. It wakes up right after each 5-minute bar closes, checks every
  ticker, sleeps until the next one. Sleeps in longer stretches outside
  market hours (nights/weekends/holidays, via `pandas_market_calendars`).
- **This needs something always running** during market hours — a scheduled
  job that fires once a day doesn't fit an intraday pattern. That's the core
  tradeoff: two deployment options below.

## ⚠️ Before you rely on this with leverage
This is a heuristic pattern detector on **free, unofficial, possibly
delayed** data (`yfinance`) — not a backtested strategy, and not financial
advice. 5-minute bars are noisy; false positives are more likely here than
on the daily version. If you're planning to size positions with leverage
off these alerts, treat this as a *screener that tells you where to look*,
not a signal to act on automatically — worth paper-trading the alerts for a
while first to see how the default thresholds actually perform before
trusting them with real size.

---

## Option A: Run on your own computer

Simplest to set up, free, but only works while your machine is on, awake,
and connected — so it won't run while you're at work unless you leave it on.

### Setup
```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env and paste your Discord webhook URL
```

### Run it
```bash
./start_local.sh
```
This starts the scanner in the background and tails its log. On macOS it
uses `caffeinate` to stop the machine from sleeping while it's running (your
screen can still lock, just don't let the laptop go to sleep/close the lid).
On Linux, check your power settings — `start_local.sh` doesn't override
suspend behavior there.

**On Windows**, the simplest path: keep a terminal window open and run
`python main_loop.py` directly (no background/awake handling included for
Windows — set your power plan to "Never sleep" while it's plugged in via
Settings → Power, and don't close the terminal).

To stop it: `pkill -f main_loop.py` (Mac/Linux) or close the terminal
(Windows).

**Reality check**: this option means your laptop needs to be on, plugged
in, connected to the internet, and not asleep for the entire trading day.
If that's not realistic with a day job, use Option B.

---

## Option B: Run on a cheap VPS (recommended if you're away at work)

Runs unattended, 24/7, independent of your laptop. A small VPS (DigitalOcean,
Linode, Vultr, Hetzner) is plenty — this script is lightweight. Budget
roughly $4-6/month for the smallest instance.

### 1. Spin up a VPS
Any provider works. Pick the cheapest Ubuntu 22.04/24.04 instance. You'll
get an IP address and either a root password or an SSH key.

### 2. SSH in and set up Python
```bash
ssh root@your_vps_ip
apt update && apt install -y python3 python3-pip git
```

### 3. Get the code onto the server
Easiest is pushing this project to a GitHub repo (can be private) and
cloning it, or just `scp` the folder up directly:
```bash
# from your own machine
scp -r stock-pattern-alert-intraday root@your_vps_ip:/root/
```

### 4. Install dependencies and configure the webhook
```bash
cd /root/stock-pattern-alert-intraday
pip3 install -r requirements.txt
cp .env.example .env
nano .env   # paste your Discord webhook URL, save and exit
```

### 5. Install it as a systemd service (so it survives reboots and restarts on crash)
Edit `stock-pattern-alert.service` first and replace `USERNAME` and the
paths with your actual user (`root` is fine on a dedicated VPS) and the
real path to the project folder. Then:
```bash
cp stock-pattern-alert.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable stock-pattern-alert
systemctl start stock-pattern-alert
```

### 6. Check it's running / view logs
```bash
systemctl status stock-pattern-alert
journalctl -u stock-pattern-alert -f     # live log tail
```

It'll now run continuously, restart itself if it crashes (`Restart=always`
in the unit file), and keep pinging Discord regardless of whether your
laptop is on.

---

## Tuning
All in `config.py`:
- `TICKERS` — the watchlist
- `MOVE_MIN_PCT`, `MOVE_LOOKBACK_BARS` — what counts as a "large" intraday move
- `EXHAUSTION_*` — how tight/quiet the pause has to be, and how long it can last
- `CONTINUATION_*` — how strong the breakout confirmation needs to be
- `SKIP_MINUTES_AFTER_OPEN` — ignores the first N minutes of the session
  (the open is naturally volatile/thin on rolling averages and throws false
  positives if you don't skip it)

Start with the defaults, watch what fires for a few days, then tighten if
you're getting noise or loosen if you're getting nothing.

## Limitations, honestly
- **Data lag**: `yfinance` intraday quotes are usually close to real-time
  for major large-caps but aren't guaranteed to be. For genuinely
  latency-sensitive leveraged trading, a paid real-time feed (Polygon.io,
  Alpaca, IEX Cloud) is a meaningfully better foundation — swapping `data.py`
  to one of those is the natural upgrade path if this proves useful.
- **60-day intraday history limit** on yfinance — irrelevant here since we
  only use today's bars, but worth knowing if you extend this.
- **No backtest included.** These thresholds are reasonable starting points,
  not validated against historical intraday data. Worth backtesting before
  trusting them with size, especially with leverage involved.
