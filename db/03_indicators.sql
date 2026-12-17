CREATE TABLE IF NOT EXISTS indicators (
    time TIMESTAMPTZ NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    ema_20 NUMERIC, ema_50 NUMERIC, ema_200 NUMERIC,
    rsi_14 NUMERIC, atr_14 NUMERIC,
    macd NUMERIC, macd_signal NUMERIC, macd_hist NUMERIC,
    bb_upper NUMERIC, bb_mid NUMERIC, bb_lower NUMERIC,
    volume_ma_20 NUMERIC,
    PRIMARY KEY (time, symbol, timeframe)
);

SELECT create_hypertable('indicators', 'time', if_not_exists => TRUE);
