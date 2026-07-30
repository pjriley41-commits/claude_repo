"""
Fetches 5-minute intraday bars via yfinance and filters them down to
*today's regular trading session only* (America/New_York), so patterns never
straddle the overnight gap.

Also provides market-hours helpers using pandas_market_calendars, which
correctly accounts for weekends, holidays, and early closes.
"""

import datetime
import time

import pandas as pd
from zoneinfo import ZoneInfo
import yfinance as yf
import pandas_market_calendars as mcal

import config

NY_TZ = ZoneInfo("America/New_York")
_CALENDAR = mcal.get_calendar("XNYS")


def get_session_today(now_ny=None):
    """
    Returns (market_open, market_close) as tz-aware America/New_York datetimes
    for today, or (None, None) if today isn't a trading day.
    """
    now_ny = now_ny or datetime.datetime.now(NY_TZ)
    sched = _CALENDAR.schedule(start_date=now_ny.date(), end_date=now_ny.date())
    if sched.empty:
        return None, None
    market_open = sched.iloc[0]["market_open"].tz_convert(NY_TZ)
    market_close = sched.iloc[0]["market_close"].tz_convert(NY_TZ)
    return market_open, market_close


def is_market_open(now_ny=None):
    now_ny = now_ny or datetime.datetime.now(NY_TZ)
    market_open, market_close = get_session_today(now_ny)
    if market_open is None:
        return False, None, None
    return (market_open <= now_ny <= market_close), market_open, market_close


def fetch_intraday_history(tickers=None, max_retries=3):
    """
    Returns a dict: {ticker: DataFrame[Open, High, Low, Close, Volume]}
    filtered to bars from *today's* regular session only, past the
    configured post-open warmup window.
    """
    tickers = tickers or config.TICKERS
    now_ny = datetime.datetime.now(NY_TZ)
    market_open, _ = get_session_today(now_ny)
    if market_open is None:
        return {}

    usable_from = market_open + datetime.timedelta(minutes=config.SKIP_MINUTES_AFTER_OPEN)
    today_date = now_ny.date()

    raw = None
    for attempt in range(1, max_retries + 1):
        try:
            raw = yf.download(
                tickers=tickers,
                period=config.FETCH_PERIOD,
                interval=f"{config.BAR_INTERVAL_MINUTES}m",
                group_by="ticker",
                auto_adjust=True,
                prepost=False,
                threads=True,
                progress=False,
            )
            break
        except Exception as e:
            if attempt == max_retries:
                raise
            print(f"[data] intraday download failed (attempt {attempt}/{max_retries}): {e}")
            time.sleep(5 * attempt)

    result = {}
    if raw is None or raw.empty:
        return result

    is_multi = isinstance(raw.columns, pd.MultiIndex)
    for t in tickers:
        if is_multi:
            if t not in raw.columns.get_level_values(0):
                continue
            df = raw[t].dropna(how="all")
        else:
            df = raw.dropna(how="all")

        if df.empty:
            continue

        # Normalize index tz to America/New_York, then keep only today's
        # session bars at/after the warmup cutoff.
        idx = df.index
        if idx.tz is None:
            idx = idx.tz_localize("UTC")
        idx = idx.tz_convert(NY_TZ)
        df = df.set_axis(idx)

        mask = (df.index.date == today_date) & (df.index >= usable_from)
        df = df.loc[mask, ["Open", "High", "Low", "Close", "Volume"]].dropna()

        if len(df) >= config.AVG_VOLUME_WINDOW_BARS + max(config.MOVE_LOOKBACK_BARS) + config.EXHAUSTION_MIN_BARS + 1:
            result[t] = df

    return result
