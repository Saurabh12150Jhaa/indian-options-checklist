# Indian Index Options Pre-Trade Checklist

A Streamlit-based web application that connects to the **DhanHQ API** to automatically gather and visualize global cues, technical indicators, options chain data, and market breadth — providing a comprehensive pre-trade checklist for Indian index options (NIFTY, BANKNIFTY, FINNIFTY).

## Features

### 1. Global Cues & Macro
- **Global Indices**: Overnight closing of S&P 500, NASDAQ, Dow Jones, FTSE 100, Nikkei 225, Hang Seng, GIFT Nifty
- **India VIX**: Real-time volatility index for option premium behavior
- **FII/DII Activity**: Previous day's institutional buying/selling (best-effort from NSE)

### 2. Technical Analysis
- **Spot Price**: Real-time price with OHLC for the session
- **Moving Averages**: 9 EMA, 20 EMA, 50 EMA, 200 EMA with spot-vs-EMA positioning
- **Momentum**: RSI (14), MACD with histogram
- **Support & Resistance**: Classic Pivot Points (PP, R1-R3, S1-S3)
- **Fibonacci Retracement**: Auto-calculated from recent swing high/low
- **Intraday Candlestick Chart**: Interactive Plotly chart (5/15/25/60 min)

### 3. Options Chain Analysis
- **Put-Call Ratio (PCR)**: By OI and by Volume
- **Max Pain Strike**: Where option sellers lose the least
- **Highest Call OI** (Immediate Resistance) & **Highest Put OI** (Immediate Support)
- **ATM Implied Volatility** with IV Skew
- **OI Distribution Chart**: Side-by-side Call/Put OI and OI Change
- **IV Smile Chart**: Visual implied volatility curve across strikes

### 4. Pre-Trade Checklist Summary
- **10-Point Checklist**: Each indicator scored as BULLISH / BEARISH / NEUTRAL
- **Weighted Bias Score**: Aggregated score from -100% to +100%
- **Visual Gauge**: Color-coded meter for instant bias assessment
- **Go/No-Go Decision Support**: Clear visual signals for trade direction

## Setup

### Prerequisites
- Python 3.10 - 3.13 (recommended: 3.12)
- A [Dhan](https://dhan.co) trading account with API access

### Installation

```bash
cd indian-options-checklist

# Create virtual environment (using uv)
uv venv --python 3.12 .venv
source .venv/bin/activate

# Install dependencies
uv pip install -r requirements.txt
```

### Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` with your Dhan API credentials:
   ```
   DHAN_CLIENT_ID=your_client_id
   DHAN_ACCESS_TOKEN=your_access_token
   ```

   You can generate your access token from [Dhan API Portal](https://api.dhan.co).

   Alternatively, you can enter credentials directly in the app sidebar.

### Running the App

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

## Project Structure

```
indian-options-checklist/
├── app.py              # Main Streamlit dashboard
├── config.py           # Configuration, API settings, index definitions
├── data_fetcher.py     # DhanHQ API + yfinance data fetching
├── analysis.py         # Technical indicators, options analytics, signals
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── .gitignore          # Git ignore rules
└── README.md           # This file
```

## Usage Notes

- **Market Hours**: Best used during Indian market hours (9:15 AM – 3:30 PM IST) for real-time data
- **Rate Limits**: The app respects Dhan API rate limits (option chain: 1 req/3s, quotes: 1 req/s)
- **Data Caching**: Results are cached (60-180s TTL) to minimize API calls. Click "Refresh Data" to force update
- **Index Selection**: Switch between NIFTY, BANKNIFTY, and FINNIFTY from the sidebar
- **Expiry Selection**: Choose weekly or monthly expiry for options chain analysis

## Disclaimer

This tool is for **informational and educational purposes only**. It does not constitute financial advice. Always do your own analysis and consult a qualified financial advisor before making trading decisions.
