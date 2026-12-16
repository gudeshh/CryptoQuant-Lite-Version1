-- Seed default tracked symbols
CREATE TABLE IF NOT EXISTS tracked_symbols (
    symbol      TEXT PRIMARY KEY,
    enabled     BOOLEAN DEFAULT TRUE,
    added_at    TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO tracked_symbols (symbol) VALUES
    ('BTC/USDT'),
    ('ETH/USDT'),
    ('SOL/USDT')
ON CONFLICT (symbol) DO NOTHING;
