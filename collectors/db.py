"""PostgreSQL access for OHLCV collection."""

import psycopg2
from psycopg2.extras import execute_values
from contextlib import contextmanager
from .config import DB_CONFIG


@contextmanager
def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        yield conn
    finally:
        conn.close()


def log_run(collector: str, status: str, rows: int = 0, error: str = None):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO collector_logs (collector, status, rows_inserted, error_msg)
            VALUES (%s, %s, %s, %s)
            """,
            (collector, status, rows, error),
        )
        conn.commit()


def upsert_candles(rows: list[tuple]) -> int:
    """
    rows: list of (time, symbol, exchange, timeframe, open, high, low, close, volume)
    Returns number of rows attempted.
    """
    if not rows:
        return 0

    sql = """
        INSERT INTO candles (time, symbol, exchange, timeframe,
                             open, high, low, close, volume)
        VALUES %s
        ON CONFLICT (time, symbol, exchange, timeframe)
        DO UPDATE SET
            open   = EXCLUDED.open,
            high   = EXCLUDED.high,
            low    = EXCLUDED.low,
            close  = EXCLUDED.close,
            volume = EXCLUDED.volume;
    """
    with get_conn() as conn, conn.cursor() as cur:
        execute_values(cur, sql, rows)
        conn.commit()
    return len(rows)


def get_last_time(symbol: str, exchange: str, timeframe: str):
    """Return the most recent candle time for incremental fetch."""
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT MAX(time) FROM candles
            WHERE symbol = %s AND exchange = %s AND timeframe = %s
            """,
            (symbol, exchange, timeframe),
        )
        result = cur.fetchone()
        return result[0] if result and result[0] else None


def get_tracked_symbols() -> list[str]:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT symbol FROM tracked_symbols WHERE enabled = TRUE")
        return [row[0] for row in cur.fetchall()]