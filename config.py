"""
Configuration module for the Indian Options Pre-Trade Checklist.
Manages API credentials, index definitions, and application settings.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()

DHAN_BASE_URL = "https://api.dhan.co/v2"

# Index security IDs as used by Dhan for the IDX_I segment
INDEX_CONFIG = {
    "NIFTY": {
        "security_id": 13,
        "segment": "IDX_I",
        "instrument": "INDEX",
        "fno_segment": "NSE_FNO",
        "lot_size": 25,
        "display_name": "NIFTY 50",
        "strike_gap": 50,
    },
    "BANKNIFTY": {
        "security_id": 25,
        "segment": "IDX_I",
        "instrument": "INDEX",
        "fno_segment": "NSE_FNO",
        "lot_size": 15,
        "display_name": "BANK NIFTY",
        "strike_gap": 100,
    },
    "FINNIFTY": {
        "security_id": 27,
        "segment": "IDX_I",
        "instrument": "INDEX",
        "fno_segment": "NSE_FNO",
        "lot_size": 25,
        "display_name": "FIN NIFTY",
        "strike_gap": 50,
    },
}

INDIA_VIX_SECURITY_ID = 26

# Global index tickers for yfinance
GLOBAL_TICKERS = {
    "S&P 500": "^GSPC",
    "NASDAQ": "^IXIC",
    "Dow Jones": "^DJI",
    "FTSE 100": "^FTSE",
    "Nikkei 225": "^N225",
    "Hang Seng": "^HSI",
    "GIFT Nifty": "0QF5.L",  # SGX Nifty futures on London exchange
}

# EMA periods used for technical analysis
EMA_PERIODS = [9, 20, 50, 200]

# RSI period
RSI_PERIOD = 14

# MACD parameters
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9


@dataclass
class DhanCredentials:
    client_id: str = ""
    access_token: str = ""

    @property
    def is_valid(self) -> bool:
        return bool(self.client_id and self.access_token)

    @property
    def headers(self) -> dict:
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "access-token": self.access_token,
            "client-id": self.client_id,
        }


def load_credentials() -> DhanCredentials:
    """Load Dhan API credentials from environment variables."""
    return DhanCredentials(
        client_id=os.getenv("DHAN_CLIENT_ID", ""),
        access_token=os.getenv("DHAN_ACCESS_TOKEN", ""),
    )
