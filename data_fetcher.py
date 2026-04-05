"""
Data fetching module for Indian Options Pre-Trade Checklist.
Handles all API calls to DhanHQ and yfinance for global cues.
"""

import time
import logging
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import requests
import yfinance as yf

from config import (
    DHAN_BASE_URL,
    INDEX_CONFIG,
    INDIA_VIX_SECURITY_ID,
    GLOBAL_TICKERS,
    DhanCredentials,
)

logger = logging.getLogger(__name__)


class DhanAPIError(Exception):
    """Raised when a Dhan API call fails."""


class DataFetcher:
    """Centralised data fetcher using DhanHQ REST API and yfinance."""

    def __init__(self, credentials: DhanCredentials):
        self.creds = credentials
        self._session = requests.Session()
        self._session.headers.update(credentials.headers)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _post(self, endpoint: str, payload: dict, retries: int = 2) -> dict:
        """POST to Dhan API with basic retry logic."""
        url = f"{DHAN_BASE_URL}{endpoint}"
        for attempt in range(retries + 1):
            try:
                resp = self._session.post(url, json=payload, timeout=15)
                if resp.status_code == 429:
                    wait = 3 * (attempt + 1)
                    logger.warning("Rate limited, waiting %ss ...", wait)
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                data = resp.json()
                if data.get("status") == "success" or "data" in data or "open" in data:
                    return data
                if "errorMessage" in data:
                    raise DhanAPIError(data["errorMessage"])
                return data
            except requests.RequestException as exc:
                if attempt == retries:
                    raise DhanAPIError(f"API request failed: {exc}") from exc
                time.sleep(1)
        return {}

    # ------------------------------------------------------------------
    # Global cues (yfinance)
    # ------------------------------------------------------------------

    @staticmethod
    def fetch_global_cues() -> pd.DataFrame:
        """Fetch overnight / pre-market global index data via yfinance."""
        records = []
        for name, ticker in GLOBAL_TICKERS.items():
            try:
                tk = yf.Ticker(ticker)
                hist = tk.history(period="2d")
                if hist.empty:
                    continue
                prev_close = hist["Close"].iloc[-2] if len(hist) >= 2 else hist["Close"].iloc[-1]
                last_close = hist["Close"].iloc[-1]
                pct_change = ((last_close - prev_close) / prev_close) * 100
                records.append(
                    {
                        "Index": name,
                        "Last Close": round(last_close, 2),
                        "Prev Close": round(prev_close, 2),
                        "Change %": round(pct_change, 2),
                    }
                )
            except Exception as exc:
                logger.warning("Failed to fetch %s: %s", name, exc)
        return pd.DataFrame(records)

    # ------------------------------------------------------------------
    # India VIX
    # ------------------------------------------------------------------

    def fetch_india_vix(self) -> Optional[dict]:
        """Fetch India VIX current value from Dhan LTP endpoint."""
        try:
            payload = {"IDX_I": [INDIA_VIX_SECURITY_ID]}
            data = self._post("/marketfeed/ltp", payload)
            vix_data = data.get("data", {}).get("IDX_I", {}).get(str(INDIA_VIX_SECURITY_ID), {})
            return {"value": vix_data.get("last_price", 0)}
        except DhanAPIError as exc:
            logger.warning("India VIX fetch failed: %s", exc)
            return None

    def fetch_india_vix_ohlc(self) -> Optional[dict]:
        """Fetch India VIX OHLC for the day."""
        try:
            payload = {"IDX_I": [INDIA_VIX_SECURITY_ID]}
            data = self._post("/marketfeed/ohlc", payload)
            return data.get("data", {}).get("IDX_I", {}).get(str(INDIA_VIX_SECURITY_ID), {})
        except DhanAPIError as exc:
            logger.warning("India VIX OHLC fetch failed: %s", exc)
            return None

    # ------------------------------------------------------------------
    # Index spot data
    # ------------------------------------------------------------------

    def fetch_index_quote(self, index_name: str) -> Optional[dict]:
        """Fetch OHLC + LTP for a given index (NIFTY / BANKNIFTY / FINNIFTY)."""
        cfg = INDEX_CONFIG.get(index_name)
        if not cfg:
            return None
        try:
            payload = {cfg["segment"]: [cfg["security_id"]]}
            data = self._post("/marketfeed/ohlc", payload)
            return (
                data.get("data", {})
                .get(cfg["segment"], {})
                .get(str(cfg["security_id"]), {})
            )
        except DhanAPIError as exc:
            logger.warning("Index quote fetch failed for %s: %s", index_name, exc)
            return None

    # ------------------------------------------------------------------
    # Historical candle data (for technical analysis)
    # ------------------------------------------------------------------

    def fetch_historical_daily(
        self, index_name: str, days: int = 250
    ) -> Optional[pd.DataFrame]:
        """Fetch daily historical candles for an index."""
        cfg = INDEX_CONFIG.get(index_name)
        if not cfg:
            return None
        to_date = datetime.now().strftime("%Y-%m-%d")
        from_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        try:
            payload = {
                "securityId": str(cfg["security_id"]),
                "exchangeSegment": cfg["segment"],
                "instrument": cfg["instrument"],
                "expiryCode": 0,
                "fromDate": from_date,
                "toDate": to_date,
            }
            data = self._post("/charts/historical", payload)
            if "open" not in data:
                return None
            df = pd.DataFrame(
                {
                    "open": data["open"],
                    "high": data["high"],
                    "low": data["low"],
                    "close": data["close"],
                    "volume": data["volume"],
                }
            )
            df["timestamp"] = pd.to_datetime(data["timestamp"], unit="s")
            df.set_index("timestamp", inplace=True)
            df.sort_index(inplace=True)
            return df
        except (DhanAPIError, KeyError) as exc:
            logger.warning("Historical daily fetch failed for %s: %s", index_name, exc)
            return None

    def fetch_intraday(
        self, index_name: str, interval: int = 15, days: int = 5
    ) -> Optional[pd.DataFrame]:
        """Fetch intraday candles for an index (last *days* calendar days)."""
        cfg = INDEX_CONFIG.get(index_name)
        if not cfg:
            return None
        now = datetime.now()
        from_dt = (now - timedelta(days=days)).strftime("%Y-%m-%d 09:15:00")
        to_dt = now.strftime("%Y-%m-%d %H:%M:%S")
        try:
            payload = {
                "securityId": str(cfg["security_id"]),
                "exchangeSegment": cfg["segment"],
                "instrument": cfg["instrument"],
                "interval": str(interval),
                "fromDate": from_dt,
                "toDate": to_dt,
            }
            data = self._post("/charts/intraday", payload)
            if "open" not in data:
                return None
            df = pd.DataFrame(
                {
                    "open": data["open"],
                    "high": data["high"],
                    "low": data["low"],
                    "close": data["close"],
                    "volume": data["volume"],
                }
            )
            df["timestamp"] = pd.to_datetime(data["timestamp"], unit="s")
            df.set_index("timestamp", inplace=True)
            df.sort_index(inplace=True)
            return df
        except (DhanAPIError, KeyError) as exc:
            logger.warning("Intraday fetch failed for %s: %s", index_name, exc)
            return None

    # ------------------------------------------------------------------
    # Option chain
    # ------------------------------------------------------------------

    def fetch_expiry_list(self, index_name: str) -> list[str]:
        """Return list of active expiry dates (YYYY-MM-DD strings)."""
        cfg = INDEX_CONFIG.get(index_name)
        if not cfg:
            return []
        try:
            payload = {
                "UnderlyingScrip": cfg["security_id"],
                "UnderlyingSeg": cfg["segment"],
            }
            data = self._post("/optionchain/expirylist", payload)
            return sorted(data.get("data", []))
        except DhanAPIError as exc:
            logger.warning("Expiry list fetch failed for %s: %s", index_name, exc)
            return []

    def fetch_option_chain(self, index_name: str, expiry: str) -> Optional[dict]:
        """
        Fetch the full option chain for *index_name* at *expiry*.

        Returns the raw Dhan response dict with keys:
          - last_price  (float)  – spot price of the underlying
          - oc           (dict)  – strike -> {ce, pe} data
        """
        cfg = INDEX_CONFIG.get(index_name)
        if not cfg:
            return None
        try:
            payload = {
                "UnderlyingScrip": cfg["security_id"],
                "UnderlyingSeg": cfg["segment"],
                "Expiry": expiry,
            }
            data = self._post("/optionchain", payload)
            return data.get("data")
        except DhanAPIError as exc:
            logger.warning("Option chain fetch failed for %s: %s", index_name, exc)
            return None

    # ------------------------------------------------------------------
    # FII / DII data (public NSE endpoint – best-effort)
    # ------------------------------------------------------------------

    @staticmethod
    def fetch_fii_dii() -> Optional[pd.DataFrame]:
        """
        Attempt to fetch FII/DII cash market activity from NSE.
        Returns a DataFrame or None if the endpoint is unavailable.
        """
        url = "https://www.nseindia.com/api/fiidiiActivity"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.nseindia.com/",
        }
        try:
            sess = requests.Session()
            # NSE requires a cookie from the main page first
            sess.get("https://www.nseindia.com/", headers=headers, timeout=10)
            resp = sess.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            raw = resp.json()
            records = []
            for entry in raw:
                records.append(
                    {
                        "Category": entry.get("category", ""),
                        "Date": entry.get("date", ""),
                        "Buy Value": entry.get("buyValue", 0),
                        "Sell Value": entry.get("sellValue", 0),
                        "Net Value": entry.get("netValue", 0),
                    }
                )
            if records:
                return pd.DataFrame(records)
        except Exception as exc:
            logger.warning("FII/DII fetch failed (NSE may block): %s", exc)
        return None
