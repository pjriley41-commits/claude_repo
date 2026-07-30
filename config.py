"""
Configuration for the intraday (5-minute bar) Move -> Exhaustion -> Continuation scanner.

Same pattern idea as the daily version, just rescaled to bars instead of days,
plus session-awareness (only looks within today's regular trading hours,
never crosses the overnight gap).
"""

import os

# --- Notification ---
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")

# --- Universe: S&P 100 / mega-cap style names ---
TICKERS = [
    "AAPL","MSFT","GOOGL","GOOG","AMZN","NVDA","META","TSLA","BRK-B","AVGO",
    "LLY","JPM","V","UNH","XOM","MA","PG","JNJ","HD","COST",
    "MRK","ABBV","CVX","CRM","BAC","AMD","PEP","KO","WMT","ADBE",
    "NFLX","TMO","MCD","CSCO","ABT","LIN","ACN","PM","ORCL","DHR",
    "WFC","TXN","INTC","INTU","AMGN","CAT","IBM","GE","QCOM","NOW",
    "UNP","LOW","SPGI","BA","HON","AMAT","GS","ELV","PLD","BKNG",
    "SYK","BLK","MDT","ISRG","ADI","GILD","T","MMC","VRTX","LRCX",
    "REGN","C","SBUX","MO","SCHW","TJX","CI","PGR","ETN","BMY",
    "ADP","CB","MU","SO","ZTS","DE","BSX","PANW","FI","EQIX",
    "KLAC","APD","CME","SLB","MDLZ","DUK","SNPS","CDNS","ITW","NOC",
]

# --- Bar size / polling ---
BAR_INTERVAL_MINUTES = 5
# How many days of intraday history to pull each request. yfinance only keeps
# ~60 days of 5m bars; we only use TODAY's bars (session-filtered in data.py),
# this window just needs to comfortably include today.
FETCH_PERIOD = "5d"

# --- Pattern thresholds, in BARS instead of days ---

# Phase 1: the impulse "large move" (3-8 bars = 15-40 minutes)
MOVE_LOOKBACK_BARS = (3, 8)
MOVE_MIN_PCT = 1.5                # minimum absolute % move over that window
MOVE_MIN_VOLUME_MULT = 1.3        # avg volume during move must be >= this x the rolling avg volume

# Phase 2: "exhaustion" consolidation right after the move (3-12 bars = 15-60 minutes)
EXHAUSTION_MIN_BARS = 3
EXHAUSTION_MAX_BARS = 12
EXHAUSTION_RANGE_CONTRACTION = 0.6    # avg bar range in exhaustion <= 60% of avg bar range in move
EXHAUSTION_VOLUME_DECLINE = 0.75      # avg volume in exhaustion <= 75% of avg volume in move
EXHAUSTION_MAX_OVERSHOOT_PCT = 0.5    # allowed % breach of the move's extreme before disqualified

# Phase 3: "continuation" breakout
CONTINUATION_BUFFER_PCT = 0.15        # breakout must clear the consolidation extreme by this %
CONTINUATION_MIN_VOLUME_MULT = 1.3    # breakout bar volume >= this x the rolling avg volume

# Rolling volume average window, in bars (20 bars * 5min = ~100 minutes)
AVG_VOLUME_WINDOW_BARS = 20

# Skip this many minutes right after the open -- the first few bars have thin,
# unstable rolling-volume baselines and tend to throw false positives.
SKIP_MINUTES_AFTER_OPEN = 15

# State/dedupe file
STATE_FILE = "state.json"
# Prune dedupe entries older than this many days so state.json doesn't grow forever
STATE_PRUNE_DAYS = 3
