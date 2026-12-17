"""Streamlit dashboard for CryptoQuant Lite."""

import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure the repo root is importable when Streamlit runs dashboard/app.py directly.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import psycopg2
import streamlit as st

from collectors.config import DB_CONFIG, SYMBOLS, TIMEFRAMES


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


@st.cache_data(ttl=60)
def fetch_candles(symbol: str, timeframe: str) -> pd.DataFrame:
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
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"])
    return df


@st.cache_data(ttl=60)
def fetch_indicators(symbol: str, timeframe: str) -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql(
            """
            SELECT time, ema_20, ema_50, ema_200, rsi_14, macd, macd_signal, macd_hist
            FROM indicators
            WHERE symbol = %s AND timeframe = %s
            ORDER BY time ASC
            """,
            conn,
            params=(symbol, timeframe),
        )
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"])
    return df


@st.cache_data(ttl=60)
def fetch_latest_snapshot() -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql(
            """
            SELECT DISTINCT ON (c.symbol)
                c.symbol,
                c.time,
                c.close,
                i.rsi_14,
                i.macd,
                i.macd_signal
            FROM candles c
            LEFT JOIN LATERAL (
                SELECT rsi_14, macd, macd_signal
                FROM indicators i
                WHERE i.symbol = c.symbol AND i.timeframe = c.timeframe
                ORDER BY i.time DESC
                LIMIT 1
            ) i ON true
            WHERE c.timeframe = '1d'
            ORDER BY c.symbol, c.time DESC
            """,
            conn,
        )
    return df


@st.cache_data(ttl=60)
def fetch_latest_funding() -> pd.DataFrame:
    try:
        with get_conn() as conn:
            df = pd.read_sql(
                """
                SELECT DISTINCT ON (symbol) symbol, time, rate
                FROM funding_rates
                ORDER BY symbol, time DESC
                """,
                conn,
            )
        return df
    except Exception:
        return pd.DataFrame()


def page_overview():
    st.header("Overview (latest daily snapshot)")
    snap = fetch_latest_snapshot()
    funding = fetch_latest_funding()

    if snap.empty:
        st.warning("No candle data found.")
        return

    for _, row in snap.iterrows():
        sym = row["symbol"]
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Symbol", sym)
        col2.metric("Last close (1d)", f"{float(row['close']):.4f}" if pd.notna(row["close"]) else "n/a")
        col3.metric("RSI14 (latest ind)", f"{float(row['rsi_14']):.2f}" if pd.notna(row.get("rsi_14")) else "n/a")
        col4.metric("MACD (latest ind)", f"{float(row['macd']):.4f}" if pd.notna(row.get("macd")) else "n/a")

    if not funding.empty:
        st.subheader("Latest funding rates")
        st.dataframe(funding, use_container_width=True)
    else:
        st.info("Funding rates table is empty or unavailable; skipped gracefully.")


def page_chart():
    st.header("Candlestick + indicators")
    sym = st.selectbox("Symbol", SYMBOLS, index=0 if SYMBOLS else None)
    tf = st.selectbox("Timeframe", TIMEFRAMES, index=0 if TIMEFRAMES else None)
    if not sym or not tf:
        st.warning("No symbols/timeframes configured.")
        return

    candles = fetch_candles(sym, tf)
    inds = fetch_indicators(sym, tf)
    if candles.empty:
        st.warning("No candles for this selection.")
        return

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.6, 0.2, 0.2],
        subplot_titles=("OHLCV + EMA", "RSI(14)", "Volume"),
    )

    fig.add_trace(
        go.Candlestick(
            x=candles["time"],
            open=candles["open"],
            high=candles["high"],
            low=candles["low"],
            close=candles["close"],
            name="OHLC",
        ),
        row=1,
        col=1,
    )

    if not inds.empty:
        for col, name in [("ema_20", "EMA20"), ("ema_50", "EMA50"), ("ema_200", "EMA200")]:
            if col in inds.columns:
                fig.add_trace(go.Scatter(x=inds["time"], y=inds[col], name=name), row=1, col=1)
        if "rsi_14" in inds.columns:
            fig.add_trace(go.Scatter(x=inds["time"], y=inds["rsi_14"], name="RSI14"), row=2, col=1)
            fig.add_hline(y=70, line_dash="dash", row=2, col=1)
            fig.add_hline(y=30, line_dash="dash", row=2, col=1)

    fig.add_trace(go.Bar(x=candles["time"], y=candles["volume"], name="Volume"), row=3, col=1)
    fig.update_layout(height=900, xaxis_rangeslider_visible=False)
    st.plotly_chart(fig, use_container_width=True)


def page_signals():
    st.header("Signals")
    st.info("Phase 3 coming soon")


def main():
    st.set_page_config(page_title="CryptoQuant Lite", layout="wide")
    st.sidebar.title("CryptoQuant Lite")
    page = st.sidebar.radio("Page", ["Overview", "Candlestick chart", "Signals placeholder"])

    if st.sidebar.button("Refresh data (clear cache)"):
        st.cache_data.clear()
        st.rerun()

    auto = st.sidebar.checkbox("Auto-refresh every 60s", value=False)
    if auto:
        st.caption("Auto-refresh enabled (page will rerun periodically).")
        time.sleep(60)
        st.cache_data.clear()
        st.rerun()

    if page == "Overview":
        page_overview()
    elif page == "Candlestick chart":
        page_chart()
    else:
        page_signals()


if __name__ == "__main__":
    main()
