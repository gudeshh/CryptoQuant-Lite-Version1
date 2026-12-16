#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

# Load env
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

python3 -m collectors.binance_ohlcv
