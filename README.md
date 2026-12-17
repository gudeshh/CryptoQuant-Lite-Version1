# CryptoQuant Lite

A lightweight Binance OHLCV collector that stores candle data in TimescaleDB.

## Requirements

- Python 3.10+
- Docker Compose

## Setup

1. Copy `.env.example` to `.env` and set a non-default `POSTGRES_PASSWORD`.
2. Create and activate a virtual environment, then install dependencies:

   ```sh
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Start the database:

   ```sh
   docker compose up -d db
   ```

   The database runs the `timescale/timescaledb:latest-pg16` image and
   initializes its schema and default tracked symbols (`BTC/USDT`, `ETH/USDT`
   and `SOL/USDT`) on the first start.

4. Run the collector:

   ```sh
   # macOS/Linux
   sh scripts/run_collector.sh

   # Windows
   python -m collectors.binance_ohlcv
   ```

## Phase 2

### Run indicator engine

```sh
# from repo root, with venv active
python -m engine.indicators
```

This reads candles from Postgres (`collectors/config.py` / `.env`), computes indicators, and upserts into the `indicators` table (created by `db/03_indicators.sql` on a fresh DB init; if your DB was initialized before this file existed, run it manually once):

```sh
docker compose exec db psql -U crypto -d crypto_lite -f /docker-entrypoint-initdb.d/03_indicators.sql
```

### Run dashboard

```sh
streamlit run dashboard/app.py
```

Open the URL Streamlit prints (usually `http://localhost:8501`).

## Configuration
Configuration is loaded from environment variables and, when present, `.env`.
The database runs the `timescale/timescaledb:latest-pg16` image.

| Variable | Default | Description |
| --- | --- | --- |
| `POSTGRES_USER` | `crypto` | PostgreSQL user |
| `POSTGRES_PASSWORD` | `change_me_strong_password` | PostgreSQL password (change it in `.env`) |
| `POSTGRES_DB` | `crypto_lite` | PostgreSQL database name |
| `POSTGRES_PORT` | `5432` | Host port mapped to PostgreSQL |
| `DB_HOST` | `localhost` | Database host used by the collector |
| `EXCHANGE_PRIMARY` | `binance` | Primary ccxt exchange |
| `EXCHANGE_FALLBACK` | `bybit` | Fallback ccxt exchange if the primary fails |
| `SYMBOLS` | `BTC/USDT,ETH/USDT,SOL/USDT` | Comma-separated symbols to collect |
| `TIMEFRAMES` | `1h,4h,1d,1w` | Comma-separated candle timeframes |
| `BACKFILL_LIMIT` | `1000` | Candles to backfill per symbol/timeframe on first run |

To add or disable symbols, edit `tracked_symbols` in PostgreSQL. The
initialization SQL only runs when the database volume is first created.

## Data model

- `tracked_symbols` stores the symbols collected by default.
- `candles` stores OHLCV values keyed by exchange, symbol, timeframe, and open
  time. Re-running collection updates duplicate candles rather than inserting
  duplicate rows.

The collector uses Binance's public market data API and does not require API
credentials.

## Database lifecycle

Stop the database while retaining its data with `docker compose down`. To
reinitialize from the SQL files, remove the named `postgres_data` volume using
`docker compose down -v`; this permanently deletes the stored candles.
