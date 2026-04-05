"""
Analysis module – technical indicators, options-chain analytics, and signal aggregation.
"""

from typing import Optional

import numpy as np
import pandas as pd
import pandas_ta as ta

from config import EMA_PERIODS, RSI_PERIOD, MACD_FAST, MACD_SLOW, MACD_SIGNAL


# ── Signals ────────────────────────────────────────────────────────────────

BULLISH = "BULLISH"
BEARISH = "BEARISH"
NEUTRAL = "NEUTRAL"


# ══════════════════════════════════════════════════════════════════════════
#  TECHNICAL ANALYSIS
# ══════════════════════════════════════════════════════════════════════════


def compute_emas(df: pd.DataFrame) -> dict[int, float]:
    """Return {period: latest_ema_value} for configured EMA periods."""
    emas: dict[int, float] = {}
    for p in EMA_PERIODS:
        col = f"EMA_{p}"
        df[col] = ta.ema(df["close"], length=p)
        if not df[col].dropna().empty:
            emas[p] = round(df[col].dropna().iloc[-1], 2)
    return emas


def compute_rsi(df: pd.DataFrame) -> Optional[float]:
    col = f"RSI_{RSI_PERIOD}"
    df[col] = ta.rsi(df["close"], length=RSI_PERIOD)
    vals = df[col].dropna()
    return round(vals.iloc[-1], 2) if not vals.empty else None


def compute_macd(df: pd.DataFrame) -> Optional[dict]:
    macd_df = ta.macd(df["close"], fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL)
    if macd_df is None or macd_df.empty:
        return None
    latest = macd_df.dropna().iloc[-1] if not macd_df.dropna().empty else None
    if latest is None:
        return None
    macd_col = f"MACD_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"
    signal_col = f"MACDs_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"
    hist_col = f"MACDh_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"
    return {
        "macd": round(latest.get(macd_col, 0), 2),
        "signal": round(latest.get(signal_col, 0), 2),
        "histogram": round(latest.get(hist_col, 0), 2),
    }


def compute_pivot_points(df: pd.DataFrame) -> Optional[dict]:
    """Classic pivot points from the previous completed candle."""
    if len(df) < 2:
        return None
    prev = df.iloc[-2]
    h, l, c = prev["high"], prev["low"], prev["close"]
    pp = (h + l + c) / 3
    return {
        "PP": round(pp, 2),
        "R1": round(2 * pp - l, 2),
        "R2": round(pp + (h - l), 2),
        "R3": round(h + 2 * (pp - l), 2),
        "S1": round(2 * pp - h, 2),
        "S2": round(pp - (h - l), 2),
        "S3": round(l - 2 * (h - pp), 2),
    }


def compute_fibonacci_levels(df: pd.DataFrame, lookback: int = 50) -> Optional[dict]:
    """Fibonacci retracement levels based on recent swing high/low."""
    subset = df.tail(lookback)
    if subset.empty:
        return None
    swing_high = subset["high"].max()
    swing_low = subset["low"].min()
    diff = swing_high - swing_low
    if diff == 0:
        return None
    return {
        "Swing High": round(swing_high, 2),
        "0.236": round(swing_high - 0.236 * diff, 2),
        "0.382": round(swing_high - 0.382 * diff, 2),
        "0.500": round(swing_high - 0.5 * diff, 2),
        "0.618": round(swing_high - 0.618 * diff, 2),
        "0.786": round(swing_high - 0.786 * diff, 2),
        "Swing Low": round(swing_low, 2),
    }


def run_technical_analysis(df: pd.DataFrame) -> dict:
    """Run all technical indicators on a daily / intraday DataFrame."""
    spot = round(df["close"].iloc[-1], 2) if not df.empty else 0
    return {
        "spot": spot,
        "emas": compute_emas(df),
        "rsi": compute_rsi(df),
        "macd": compute_macd(df),
        "pivots": compute_pivot_points(df),
        "fibonacci": compute_fibonacci_levels(df),
    }


# ══════════════════════════════════════════════════════════════════════════
#  OPTIONS CHAIN ANALYSIS
# ══════════════════════════════════════════════════════════════════════════


def _parse_chain(oc_data: dict) -> pd.DataFrame:
    """Convert the Dhan option-chain dict into a flat DataFrame."""
    rows = []
    oc = oc_data.get("oc", {})
    for strike_str, sides in oc.items():
        try:
            strike = float(strike_str)
        except ValueError:
            continue
        ce = sides.get("ce", {})
        pe = sides.get("pe", {})
        rows.append(
            {
                "strike": strike,
                "call_oi": ce.get("oi", 0),
                "call_volume": ce.get("volume", 0),
                "call_ltp": ce.get("last_price", 0),
                "call_iv": ce.get("implied_volatility", 0),
                "call_delta": ce.get("greeks", {}).get("delta", 0),
                "call_prev_oi": ce.get("previous_oi", 0),
                "put_oi": pe.get("oi", 0),
                "put_volume": pe.get("volume", 0),
                "put_ltp": pe.get("last_price", 0),
                "put_iv": pe.get("implied_volatility", 0),
                "put_delta": pe.get("greeks", {}).get("delta", 0),
                "put_prev_oi": pe.get("previous_oi", 0),
            }
        )
    df = pd.DataFrame(rows)
    if not df.empty:
        df.sort_values("strike", inplace=True)
        df.reset_index(drop=True, inplace=True)
    return df


def compute_pcr(chain_df: pd.DataFrame) -> Optional[float]:
    """Put-Call Ratio based on total OI."""
    if chain_df.empty:
        return None
    total_put_oi = chain_df["put_oi"].sum()
    total_call_oi = chain_df["call_oi"].sum()
    if total_call_oi == 0:
        return None
    return round(total_put_oi / total_call_oi, 3)


def compute_pcr_volume(chain_df: pd.DataFrame) -> Optional[float]:
    """PCR based on volume."""
    if chain_df.empty:
        return None
    total_put_vol = chain_df["put_volume"].sum()
    total_call_vol = chain_df["call_volume"].sum()
    if total_call_vol == 0:
        return None
    return round(total_put_vol / total_call_vol, 3)


def compute_max_pain(chain_df: pd.DataFrame, spot: float, num_strikes: int = 30) -> Optional[float]:
    """
    Max Pain = strike where total loss for option writers is minimised.
    We consider strikes around the spot price for efficiency.
    """
    if chain_df.empty:
        return None

    strikes = chain_df["strike"].values
    # Filter to a band around spot
    near = chain_df[
        (chain_df["strike"] >= spot - num_strikes * 100)
        & (chain_df["strike"] <= spot + num_strikes * 100)
    ]
    if near.empty:
        near = chain_df

    min_pain = float("inf")
    max_pain_strike = near["strike"].iloc[0]

    for _, row in near.iterrows():
        test_strike = row["strike"]
        # For each strike, compute total intrinsic payout for ALL buyers
        call_pain = 0.0
        put_pain = 0.0
        for _, r in near.iterrows():
            if test_strike > r["strike"]:
                call_pain += (test_strike - r["strike"]) * r["call_oi"]
            if test_strike < r["strike"]:
                put_pain += (r["strike"] - test_strike) * r["put_oi"]

        total = call_pain + put_pain
        if total < min_pain:
            min_pain = total
            max_pain_strike = test_strike

    return round(max_pain_strike, 2)


def compute_highest_oi_strikes(chain_df: pd.DataFrame) -> dict:
    """Find the strikes with highest call OI (resistance) and put OI (support)."""
    if chain_df.empty:
        return {"highest_call_oi_strike": None, "highest_put_oi_strike": None}
    call_max_idx = chain_df["call_oi"].idxmax()
    put_max_idx = chain_df["put_oi"].idxmax()
    return {
        "highest_call_oi_strike": chain_df.loc[call_max_idx, "strike"],
        "highest_call_oi_value": int(chain_df.loc[call_max_idx, "call_oi"]),
        "highest_put_oi_strike": chain_df.loc[put_max_idx, "strike"],
        "highest_put_oi_value": int(chain_df.loc[put_max_idx, "put_oi"]),
    }


def compute_oi_change(chain_df: pd.DataFrame) -> pd.DataFrame:
    """Add OI change columns (current - previous day OI)."""
    if chain_df.empty:
        return chain_df
    chain_df = chain_df.copy()
    chain_df["call_oi_change"] = chain_df["call_oi"] - chain_df["call_prev_oi"]
    chain_df["put_oi_change"] = chain_df["put_oi"] - chain_df["put_prev_oi"]
    return chain_df


def compute_iv_summary(chain_df: pd.DataFrame, spot: float) -> dict:
    """Compute average IV around ATM strikes."""
    if chain_df.empty:
        return {"atm_call_iv": 0, "atm_put_iv": 0, "iv_skew": 0}
    chain_df = chain_df.copy()
    chain_df["dist"] = (chain_df["strike"] - spot).abs()
    atm = chain_df.nsmallest(5, "dist")
    avg_call_iv = round(atm["call_iv"].mean(), 2)
    avg_put_iv = round(atm["put_iv"].mean(), 2)
    return {
        "atm_call_iv": avg_call_iv,
        "atm_put_iv": avg_put_iv,
        "iv_skew": round(avg_put_iv - avg_call_iv, 2),
    }


def run_options_analysis(oc_data: dict, spot: float) -> dict:
    """Full options chain analysis returning all computed metrics."""
    chain_df = _parse_chain(oc_data)
    chain_df = compute_oi_change(chain_df)
    pcr = compute_pcr(chain_df)
    pcr_vol = compute_pcr_volume(chain_df)
    max_pain = compute_max_pain(chain_df, spot)
    oi_strikes = compute_highest_oi_strikes(chain_df)
    iv_summary = compute_iv_summary(chain_df, spot)
    return {
        "chain_df": chain_df,
        "pcr_oi": pcr,
        "pcr_volume": pcr_vol,
        "max_pain": max_pain,
        **oi_strikes,
        **iv_summary,
    }


# ══════════════════════════════════════════════════════════════════════════
#  SIGNAL AGGREGATION
# ══════════════════════════════════════════════════════════════════════════


def _ema_signal(spot: float, emas: dict) -> str:
    above = sum(1 for v in emas.values() if spot > v)
    total = len(emas)
    if total == 0:
        return NEUTRAL
    ratio = above / total
    if ratio >= 0.75:
        return BULLISH
    if ratio <= 0.25:
        return BEARISH
    return NEUTRAL


def _rsi_signal(rsi: Optional[float]) -> str:
    if rsi is None:
        return NEUTRAL
    if rsi > 60:
        return BULLISH
    if rsi < 40:
        return BEARISH
    return NEUTRAL


def _macd_signal(macd_data: Optional[dict]) -> str:
    if macd_data is None:
        return NEUTRAL
    if macd_data["histogram"] > 0 and macd_data["macd"] > macd_data["signal"]:
        return BULLISH
    if macd_data["histogram"] < 0 and macd_data["macd"] < macd_data["signal"]:
        return BEARISH
    return NEUTRAL


def _pcr_signal(pcr: Optional[float]) -> str:
    if pcr is None:
        return NEUTRAL
    if pcr > 1.2:
        return BULLISH  # more put writing → support
    if pcr < 0.7:
        return BEARISH  # more call writing → resistance
    return NEUTRAL


def _vix_signal(vix: Optional[float]) -> str:
    if vix is None:
        return NEUTRAL
    if vix < 13:
        return BULLISH  # low fear
    if vix > 20:
        return BEARISH  # high fear
    return NEUTRAL


def _global_cues_signal(global_df: pd.DataFrame) -> str:
    if global_df.empty:
        return NEUTRAL
    avg_change = global_df["Change %"].mean()
    if avg_change > 0.3:
        return BULLISH
    if avg_change < -0.3:
        return BEARISH
    return NEUTRAL


def _max_pain_signal(spot: float, max_pain: Optional[float]) -> str:
    if max_pain is None:
        return NEUTRAL
    diff_pct = ((spot - max_pain) / max_pain) * 100
    if diff_pct > 0.5:
        return BEARISH  # spot above max-pain → mean-reversion down
    if diff_pct < -0.5:
        return BULLISH  # spot below max-pain → mean-reversion up
    return NEUTRAL


def _oi_support_resistance_signal(
    spot: float, call_strike: Optional[float], put_strike: Optional[float]
) -> str:
    if call_strike is None or put_strike is None:
        return NEUTRAL
    range_size = call_strike - put_strike
    if range_size <= 0:
        return NEUTRAL
    mid = (call_strike + put_strike) / 2
    if spot > mid:
        return BULLISH  # closer to resistance – momentum
    return BEARISH


def generate_checklist(
    technicals: dict,
    options_analysis: dict,
    vix: Optional[float],
    global_df: pd.DataFrame,
    fii_dii_df: Optional[pd.DataFrame] = None,
) -> list[dict]:
    """
    Build the pre-trade checklist – a list of dicts, each containing:
      indicator, value, signal (BULLISH/BEARISH/NEUTRAL), weight
    """
    spot = technicals.get("spot", 0)
    checklist = []

    # 1. Global cues
    g_sig = _global_cues_signal(global_df)
    avg_chg = round(global_df["Change %"].mean(), 2) if not global_df.empty else "N/A"
    checklist.append({"indicator": "Global Cues", "value": f"Avg {avg_chg}%", "signal": g_sig, "weight": 1})

    # 2. India VIX
    v_sig = _vix_signal(vix)
    checklist.append({"indicator": "India VIX", "value": vix if vix else "N/A", "signal": v_sig, "weight": 1.5})

    # 3. EMA trend
    emas = technicals.get("emas", {})
    e_sig = _ema_signal(spot, emas)
    above = sum(1 for v in emas.values() if spot > v)
    checklist.append({"indicator": "EMA Trend", "value": f"{above}/{len(emas)} above", "signal": e_sig, "weight": 1.5})

    # 4. RSI
    rsi = technicals.get("rsi")
    r_sig = _rsi_signal(rsi)
    checklist.append({"indicator": "RSI (14)", "value": rsi if rsi else "N/A", "signal": r_sig, "weight": 1})

    # 5. MACD
    macd_data = technicals.get("macd")
    m_sig = _macd_signal(macd_data)
    hist_val = macd_data["histogram"] if macd_data else "N/A"
    checklist.append({"indicator": "MACD", "value": f"Hist: {hist_val}", "signal": m_sig, "weight": 1})

    # 6. PCR
    pcr_oi = options_analysis.get("pcr_oi")
    p_sig = _pcr_signal(pcr_oi)
    checklist.append({"indicator": "PCR (OI)", "value": pcr_oi if pcr_oi else "N/A", "signal": p_sig, "weight": 1.5})

    # 7. Max pain
    mp = options_analysis.get("max_pain")
    mp_sig = _max_pain_signal(spot, mp)
    checklist.append({"indicator": "Max Pain", "value": mp if mp else "N/A", "signal": mp_sig, "weight": 1})

    # 8. OI support / resistance
    call_strike = options_analysis.get("highest_call_oi_strike")
    put_strike = options_analysis.get("highest_put_oi_strike")
    oi_sig = _oi_support_resistance_signal(spot, call_strike, put_strike)
    oi_val = f"S:{put_strike} / R:{call_strike}" if call_strike and put_strike else "N/A"
    checklist.append({"indicator": "OI Levels", "value": oi_val, "signal": oi_sig, "weight": 1.5})

    # 9. IV Skew
    iv_skew = options_analysis.get("iv_skew", 0)
    iv_sig = NEUTRAL
    if iv_skew > 2:
        iv_sig = BEARISH  # puts priced higher → fear
    elif iv_skew < -2:
        iv_sig = BULLISH
    checklist.append({"indicator": "IV Skew", "value": round(iv_skew, 2) if iv_skew else "N/A", "signal": iv_sig, "weight": 0.5})

    # 10. FII/DII
    fii_sig = NEUTRAL
    fii_val = "N/A"
    if fii_dii_df is not None and not fii_dii_df.empty:
        fii_row = fii_dii_df[fii_dii_df["Category"].str.contains("FII", case=False, na=False)]
        if not fii_row.empty:
            net = fii_row["Net Value"].iloc[0]
            fii_val = f"Net: {net}"
            if isinstance(net, (int, float)):
                fii_sig = BULLISH if net > 0 else BEARISH
    checklist.append({"indicator": "FII Activity", "value": fii_val, "signal": fii_sig, "weight": 1})

    return checklist


def compute_overall_bias(checklist: list[dict]) -> tuple[str, float]:
    """
    Weighted scoring:  BULLISH = +1, BEARISH = -1, NEUTRAL = 0.
    Returns (bias_label, score_pct) where score_pct is -100 to +100.
    """
    score = 0.0
    total_weight = 0.0
    for item in checklist:
        w = item.get("weight", 1)
        total_weight += w
        if item["signal"] == BULLISH:
            score += w
        elif item["signal"] == BEARISH:
            score -= w

    if total_weight == 0:
        return NEUTRAL, 0.0

    pct = round((score / total_weight) * 100, 1)
    if pct > 25:
        label = BULLISH
    elif pct < -25:
        label = BEARISH
    else:
        label = NEUTRAL
    return label, pct
