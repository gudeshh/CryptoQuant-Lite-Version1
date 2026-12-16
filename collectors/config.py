"""Environment-backed collector configuration."""

import os
from dotenv import load_dotenv

load_dotenv()

# Database
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "user": os.getenv("POSTGRES_USER"),
    "password": os.getenv("POSTGRES_PASSWORD"),
    "dbname": os.getenv("POSTGRES_DB"),
}

# Exchange
EXCHANGE_PRIMARY = os.getenv("EXCHANGE_PRIMARY", "binance")
EXCHANGE_FALLBACK = os.getenv("EXCHANGE_FALLBACK", "bybit")

# Symbols & timeframes
SYMBOLS = [s.strip() for s in os.getenv("SYMBOLS", "BTC/USDT,ETH/USDT,SOL/USDT").split(",") if s.strip()]
TIMEFRAMES = [tf.strip() for tf in os.getenv("TIMEFRAMES", "1h,4h,1d,1w").split(",") if tf.strip()]

# How many candles to fetch on first run (backfill)
BACKFILL_LIMIT = int(os.getenv("BACKFILL_LIMIT", "1000"))
