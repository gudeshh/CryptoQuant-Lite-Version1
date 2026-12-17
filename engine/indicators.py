"""Indicator engine: compute and store indicators in Postgres."""

import sys
from typing import Any

import pandas as pd
import pandas_ta as ta
import psycopg2
from psycopg2.extras import execute_values

from collectors.config import DB_CONFIG, SYMBOLS, TIMEFRAMES
from collectors.db import get_conn


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add indicator columns to OHLCV DataFrame with columns time,open,high,low,close,volume."""
    if df.empty:
        for col in [
            "ema_20",
            "ema_50",
            "ema_200",
            "rsi_14",
            "atr_14",
            "macd",
            "macd_signal",
            "macd_hist",
            "bb_upper",
            "bb_mid",
            "bb_lower",
            "volume_ma_20",
        ]:
            df[col] = pd.NA
        return df

    out = df.copy()
    out = out.sort_values("time").reset_index(drop=True)

    close = out["close"].astype(float)
    high = out["high"].astype(float)
    low = out["low"].astype(float)
    vol = out["volume"].astype(float)

    out["ema_20"] = ta.ema(close, length=20)
    out["ema_50"] = ta.ema(close, length=50)
    out["ema_200"] = ta.ema(close, length=200)
    out["rsi_14"] = ta.rsi(close, length=14)
    out["atr_14"] = ta.atr(high, low, close, length=14)

    macd = ta.macd(close, fast=12, slow=26, signal=9)
    if macd is not None and not macd.empty:
        out["macd"] = macd.iloc[:, 0]
        out["macd_hist"] = macd.iloc[:, 1] if macd.shape[1] > 1 else pd.NA
        out["macd_signal"] = macd.iloc[:, 2] if macd.shape[1] > 2 else pd.NA
    else:
        out["macd"] = pd.NA
        out["macd_hist"] = pd.NA
        out["macd_signal"] = pd.NA

    bb = ta.bbands(close, length=20, std=2)
    if bb is not None and not bb.empty:
        # common order: BBL, BBM, BBU, BBB, BBP
        cols_bb = list(bb.columns)
        bbu = next((c for c in cols_bb if str(c).upper().startswith("BBU")), None)
        bbm = next((c for c in cols_bb if str(c).upper().startswith("BBM")), None)
        bbl = next((c for c in cols_bb if str(c).upper().startswith("BBL")), None)
        out["bb_upper"] = bb[bbu] if bbu else pd.NA
        out["bb_mid"] = bb[bbm] if bbm else pd.NA
        out["bb_lower"] = bb[bbl] if bbl else pd.NA
    else:
        out["bb_upper"] = pd.NA
        out["bb_mid"] = pd.NA
        out["bb_lower"] = pd.NA

    out["volume_ma_20"] = ta.sma(vol, length=20)

    return out


def _to_float_or_none(v: Any) -> float | None:
    if v is None or (isinstance(v, float) and pd.isna(v)) or pd.isna(v):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def compute_for_symbol(symbol: str, timeframe: str) -> int:
    """Read candles from Postgres, compute indicators, upsert into indicators table."""
    with get_conn() as conn:
        df = pd.read_sql(
            """
            SELECT time, open, high, low, close, volume
            FROM candles
            WHERE symbol = %s AND timeframe = %s
            ORDER BY time ASC
            """,
            conn,
            params=(symbol, timeframe),
        )

    if df.empty:
        print(f"  [skip] {symbol} {timeframe}: no candles")
        return 0

    df["open"] = df["open"].astype(float)
    df["high"] = df["high"].astype(float)
    df["low"] = df["low"].astype(float)
    df["close"] = df["close"].astype(float)
    df["volume"] = df["volume"].astype(float)

    df = compute_indicators(df)

    df = df.drop_duplicates(subset=["time"], keep="last")
    rows = []
    for _, r in df.iterrows():
        rows.append(
            (
                r["time"],
                symbol,
                timeframe,
                _to_float_or_none(r.get("ema_20")),
                _to_float_or_none(r.get("ema_50")),
                _to_float_or_none(r.get("ema_200")),
                _to_float_or_none(r.get("rsi_14")),
                _to_float_or_none(r.get("atr_14")),
                _to_float_or_none(r.get("macd")),
                _to_float_or_none(r.get("macd_signal")),
                _to_float_or_none(r.get("macd_hist")),
                _to_float_or_none(r.get("bb_upper")),
                _to_float_or_none(r.get("bb_mid")),
                _to_float_or_none(r.get("bb_lower")),
                _to_float_or_none(r.get("volume_ma_20")),
            )
        )

    if not rows:
        return 0

    sql = """
        INSERT INTO indicators (
            time, symbol, timeframe,
            ema_20, ema_50, ema_200, rsi_14, atr_14,
            macd, macd_signal, macd_hist,
            bb_upper, bb_mid, bb_lower, volume_ma_20
        ) VALUES %s
        ON CONFLICT (time, symbol, timeframe)
        DO UPDATE SET
            ema_20 = EXCLUDED.ema_20,
            ema_50 = EXCLUDED.ema_50,
            ema_200 = EXCLUDED.ema_200,
            rsi_14 = EXCLUDED.rsi_14,
            atr_14 = EXCLUDED.atr_14,
            macd = EXCLUDED.macd,
            macd_signal = EXCLUDED.macd_signal,
            macd_hist = EXCLUDED.macd_hist,
            bb_upper = EXCLUDED.bb_upper,
            bb_mid = EXCLUDED.bb_mid,
            bb_lower = EXCLUDED.bb_lower,
            volume_ma_20 = EXCLUDED.volume_ma_20;
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_values(cur, sql, rows)
        conn.commit()

    print(f"  [ok] {symbol} {timeframe}: upserted {len(rows)} rows")
    return len(rows)


def main() -> int:
    symbols = SYMBOLS
    timeframes = TIMEFRAMES
    print(f"Computing indicators for symbols={symbols} timeframes={timeframes}")
    total = 0
    for sym in symbols:
        for tf in timeframes:
            try:
                total += compute_for_symbol(sym, tf)
            except Exception as e:
                print(f"  [error] {sym} {tf}: {e}", file=sys.stderr)
    print(f"Done. total_rows_processed={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
