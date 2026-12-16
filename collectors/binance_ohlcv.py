"""Fetch recent Binance candles and store them in PostgreSQL."""

"""
Collector para sa OHLCV candles.
- Primary: Binance (via ccxt)
- Fallback: Bybit (kung naka-block ang Binance IP)
- Incremental: kukuha lang ng bagong candles since last saved time
"""

import sys
import time
from datetime import datetime, timezone, timedelta

import ccxt

from .config import (
    EXCHANGE_PRIMARY,
    EXCHANGE_FALLBACK,
    BACKFILL_LIMIT,
)
from .db import (
    upsert_candles,
    get_last_time,
    get_tracked_symbols,
    log_run,
)


def make_exchange(name: str):
    """Create ccxt exchange instance (public endpoints only)."""
    cls = getattr(ccxt, name)
    return cls({
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    })


def tf_to_minutes(tf: str) -> int:
    mapping = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440, "1w": 10080}
    return mapping.get(tf, 60)


def fetch_ohlcv_safe(exchange, symbol: str, timeframe: str, since_ms: int, limit: int):
    """Try fetch, with retry on transient errors."""
    for attempt in range(3):
        try:
            return exchange.fetch_ohlcv(symbol, timeframe, since=since_ms, limit=limit)
        except ccxt.NetworkError as e:
            print(f"  [retry {attempt+1}] network error: {e}")
            time.sleep(2 ** attempt)
        except ccxt.ExchangeError as e:
            print(f"  [exchange error] {e}")
            raise
    return []


def collect_symbol_timeframe(exchange, exchange_name: str, symbol: str, timeframe: str) -> int:
    """
    Fetch candles since last saved time (or backfill if first run).
    Returns total rows upserted.
    """
    # Determine `since`
    last = get_last_time(symbol, exchange_name, timeframe)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    if last is None:
        # First run: backfill
        since_ms = now_ms - BACKFILL_LIMIT * tf_to_minutes(timeframe) * 60 * 1000
        print(f"  [backfill] {symbol} {timeframe}: last {BACKFILL_LIMIT} candles")
    else:
        # Incremental: from last candle + 1 interval
        since_ms = int(last.timestamp() * 1000) + tf_to_minutes(timeframe) * 60 * 1000

    total = 0
    all_rows = []

    while since_ms < now_ms:
        batch = fetch_ohlcv_safe(exchange, symbol, timeframe, since_ms, 1000)
        if not batch:
            break

        for row in batch:
            ts, o, h, l, c, v = row
            all_rows.append((
                datetime.fromtimestamp(ts / 1000, tz=timezone.utc),
                symbol,
                exchange_name,
                timeframe,
                o, h, l, c, v,
            ))

        # Advance since
        since_ms = batch[-1][0] + tf_to_minutes(timeframe) * 60 * 1000

        # Safety: huwag mag-fetch ng sobrang dami sa isang run
        if len(batch) < 1000:
            break
        time.sleep(exchange.rateLimit / 1000)

    if all_rows:
        total = upsert_candles(all_rows)

    return total


def run():
    symbols = get_tracked_symbols()
    timeframes = ["1h", "4h", "1d", "1w"]

    print(f"[{datetime.now(timezone.utc).isoformat()}] Starting OHLCV collector")
    print(f"  Symbols: {symbols}")
    print(f"  Timeframes: {timeframes}")

    # Try primary, fallback kung may error
    exchange_name = EXCHANGE_PRIMARY
    try:
        exchange = make_exchange(exchange_name)
        exchange.load_markets()
    except Exception as e:
        print(f"  [warn] {exchange_name} failed: {e}. Falling back to {EXCHANGE_FALLBACK}")
        exchange_name = EXCHANGE_FALLBACK
        exchange = make_exchange(exchange_name)
        exchange.load_markets()

    print(f"  Using exchange: {exchange_name}")

    grand_total = 0
    for symbol in symbols:
        for tf in timeframes:
            try:
                print(f"  → {symbol} {tf}")
                n = collect_symbol_timeframe(exchange, exchange_name, symbol, tf)
                grand_total += n
                print(f"     saved {n} rows")
            except Exception as e:
                print(f"  [error] {symbol} {tf}: {e}")
                log_run(f"ohlcv:{symbol}:{tf}", "error", 0, str(e))

    log_run("ohlcv", "success", grand_total)
    print(f"[DONE] Total rows upserted: {grand_total}")


if __name__ == "__main__":
    run()