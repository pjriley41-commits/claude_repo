"""
Detects the Move -> Exhaustion -> Continuation pattern on an intraday OHLCV
DataFrame (already session-filtered to today, ascending by time).

Same approach as the daily version: treat the most recent bar as the
candidate breakout, and scan backward for a qualifying exhaustion window
preceded by a qualifying impulse move -- just measured in bars instead of days.
"""

import pandas as pd
import config


def _avg_range(df, start, end):
    window = df.iloc[start:end + 1]
    return (window["High"] - window["Low"]).mean()


def _avg_volume(df, start, end):
    return df["Volume"].iloc[start:end + 1].mean()


def detect_pattern(df):
    min_len = config.AVG_VOLUME_WINDOW_BARS + max(config.MOVE_LOOKBACK_BARS) + config.EXHAUSTION_MIN_BARS + 1
    if len(df) < min_len:
        return None

    df = df.copy()
    df["avg_vol"] = df["Volume"].rolling(config.AVG_VOLUME_WINDOW_BARS).mean()

    n = len(df)
    today_idx = n - 1  # candidate continuation/breakout bar
    today = df.iloc[today_idx]
    avg_vol_now = df["avg_vol"].iloc[today_idx]

    if pd.isna(avg_vol_now) or avg_vol_now == 0:
        return None

    for exh_len in range(config.EXHAUSTION_MAX_BARS, config.EXHAUSTION_MIN_BARS - 1, -1):
        exh_end = today_idx - 1
        exh_start = exh_end - exh_len + 1
        if exh_start < config.AVG_VOLUME_WINDOW_BARS:
            continue

        for move_len in range(config.MOVE_LOOKBACK_BARS[1], config.MOVE_LOOKBACK_BARS[0] - 1, -1):
            move_end = exh_start - 1
            move_start = move_end - move_len + 1
            if move_start < 0:
                continue

            move_open = df["Open"].iloc[move_start]
            move_close = df["Close"].iloc[move_end]
            if move_open == 0:
                continue
            move_pct = (move_close - move_open) / move_open * 100

            if abs(move_pct) < config.MOVE_MIN_PCT:
                continue

            move_avg_vol = _avg_volume(df, move_start, move_end)
            avg_vol_at_move = df["avg_vol"].iloc[move_end]
            if pd.isna(avg_vol_at_move) or avg_vol_at_move == 0:
                continue
            if move_avg_vol < config.MOVE_MIN_VOLUME_MULT * avg_vol_at_move:
                continue

            direction = "up" if move_pct > 0 else "down"

            move_high = df["High"].iloc[move_start:move_end + 1].max()
            move_low = df["Low"].iloc[move_start:move_end + 1].min()
            move_avg_range = _avg_range(df, move_start, move_end)

            exh_avg_range = _avg_range(df, exh_start, exh_end)
            exh_avg_vol = _avg_volume(df, exh_start, exh_end)
            exh_high = df["High"].iloc[exh_start:exh_end + 1].max()
            exh_low = df["Low"].iloc[exh_start:exh_end + 1].min()

            if move_avg_range == 0 or move_avg_vol == 0:
                continue

            if exh_avg_range > config.EXHAUSTION_RANGE_CONTRACTION * move_avg_range:
                continue
            if exh_avg_vol > config.EXHAUSTION_VOLUME_DECLINE * move_avg_vol:
                continue

            overshoot_limit = config.EXHAUSTION_MAX_OVERSHOOT_PCT / 100
            if direction == "up" and exh_high > move_high * (1 + overshoot_limit):
                continue
            if direction == "down" and exh_low < move_low * (1 - overshoot_limit):
                continue

            buffer = config.CONTINUATION_BUFFER_PCT / 100
            vol_ok = today["Volume"] >= config.CONTINUATION_MIN_VOLUME_MULT * avg_vol_now

            if direction == "up":
                breakout_ok = today["Close"] >= exh_high * (1 + buffer)
            else:
                breakout_ok = today["Close"] <= exh_low * (1 - buffer)

            if not (breakout_ok and vol_ok):
                continue

            return {
                "direction": direction,
                "move_pct": round(move_pct, 2),
                "move_start_time": df.index[move_start].isoformat(),
                "move_end_time": df.index[move_end].isoformat(),
                "exhaustion_bars": exh_len,
                "exhaustion_start_time": df.index[exh_start].isoformat(),
                "exhaustion_end_time": df.index[exh_end].isoformat(),
                "breakout_time": df.index[today_idx].isoformat(),
                "breakout_close": round(float(today["Close"]), 2),
                "breakout_volume_mult": round(float(today["Volume"] / avg_vol_now), 2),
            }

    return None
