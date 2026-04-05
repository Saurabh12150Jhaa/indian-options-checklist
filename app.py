"""
Indian Index Options Pre-Trade Checklist – Streamlit Dashboard
==============================================================
Run with:  streamlit run app.py
"""

import logging
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import INDEX_CONFIG, DhanCredentials, load_credentials
from data_fetcher import DataFetcher
from analysis import (
    run_technical_analysis,
    run_options_analysis,
    generate_checklist,
    compute_overall_bias,
    BULLISH,
    BEARISH,
    NEUTRAL,
)

logging.basicConfig(level=logging.WARNING)

# ── Page config ────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Options Pre-Trade Checklist",
    page_icon=":chart_with_upwards_trend:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    .signal-bullish {
        background-color: #0e6b0e; color: white;
        padding: 4px 12px; border-radius: 6px; font-weight: 700;
        display: inline-block; text-align: center; min-width: 80px;
    }
    .signal-bearish {
        background-color: #b71c1c; color: white;
        padding: 4px 12px; border-radius: 6px; font-weight: 700;
        display: inline-block; text-align: center; min-width: 80px;
    }
    .signal-neutral {
        background-color: #f9a825; color: black;
        padding: 4px 12px; border-radius: 6px; font-weight: 700;
        display: inline-block; text-align: center; min-width: 80px;
    }
    .bias-box {
        padding: 24px; border-radius: 12px; text-align: center;
        font-size: 1.3rem; font-weight: 700; margin: 10px 0 20px;
    }
    .bias-bullish { background: linear-gradient(135deg, #1b5e20, #388e3c); color: white; }
    .bias-bearish { background: linear-gradient(135deg, #b71c1c, #e53935); color: white; }
    .bias-neutral { background: linear-gradient(135deg, #f57f17, #fbc02d); color: black; }
    div[data-testid="stMetric"] { background: #1e1e2f; border-radius: 10px; padding: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Helpers ────────────────────────────────────────────────────────────────


def signal_badge(sig: str) -> str:
    css = {"BULLISH": "signal-bullish", "BEARISH": "signal-bearish"}.get(sig, "signal-neutral")
    return f'<span class="{css}">{sig}</span>'


def bias_box(label: str, pct: float) -> str:
    css = {"BULLISH": "bias-bullish", "BEARISH": "bias-bearish"}.get(label, "bias-neutral")
    arrow = {"BULLISH": "&#9650;", "BEARISH": "&#9660;"}.get(label, "&#9654;")
    return (
        f'<div class="bias-box {css}">'
        f'{arrow} Overall Bias: {label} &nbsp; ({pct:+.1f}%)'
        f"</div>"
    )

# ── Sidebar: credentials & controls ───────────────────────────────────────

with st.sidebar:
    st.header("Dhan API Configuration")
    env_creds = load_credentials()
    client_id = st.text_input("Client ID", value=env_creds.client_id, type="default")
    access_token = st.text_input("Access Token", value=env_creds.access_token, type="password")

    creds = DhanCredentials(client_id=client_id, access_token=access_token)
    if not creds.is_valid:
        st.warning("Enter your Dhan API credentials to fetch live data.")

    st.divider()
    st.header("Settings")
    selected_index = st.selectbox("Select Index", list(INDEX_CONFIG.keys()), index=0)
    timeframe = st.selectbox("Intraday Interval (min)", [5, 15, 25, 60], index=1)

    st.divider()
    refresh = st.button("Refresh Data", type="primary", use_container_width=True)

# ── Title ──────────────────────────────────────────────────────────────────

display_name = INDEX_CONFIG[selected_index]["display_name"]
st.title(f"Pre-Trade Checklist  –  {display_name}")

# ── Data loading ───────────────────────────────────────────────────────────


@st.cache_data(ttl=180, show_spinner=False)
def load_global_cues():
    return DataFetcher.fetch_global_cues()


@st.cache_data(ttl=60, show_spinner=False)
def load_vix(_creds_dict):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_india_vix()


@st.cache_data(ttl=60, show_spinner=False)
def load_index_quote(_creds_dict, idx):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_index_quote(idx)


@st.cache_data(ttl=120, show_spinner=False)
def load_historical(_creds_dict, idx, days=250):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_historical_daily(idx, days)


@st.cache_data(ttl=60, show_spinner=False)
def load_intraday(_creds_dict, idx, interval, days=5):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_intraday(idx, interval, days)


@st.cache_data(ttl=120, show_spinner=False)
def load_expiry_list(_creds_dict, idx):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_expiry_list(idx)


@st.cache_data(ttl=60, show_spinner=False)
def load_option_chain(_creds_dict, idx, expiry):
    creds_obj = DhanCredentials(**_creds_dict)
    fetcher = DataFetcher(creds_obj)
    return fetcher.fetch_option_chain(idx, expiry)


@st.cache_data(ttl=300, show_spinner=False)
def load_fii_dii():
    return DataFetcher.fetch_fii_dii()


if refresh:
    st.cache_data.clear()

# ── Guard: must have credentials ───────────────────────────────────────────

if not creds.is_valid:
    st.info(
        "Please enter your **Dhan Client ID** and **Access Token** in the sidebar. "
        "You can also set them as environment variables `DHAN_CLIENT_ID` / `DHAN_ACCESS_TOKEN` "
        "or place them in a `.env` file."
    )
    st.stop()

# Serialisable dict for caching (dataclass instances are not hashable by st)
creds_dict = {"client_id": creds.client_id, "access_token": creds.access_token}

# ══════════════════════════════════════════════════════════════════════════
# SECTION 1 – GLOBAL CUES & MACRO
# ══════════════════════════════════════════════════════════════════════════

st.header("1. Global Cues & Macro")
col_global, col_vix, col_fii = st.columns([2, 1, 1.5])

with col_global:
    with st.spinner("Fetching global indices..."):
        global_df = load_global_cues()
    if global_df is not None and not global_df.empty:
        def _colour_change(val):
            if isinstance(val, (int, float)):
                colour = "#4caf50" if val >= 0 else "#ef5350"
                return f"color: {colour}; font-weight: 700"
            return ""
        styled = global_df.style.map(_colour_change, subset=["Change %"])
        st.dataframe(styled, use_container_width=True, hide_index=True)
    else:
        st.warning("Global cues unavailable.")

with col_vix:
    st.subheader("India VIX")
    with st.spinner("Fetching VIX..."):
        vix_data = load_vix(creds_dict)
    vix_value = vix_data["value"] if vix_data else None
    if vix_value:
        delta_color = "inverse" if vix_value > 18 else "normal"
        st.metric("VIX", f"{vix_value:.2f}", delta_color=delta_color)
    else:
        st.metric("VIX", "N/A")

with col_fii:
    st.subheader("FII / DII Activity")
    with st.spinner("Fetching FII/DII data..."):
        fii_dii_df = load_fii_dii()
    if fii_dii_df is not None and not fii_dii_df.empty:
        st.dataframe(fii_dii_df, use_container_width=True, hide_index=True)
    else:
        st.caption("FII/DII data unavailable (NSE may restrict automated access).")

# ══════════════════════════════════════════════════════════════════════════
# SECTION 2 – INDEX SPOT & TECHNICALS
# ══════════════════════════════════════════════════════════════════════════

st.header(f"2. {display_name} – Spot & Technical Analysis")

with st.spinner("Fetching index data..."):
    quote = load_index_quote(creds_dict, selected_index)
    hist_df = load_historical(creds_dict, selected_index)
    intra_df = load_intraday(creds_dict, selected_index, timeframe)

# Spot metrics row
if quote:
    ltp = quote.get("last_price", 0)
    ohlc = quote.get("ohlc", {})
    prev_close = ohlc.get("close", ltp)
    change = ltp - prev_close if prev_close else 0
    change_pct = (change / prev_close * 100) if prev_close else 0

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Spot Price", f"{ltp:,.2f}", f"{change:+.2f} ({change_pct:+.2f}%)")
    m2.metric("Open", f"{ohlc.get('open', 0):,.2f}")
    m3.metric("High", f"{ohlc.get('high', 0):,.2f}")
    m4.metric("Low", f"{ohlc.get('low', 0):,.2f}")
    m5.metric("Prev Close", f"{prev_close:,.2f}")
else:
    st.warning("Could not fetch index quote.")
    ltp = 0

# Technical indicators
technicals: dict = {}
if hist_df is not None and not hist_df.empty:
    technicals = run_technical_analysis(hist_df)

    t1, t2 = st.columns(2)

    with t1:
        st.subheader("Moving Averages")
        ema_rows = []
        for period, val in technicals["emas"].items():
            pos = "Above" if technicals["spot"] > val else "Below"
            ema_rows.append({"EMA": f"EMA {period}", "Value": val, "Spot vs EMA": pos})
        if ema_rows:
            ema_df = pd.DataFrame(ema_rows)
            def _ema_colour(val):
                return "color: #4caf50; font-weight:700" if val == "Above" else "color: #ef5350; font-weight:700"
            st.dataframe(
                ema_df.style.map(_ema_colour, subset=["Spot vs EMA"]),
                use_container_width=True,
                hide_index=True,
            )

        st.subheader("Momentum")
        mc1, mc2 = st.columns(2)
        mc1.metric("RSI (14)", technicals["rsi"] if technicals["rsi"] else "N/A")
        macd_d = technicals["macd"]
        if macd_d:
            mc2.metric("MACD Hist", macd_d["histogram"])
        else:
            mc2.metric("MACD Hist", "N/A")

    with t2:
        st.subheader("Pivot Points (Classic)")
        pivots = technicals.get("pivots")
        if pivots:
            p_df = pd.DataFrame([pivots]).T.reset_index()
            p_df.columns = ["Level", "Price"]
            st.dataframe(p_df, use_container_width=True, hide_index=True)

        st.subheader("Fibonacci Retracement")
        fib = technicals.get("fibonacci")
        if fib:
            f_df = pd.DataFrame([fib]).T.reset_index()
            f_df.columns = ["Level", "Price"]
            st.dataframe(f_df, use_container_width=True, hide_index=True)
else:
    st.warning("Historical data unavailable – technical analysis skipped.")

# Intraday candlestick chart
if intra_df is not None and not intra_df.empty:
    st.subheader(f"Intraday Chart ({timeframe}-min)")
    candle_fig = go.Figure(
        data=[
            go.Candlestick(
                x=intra_df.index,
                open=intra_df["open"],
                high=intra_df["high"],
                low=intra_df["low"],
                close=intra_df["close"],
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
            )
        ]
    )
    candle_fig.update_layout(
        xaxis_rangeslider_visible=False,
        height=400,
        margin=dict(l=40, r=20, t=30, b=30),
        template="plotly_dark",
    )
    st.plotly_chart(candle_fig, use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════
# SECTION 3 – OPTIONS CHAIN ANALYSIS
# ══════════════════════════════════════════════════════════════════════════

st.header(f"3. {display_name} – Options Chain Analysis")

with st.spinner("Fetching expiry list..."):
    expiry_list = load_expiry_list(creds_dict, selected_index)

if not expiry_list:
    st.warning("Could not fetch expiry list.")
    st.stop()

selected_expiry = st.selectbox("Expiry Date", expiry_list, index=0)

with st.spinner("Fetching option chain..."):
    oc_data = load_option_chain(creds_dict, selected_index, selected_expiry)

if not oc_data:
    st.warning("Could not fetch option chain.")
    st.stop()

spot_for_oc = oc_data.get("last_price", ltp) or ltp
options_result = run_options_analysis(oc_data, spot_for_oc)
chain_df: pd.DataFrame = options_result["chain_df"]

# Key metrics row
o1, o2, o3, o4 = st.columns(4)
o1.metric("PCR (OI)", options_result["pcr_oi"] if options_result["pcr_oi"] else "N/A")
o2.metric("PCR (Volume)", options_result["pcr_volume"] if options_result["pcr_volume"] else "N/A")
o3.metric("Max Pain", f"{options_result['max_pain']:,.0f}" if options_result["max_pain"] else "N/A")
o4.metric("Spot", f"{spot_for_oc:,.2f}")

oi1, oi2, oi3, oi4 = st.columns(4)
oi1.metric(
    "Highest Call OI (Resistance)",
    f"{options_result['highest_call_oi_strike']:,.0f}" if options_result.get("highest_call_oi_strike") else "N/A",
    f"OI: {options_result.get('highest_call_oi_value', 'N/A'):,}" if options_result.get("highest_call_oi_value") else None,
)
oi2.metric(
    "Highest Put OI (Support)",
    f"{options_result['highest_put_oi_strike']:,.0f}" if options_result.get("highest_put_oi_strike") else "N/A",
    f"OI: {options_result.get('highest_put_oi_value', 'N/A'):,}" if options_result.get("highest_put_oi_value") else None,
)
oi3.metric("ATM Call IV", f"{options_result['atm_call_iv']:.2f}%")
oi4.metric("ATM Put IV", f"{options_result['atm_put_iv']:.2f}%")

# OI distribution chart
if not chain_df.empty:
    st.subheader("Open Interest Distribution")
    # Filter to strikes within a reasonable band around spot
    strike_gap = INDEX_CONFIG[selected_index]["strike_gap"]
    band = strike_gap * 20
    near = chain_df[
        (chain_df["strike"] >= spot_for_oc - band) & (chain_df["strike"] <= spot_for_oc + band)
    ]
    if near.empty:
        near = chain_df

    oi_fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=("Open Interest by Strike", "OI Change by Strike"),
        horizontal_spacing=0.08,
    )
    # OI bars
    oi_fig.add_trace(
        go.Bar(x=near["strike"], y=near["call_oi"], name="Call OI", marker_color="#ef5350", opacity=0.85),
        row=1, col=1,
    )
    oi_fig.add_trace(
        go.Bar(x=near["strike"], y=near["put_oi"], name="Put OI", marker_color="#26a69a", opacity=0.85),
        row=1, col=1,
    )
    # OI change bars
    if "call_oi_change" in near.columns:
        oi_fig.add_trace(
            go.Bar(x=near["strike"], y=near["call_oi_change"], name="Call OI Chg", marker_color="#ef5350", opacity=0.7),
            row=1, col=2,
        )
        oi_fig.add_trace(
            go.Bar(x=near["strike"], y=near["put_oi_change"], name="Put OI Chg", marker_color="#26a69a", opacity=0.7),
            row=1, col=2,
        )
    # Vertical spot line
    for col_idx in [1, 2]:
        oi_fig.add_vline(x=spot_for_oc, line_dash="dash", line_color="yellow", opacity=0.6, row=1, col=col_idx)

    oi_fig.update_layout(
        barmode="group",
        height=420,
        margin=dict(l=40, r=20, t=40, b=30),
        template="plotly_dark",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(oi_fig, use_container_width=True)

    # IV smile chart
    st.subheader("Implied Volatility Smile")
    iv_fig = go.Figure()
    iv_fig.add_trace(go.Scatter(x=near["strike"], y=near["call_iv"], mode="lines+markers", name="Call IV", line=dict(color="#ef5350")))
    iv_fig.add_trace(go.Scatter(x=near["strike"], y=near["put_iv"], mode="lines+markers", name="Put IV", line=dict(color="#26a69a")))
    iv_fig.add_vline(x=spot_for_oc, line_dash="dash", line_color="yellow", opacity=0.6)
    iv_fig.update_layout(
        xaxis_title="Strike",
        yaxis_title="Implied Volatility (%)",
        height=350,
        margin=dict(l=40, r=20, t=30, b=30),
        template="plotly_dark",
    )
    st.plotly_chart(iv_fig, use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════
# SECTION 4 – PRE-TRADE CHECKLIST & OVERALL BIAS
# ══════════════════════════════════════════════════════════════════════════

st.header("4. Pre-Trade Checklist Summary")

checklist = generate_checklist(
    technicals=technicals if technicals else {"spot": spot_for_oc, "emas": {}, "rsi": None, "macd": None},
    options_analysis=options_result,
    vix=vix_value if vix_data else None,
    global_df=global_df if global_df is not None else pd.DataFrame(),
    fii_dii_df=fii_dii_df,
)

overall_label, overall_pct = compute_overall_bias(checklist)
st.markdown(bias_box(overall_label, overall_pct), unsafe_allow_html=True)

# Checklist table
header_cols = st.columns([3, 3, 2, 2])
header_cols[0].markdown("**Indicator**")
header_cols[1].markdown("**Value**")
header_cols[2].markdown("**Signal**")
header_cols[3].markdown("**Weight**")
st.divider()
for item in checklist:
    cols = st.columns([3, 3, 2, 2])
    cols[0].write(item["indicator"])
    cols[1].write(str(item["value"]))
    cols[2].markdown(signal_badge(item["signal"]), unsafe_allow_html=True)
    cols[3].write(f'{item["weight"]:.1f}')

# Bias gauge chart
st.subheader("Bias Gauge")
gauge_fig = go.Figure(
    go.Indicator(
        mode="gauge+number",
        value=overall_pct,
        title={"text": "Market Bias Score"},
        gauge={
            "axis": {"range": [-100, 100], "tickwidth": 1},
            "bar": {"color": "#1e88e5"},
            "bgcolor": "white",
            "steps": [
                {"range": [-100, -25], "color": "#ef5350"},
                {"range": [-25, 25], "color": "#fdd835"},
                {"range": [25, 100], "color": "#66bb6a"},
            ],
            "threshold": {
                "line": {"color": "white", "width": 4},
                "thickness": 0.8,
                "value": overall_pct,
            },
        },
    )
)
gauge_fig.update_layout(height=300, margin=dict(l=30, r=30, t=60, b=30), template="plotly_dark")
st.plotly_chart(gauge_fig, use_container_width=True)

# ── Footer ─────────────────────────────────────────────────────────────────

st.divider()
st.caption(
    "Data sourced from DhanHQ API and yfinance. "
    "This tool is for informational purposes only and does not constitute trading advice. "
    "Always do your own analysis before placing trades."
)
