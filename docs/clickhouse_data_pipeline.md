# ClickHouse Data Pipeline

This document records the ClickHouse setup used by `empirical-alpha-lab` on
`quant-alpha`, including the table design, data download process, rebuild steps,
shared project path, and verification commands.

## Overview

`empirical-alpha-lab` can run from either local ClickHouse data or public
`yfinance` data. In the target environment, ClickHouse is used as the local daily
bar cache:

- ClickHouse service: `clickhouse-server`
- Client endpoint used by the project: `localhost:8123`
- User: `default`
- Password: empty string
- Database: `market_data`
- Table: `market_data.bars_1d`
- Rebuilt source label: `yfinance_rebuild`
- Current row count: `121212`
- Current cached symbol count: `42`
- Current date range: `2015-01-02` to `2026-06-25`
- Shared project path: `/srv/projects/empirical-alpha-lab`
- Compatibility symlink: `$HOME/projects/empirical-alpha-lab`

Use the shared project path for new sessions, especially when working from
another SSH account. The compatibility symlink keeps existing commands under the
original user path working for `ruandezheng`.

The Python loader in `src/empirical_alpha_lab/data.py` first tries
`market_data.bars_1d` with `source = 'polygon'`. If no matching rows are found,
it retries the same table without a source filter. Because the rebuilt dataset is
stored as `source = 'yfinance_rebuild'`, the core project normally succeeds on
that second ClickHouse query. If ClickHouse is unavailable, the project falls
back to `yfinance` directly. If ClickHouse only covers part of a requested
universe, the loader fills missing requested symbols from yfinance and returns a
combined `clickhouse+yfinance` dataset.

## Runtime Environment

The target project environment is:

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
python --version
```

Expected Python version:

```text
Python 3.12.3
```

The required Python packages are installed from `requirements.txt`:

```bash
python -m pip install -r requirements.txt
```

The important packages for the data path are:

- `clickhouse-connect`: Python client for writing and reading ClickHouse over
  HTTP.
- `yfinance`: public historical OHLCV, adjusted close, dividends, and split
  actions.
- `pandas`: data normalization before inserting rows.

## ClickHouse Installation

ClickHouse is installed from the official ClickHouse Debian/Ubuntu package
repository, not from the older Ubuntu universe package.

Useful service checks:

```bash
systemctl is-active clickhouse-server
clickhouse-client --query "SELECT version()"
```

Expected state:

```text
active
26.5.3.52
```

## Table Design

The project reads daily adjusted equity bars. The table is intentionally simple:
one row per symbol per trading date, with raw OHLC, adjusted close, volume,
corporate actions, and a source label.

Current table definition:

```sql
CREATE DATABASE IF NOT EXISTS market_data;

CREATE TABLE IF NOT EXISTS market_data.bars_1d
(
    `symbol` LowCardinality(String),
    `date` Date,
    `open` Float64,
    `high` Float64,
    `low` Float64,
    `close` Float64,
    `adj_close` Float64,
    `volume` Float64,
    `dividend` Nullable(Float64),
    `split_factor` Nullable(Float64),
    `source` LowCardinality(String),
    `transactions` Nullable(UInt64)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYear(date)
ORDER BY (symbol, date)
SETTINGS index_granularity = 8192;
```

Design notes:

- `ReplacingMergeTree` keeps the table compatible with future refreshes or
  replacement loads.
- `PARTITION BY toYear(date)` makes date-range maintenance practical.
- `ORDER BY (symbol, date)` matches the project's common access pattern.
- `source` is always inserted explicitly. The current rebuilt rows use
  `yfinance_rebuild`.
- `transactions` is included for schema compatibility with richer market data
  feeds, but is currently stored as `NULL`.

## Universe

The current ClickHouse cache was rebuilt from the union of two project-defined
universes:

- `DEFAULT_UNIVERSE` from `src/empirical_alpha_lab/data.py`
- `CTA_UNIVERSE` from `src/empirical_alpha_lab/data.py`

That cached union contains 42 requested symbols. After data cleaning, the core
study uses:

- 40 cross-sectional symbols
- 10 CTA trend symbols

The research runner now also supports:

- `--universe core`: the compact 40-stock cross-sectional sample.
- `--universe expanded`: a 104-stock liquid large-cap cross-sectional sample.
- `--universe-file PATH`: a custom comma or newline separated ticker file.

When `--universe expanded` is used against the current 42-symbol cache, the
loader reads the cached symbols from ClickHouse and downloads missing expanded
symbols from yfinance for the in-memory run. Rebuild ClickHouse with
`resolve_universe("expanded")` if the larger universe should be fully cached.

Symbol normalization:

- Project symbols use dash notation when needed, for example `BRK-B`.
- yfinance also uses dash notation.
- ClickHouse stores dot notation for those symbols, for example `BRK.B`.
- The loader converts dot notation back to dash notation when reading.

## Data Download And Insert Process

The rebuild process downloads daily history from yfinance and inserts it into
ClickHouse.

Download settings:

- Start date: `2015-01-01`
- End date: latest available data at rebuild time
- yfinance call: `Ticker(symbol).history(...)`
- `auto_adjust=False`
- `actions=True`

Field mapping:

| ClickHouse column | yfinance field |
|---|---|
| `symbol` | normalized ticker, converted to ClickHouse dot notation |
| `date` | `Date` |
| `open` | `Open` |
| `high` | `High` |
| `low` | `Low` |
| `close` | `Close` |
| `adj_close` | `Adj Close`; falls back to `Close` if needed |
| `volume` | `Volume` |
| `dividend` | `Dividends` |
| `split_factor` | `Stock Splits`; zero is stored as `NULL` |
| `source` | fixed value `yfinance_rebuild` |
| `transactions` | `NULL` |

## Rebuild From Scratch

Use this when the ClickHouse table should be recreated from public yfinance
history.

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate

clickhouse-client --multiquery <<'SQL'
CREATE DATABASE IF NOT EXISTS market_data;
DROP TABLE IF EXISTS market_data.bars_1d;
CREATE TABLE market_data.bars_1d
(
    `symbol` LowCardinality(String),
    `date` Date,
    `open` Float64,
    `high` Float64,
    `low` Float64,
    `close` Float64,
    `adj_close` Float64,
    `volume` Float64,
    `dividend` Nullable(Float64),
    `split_factor` Nullable(Float64),
    `source` LowCardinality(String),
    `transactions` Nullable(UInt64)
)
ENGINE = ReplacingMergeTree
PARTITION BY toYear(date)
ORDER BY (symbol, date)
SETTINGS index_granularity = 8192;
SQL
```

Then run the Python rebuild script:

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
python - <<'PY'
from __future__ import annotations

from pathlib import Path
import sys

import clickhouse_connect
import pandas as pd
import yfinance as yf

PROJECT_ROOT = Path.cwd()
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from empirical_alpha_lab.data import CTA_UNIVERSE, resolve_universe  # noqa: E402


def to_yfinance(symbol: str) -> str:
    return symbol.replace(".", "-")


def to_clickhouse(symbol: str) -> str:
    return symbol.replace("-", ".")


UNIVERSE_NAME = "core"  # use "expanded" to cache the larger research universe

symbols: list[str] = []
for symbol in [*resolve_universe(UNIVERSE_NAME), *CTA_UNIVERSE]:
    if symbol not in symbols:
        symbols.append(symbol)

client = clickhouse_connect.get_client(
    host="localhost",
    port=8123,
    username="default",
    password="",
)

existing = client.query(
    "SELECT count() FROM market_data.bars_1d WHERE source = 'yfinance_rebuild'"
).result_rows[0][0]
if existing:
    print(f"Existing yfinance_rebuild rows found: {existing}; leaving table unchanged.")
    raise SystemExit(0)

rows = []
failed = []

for symbol in symbols:
    yf_symbol = to_yfinance(symbol)
    try:
        hist = yf.Ticker(yf_symbol).history(
            start="2015-01-01",
            end=None,
            auto_adjust=False,
            actions=True,
        )
    except Exception as exc:  # noqa: BLE001
        failed.append((symbol, str(exc)[:160]))
        continue

    if hist.empty:
        failed.append((symbol, "empty history"))
        continue

    hist = hist.reset_index()
    date_col = "Date" if "Date" in hist.columns else hist.columns[0]

    for rec in hist.to_dict("records"):
        ts = pd.Timestamp(rec[date_col]).tz_localize(None)
        close = rec.get("Close")
        adj_close = rec.get("Adj Close", close)

        if pd.isna(close) or pd.isna(adj_close):
            continue

        dividend = rec.get("Dividends", 0.0)
        split = rec.get("Stock Splits", 0.0)

        rows.append(
            (
                to_clickhouse(symbol),
                ts.date(),
                float(rec.get("Open") if not pd.isna(rec.get("Open")) else close),
                float(rec.get("High") if not pd.isna(rec.get("High")) else close),
                float(rec.get("Low") if not pd.isna(rec.get("Low")) else close),
                float(close),
                float(adj_close),
                float(rec.get("Volume") if not pd.isna(rec.get("Volume")) else 0.0),
                None if pd.isna(dividend) else float(dividend),
                None if pd.isna(split) or float(split) == 0.0 else float(split),
                "yfinance_rebuild",
                None,
            )
        )

if not rows:
    raise RuntimeError(f"No rows downloaded; failures={failed[:5]}")

client.insert(
    "market_data.bars_1d",
    rows,
    column_names=[
        "symbol",
        "date",
        "open",
        "high",
        "low",
        "close",
        "adj_close",
        "volume",
        "dividend",
        "split_factor",
        "source",
        "transactions",
    ],
)

summary = client.query(
    """
    SELECT source, min(date), max(date), count(), uniqExact(symbol)
    FROM market_data.bars_1d
    GROUP BY source
    ORDER BY source
    """
).result_rows

print({"inserted_rows": len(rows), "symbols_requested": len(symbols), "failed": failed})
print(summary)
PY
```

## Verification

Check ClickHouse service and data:

```bash
systemctl is-active clickhouse-server

clickhouse-client --query "
SELECT source, min(date), max(date), count(), uniqExact(symbol)
FROM market_data.bars_1d
GROUP BY source
FORMAT PrettyCompact
"
```

Expected current summary:

```text
source: yfinance_rebuild
min(date): 2015-01-02
max(date): 2026-06-25
count(): 121212
uniqExact(symbol): 42
```

Run the project using ClickHouse:

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
python scripts/run_study.py --output-dir outputs_clickhouse_verify
```

The expected loader message is:

```text
Loaded market_data.bars_1d from local ClickHouse
```

Run the fallback path without ClickHouse:

```bash
python scripts/run_study.py --no-clickhouse --output-dir outputs_yfinance_verify
```

Run the larger research universe. With the current 42-symbol ClickHouse cache,
this should read cached core symbols first and fill the missing expanded symbols
from yfinance:

```bash
python scripts/run_study.py --universe expanded --output-dir outputs_expanded_verify
```

Run tests:

```bash
pytest -q
```

Expected result:

```text
14 passed
```

## Reproducibility Note

The rebuilt ClickHouse dataset uses public yfinance data through the latest
available trading date at rebuild time. If the rebuild is run on a later date,
the row count, max date, and final performance metrics may change slightly.

For a fixed comparison window, pass an explicit end date:

```bash
python scripts/run_study.py --end 2026-06-22 --output-dir outputs_clickhouse_20260622_compare
```

With the fixed date range above, the original core-universe headline metrics were
approximately:

| Strategy | Annual Return | Sharpe | Max Drawdown |
|---|---:|---:|---:|
| `momentum_12_1` | 0.015 | 0.177 | -0.431 |
| `dividend_yield_value` | -0.128 | -0.491 | -0.799 |
| `cta_trend_10` | 0.100 | 1.182 | -0.121 |
| `momentum_cta_combo` | 0.061 | 0.529 | -0.206 |

## Maintenance

Recommended routine checks:

```bash
systemctl is-active clickhouse-server
clickhouse-client --query "SELECT max(date), count() FROM market_data.bars_1d"
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
pytest -q
python scripts/run_study.py --output-dir outputs_clickhouse_verify
```

If a full refresh is desired, recreate the table and rerun the rebuild script.
If an incremental refresh is desired later, add a small loader that downloads
only dates greater than the current `max(date)` for each symbol and inserts those
rows with the same `source` label.
