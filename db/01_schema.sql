-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ============================================================
-- 1. CANDLES (OHLCV)
-- ============================================================
CREATE TABLE IF NOT EXISTS candles (
    time        TIMESTAMPTZ NOT NULL,
    symbol      TEXT NOT NULL,
    exchange    TEXT NOT NULL,
    timeframe   TEXT NOT NULL,
    open        NUMERIC(20, 8),
    high        NUMERIC(20, 8),
    low         NUMERIC(20, 8),
    close       NUMERIC(20, 8),
    volume      NUMERIC(30, 8),
    PRIMARY KEY (time, symbol, exchange, timeframe)
);

SELECT create_hypertable('candles', 'time', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_candles_symbol_tf
    ON candles (symbol, timeframe, time DESC);

-- ============================================================
-- 2. FUNDING RATES
-- ============================================================
CREATE TABLE IF NOT EXISTS funding_rates (
    time        TIMESTAMPTZ NOT NULL,
    symbol      TEXT NOT NULL,
    exchange    TEXT NOT NULL,
    rate        NUMERIC(20, 10),
    PRIMARY KEY (time, symbol, exchange)
);

SELECT create_hypertable('funding_rates', 'time', if_not_exists => TRUE);

-- ============================================================
-- 3. OPEN INTEREST
-- ============================================================
CREATE TABLE IF NOT EXISTS open_interest (
    time        TIMESTAMPTZ NOT NULL,
    symbol      TEXT NOT NULL,
    exchange    TEXT NOT NULL,
    oi_value    NUMERIC(30, 8),
    PRIMARY KEY (time, symbol, exchange)
);

SELECT create_hypertable('open_interest', 'time', if_not_exists => TRUE);

-- ============================================================
-- 4. MARKET SENTIMENT (Fear & Greed, BTC Dominance)
-- ============================================================
CREATE TABLE IF NOT EXISTS market_sentiment (
    time          TIMESTAMPTZ NOT NULL PRIMARY KEY,
    fear_greed    INT,
    btc_dominance NUMERIC(10, 4),
    total_mcap    NUMERIC(30, 2)
);

SELECT create_hypertable('market_sentiment', 'time', if_not_exists => TRUE);

-- ============================================================
-- 5. COLLECTOR LOGS (para sa health monitoring)
-- ============================================================
CREATE TABLE IF NOT EXISTS collector_logs (
    id          BIGSERIAL PRIMARY KEY,
    run_time    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    collector   TEXT NOT NULL,
    status      TEXT NOT NULL,     -- 'success' | 'error'
    rows_inserted INT,
    error_msg   TEXT
);

CREATE INDEX IF NOT EXISTS idx_logs_collector_time
    ON collector_logs (collector, run_time DESC);