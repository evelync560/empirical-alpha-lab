#!/usr/bin/env python3
"""Build the guided project notebooks.

The notebooks are JSON documents, so keeping their source cells here makes
future edits less brittle than hand-editing generated notebook metadata.
"""

from __future__ import annotations

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = PROJECT_ROOT / "notebooks"


def main() -> None:
    NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)
    for filename, title, cells in NOTEBOOKS:
        write_notebook(NOTEBOOK_DIR / filename, title, cells)


def write_notebook(path: Path, title: str, cells: list[dict[str, str]]) -> None:
    notebook = {
        "cells": [
            make_cell(cell["type"], cell["source"], cell_id=f"cell-{idx:03d}")
            for idx, cell in enumerate(cells)
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.12",
            },
            "title": title,
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def make_cell(cell_type: str, source: str, cell_id: str) -> dict[str, object]:
    cell: dict[str, object] = {
        "cell_type": cell_type,
        "id": cell_id,
        "metadata": {},
        "source": source.splitlines(keepends=True),
    }
    if cell_type == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    return cell


def md(source: str) -> dict[str, str]:
    return {"type": "markdown", "source": source.strip() + "\n"}


def code(source: str) -> dict[str, str]:
    return {"type": "code", "source": source.strip() + "\n"}


COMMON_SETUP = r"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path.cwd().resolve()
if PROJECT_ROOT.name == "notebooks":
    PROJECT_ROOT = PROJECT_ROOT.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

pd.set_option("display.max_columns", 20)
pd.set_option("display.float_format", "{:.4f}".format)

PROJECT_ROOT
"""


NOTEBOOKS = [
    (
        "01_empirical_alpha_study.ipynb",
        "Empirical Alpha Study",
        [
            md(
                """
# Empirical Alpha Lab

This notebook is the high-level research walkthrough. The question is:

> Do simple momentum, reversal, defensive, value, and trend-following signals
> earn positive risk-adjusted returns in a liquid US equity universe?

The goal is not to memorize the output. The goal is to understand how a research
idea becomes data, signal, portfolio, diagnostics, and an honest conclusion.
"""
            ),
            md(
                """
## 1. Setup

The project uses a `src/` layout. We add `src` to `sys.path` so the notebook can
import the same package used by the command-line script.
"""
            ),
            code(COMMON_SETUP),
            code(
                """
from empirical_alpha_lab.backtest import (
    backtest_long_short,
    backtest_time_series_positions,
    combine_returns,
)
from empirical_alpha_lab.data import CTA_UNIVERSE, load_price_data, resolve_universe
from empirical_alpha_lab.factors import (
    compute_cta_trend_positions,
    compute_low_volatility_signal,
    compute_momentum_signal,
    compute_short_term_reversal_signal,
    compute_value_signal,
    compute_vol_adjusted_momentum_signal,
    forward_returns,
    rank_ic_by_date,
)
"""
            ),
            md(
                """
## 2. Load A Research Universe

Start with the compact `core` universe. Change `UNIVERSE_NAME` to `expanded`
when you want a broader cross-section. The loader tries ClickHouse first, then
uses yfinance when local data is missing or unavailable.
"""
            ),
            code(
                """
UNIVERSE_NAME = "core"  # try "expanded" after the first successful run
cross_sectional_symbols = resolve_universe(UNIVERSE_NAME)
data_symbols = list(dict.fromkeys([*cross_sectional_symbols, *CTA_UNIVERSE]))

data = load_price_data(symbols=data_symbols, start="2015-01-01")
prices = data.prices
dividends = data.dividends

cs_symbols = [s for s in cross_sectional_symbols if s in prices.columns]
cta_symbols = [s for s in CTA_UNIVERSE if s in prices.columns]
cs_prices = prices.loc[:, cs_symbols]
cs_dividends = dividends.loc[:, cs_symbols]
cta_prices = prices.loc[:, cta_symbols]

{
    "source": data.source,
    "message": data.message,
    "all_price_shape": prices.shape,
    "cross_sectional_shape": cs_prices.shape,
    "cta_shape": cta_prices.shape,
}
"""
            ),
            md(
                """
## 3. Build Signals

Each signal is a date x symbol DataFrame. Higher values mean the stock ranks
better for a long-short cross-sectional portfolio.
"""
            ),
            code(
                """
signals = {
    "momentum_12_1": compute_momentum_signal(cs_prices),
    "vol_adjusted_momentum": compute_vol_adjusted_momentum_signal(cs_prices),
    "short_term_reversal": compute_short_term_reversal_signal(cs_prices),
    "low_volatility": compute_low_volatility_signal(cs_prices),
    "dividend_yield_value": compute_value_signal(cs_prices, cs_dividends),
}
cta_positions = compute_cta_trend_positions(cta_prices)

pd.DataFrame({name: signal.stack().describe() for name, signal in signals.items()}).T
"""
            ),
            md(
                """
## 4. Backtest Each Strategy

Cross-sectional signals are traded monthly with a one-day delay. CTA positions
are daily time-series positions, also shifted by one day before PnL is measured.
"""
            ),
            code(
                """
factor_results = [
    backtest_long_short(cs_prices, signal, name=name, cost_bps=5.0)
    for name, signal in signals.items()
]
result_by_name = {result.name: result for result in factor_results}

cta_result = backtest_time_series_positions(
    cta_prices,
    cta_positions,
    name="cta_trend_10",
    cost_bps=2.0,
)
momentum_cta_combo = combine_returns(
    [result_by_name["momentum_12_1"], cta_result],
    name="momentum_cta_combo",
)
diversified_alpha_combo = combine_returns(
    [
        result_by_name["vol_adjusted_momentum"],
        result_by_name["short_term_reversal"],
        result_by_name["low_volatility"],
        cta_result,
    ],
    name="diversified_alpha_combo",
)

all_results = [*factor_results, cta_result, momentum_cta_combo, diversified_alpha_combo]
metrics = pd.DataFrame({result.name: result.metrics for result in all_results}).T
metrics[["annual_return", "annual_volatility", "sharpe", "max_drawdown", "avg_turnover"]].round(4)
"""
            ),
            md(
                """
## 5. Rank IC Diagnostics

Rank IC asks: if we rank stocks by today's signal, does that ranking predict the
next 21 trading days of returns?
"""
            ),
            code(
                """
fwd_21d = forward_returns(cs_prices, horizon_days=21)
ic = pd.DataFrame(
    {name: rank_ic_by_date(signal, fwd_21d) for name, signal in signals.items()}
)

ic_summary = pd.DataFrame(
    {
        "mean_rank_ic": ic.mean(),
        "rank_ic_tstat": ic.mean() / ic.std(ddof=1) * np.sqrt(ic.count()),
        "observations": ic.count(),
    }
)
ic_summary.round(4)
"""
            ),
            md(
                """
## 6. Interpretation Checklist

Use this checklist when reading the results:

- Did the strategy make money after transaction costs?
- Is Sharpe positive, and is drawdown tolerable?
- Does rank IC agree with realized portfolio returns?
- Is turnover so high that the signal may be hard to monetize?
- What limitation would you say first if challenged?
"""
            ),
            code(
                """
factor_returns = pd.concat([result.returns for result in all_results], axis=1)
equity = (1.0 + factor_returns.fillna(0.0)).cumprod()
equity.tail()
"""
            ),
        ],
    ),
    (
        "02_data_universe_pipeline.ipynb",
        "Data And Universe Pipeline",
        [
            md(
                """
# Data And Universe Pipeline

This notebook focuses on the engineering path from ticker list to clean aligned
price matrices. The main ideas are reproducibility, clear data-source messages,
and explicit universe choices.
"""
            ),
            code(COMMON_SETUP),
            code(
                """
from empirical_alpha_lab.data import (
    CTA_UNIVERSE,
    DEFAULT_UNIVERSE,
    EXPANDED_UNIVERSE,
    load_price_data,
    load_symbol_file,
    resolve_universe,
)
"""
            ),
            md(
                """
## 1. Named Universes

`core` is compact and fast. `expanded` gives a broader cross-section. The CTA
symbols are kept separate because the time-series trend sleeve has its own role.
"""
            ),
            code(
                """
core = resolve_universe("core")
expanded = resolve_universe("expanded")

pd.DataFrame(
    {
        "universe": ["core", "expanded", "cta"],
        "n_symbols": [len(core), len(expanded), len(CTA_UNIVERSE)],
        "first_symbols": [core[:8], expanded[:8], list(CTA_UNIVERSE[:8])],
    }
)
"""
            ),
            md(
                """
## 2. Universe Files

Universe files are useful when the research list should change without editing
Python code. The file supports comments, one ticker per line, or comma-separated
tickers.
"""
            ),
            code(
                """
universe_file = PROJECT_ROOT / "data" / "universes" / "expanded_large_cap.txt"
file_symbols = load_symbol_file(universe_file)

{
    "path": str(universe_file.relative_to(PROJECT_ROOT)),
    "n_symbols": len(file_symbols),
    "matches_builtin_expanded": file_symbols == expanded,
}
"""
            ),
            md(
                """
## 3. Load Prices

The loader returns a `PriceData` object:

- `prices`: adjusted close, date x symbol
- `dividends`: cash dividends, date x symbol
- `source`: where the data came from
- `message`: what happened during loading
"""
            ),
            code(
                """
UNIVERSE_NAME = "core"
requested_symbols = list(dict.fromkeys([*resolve_universe(UNIVERSE_NAME), *CTA_UNIVERSE]))
data = load_price_data(symbols=requested_symbols, start="2015-01-01")

{
    "source": data.source,
    "message": data.message,
    "prices_shape": data.prices.shape,
    "dividends_shape": data.dividends.shape,
    "first_date": data.prices.index.min(),
    "last_date": data.prices.index.max(),
}
"""
            ),
            md(
                """
## 4. Check Coverage And Missingness

Good research starts with boring checks. Before signals, verify coverage,
missing data, and whether the loaded columns match the requested universe.
"""
            ),
            code(
                """
coverage = pd.DataFrame(
    {
        "non_null_prices": data.prices.notna().sum(),
        "missing_prices": data.prices.isna().sum(),
        "first_valid_date": data.prices.apply(lambda s: s.first_valid_index()),
        "last_valid_date": data.prices.apply(lambda s: s.last_valid_index()),
    }
)
coverage.sort_values("missing_prices", ascending=False).head(10)
"""
            ),
            code(
                """
missing_requested = [s for s in requested_symbols if s not in data.prices.columns]
extra_loaded = [s for s in data.prices.columns if s not in requested_symbols]

{
    "requested": len(requested_symbols),
    "loaded": len(data.prices.columns),
    "missing_requested": missing_requested,
    "extra_loaded": extra_loaded,
}
"""
            ),
            md(
                """
## 5. Discussion Prompt

If `expanded` uses ClickHouse plus yfinance, is that acceptable? Usually yes for
an exploratory run, as long as the summary clearly reports the source. For a
production-grade study, you would cache the expanded universe in one local table
and freeze the data snapshot.
"""
            ),
        ],
    ),
    (
        "03_signal_engineering_lab.ipynb",
        "Signal Engineering Lab",
        [
            md(
                """
# Signal Engineering Lab

This notebook builds the stock-selection signals step by step. The key habit is
to ask: what information is available at date `t`, and what return am I trying
to predict after date `t`?
"""
            ),
            code(COMMON_SETUP),
            code(
                """
from empirical_alpha_lab.data import CTA_UNIVERSE, load_price_data, resolve_universe
from empirical_alpha_lab.factors import (
    compute_low_volatility_signal,
    compute_momentum_signal,
    compute_short_term_reversal_signal,
    compute_value_signal,
    compute_vol_adjusted_momentum_signal,
    forward_returns,
    rank_ic_by_date,
)
"""
            ),
            code(
                """
symbols = resolve_universe("core")
data = load_price_data(symbols=list(dict.fromkeys([*symbols, *CTA_UNIVERSE])), start="2015-01-01")
prices = data.prices.loc[:, [s for s in symbols if s in data.prices.columns]]
dividends = data.dividends.loc[:, prices.columns]

prices.tail()
"""
            ),
            md(
                """
## 1. Momentum Formula

Classic 12-1 momentum uses:

`price[t - 21] / price[t - 252] - 1`

The 21-day skip avoids mixing medium-term momentum with very short-term reversal.
"""
            ),
            code(
                """
momentum = compute_momentum_signal(prices)

symbol = "AAPL"
dt = momentum[symbol].dropna().index[-1]
manual = prices[symbol].shift(21).loc[dt] / prices[symbol].shift(252).loc[dt] - 1.0

{
    "date": dt,
    "function_value": momentum.loc[dt, symbol],
    "manual_value": manual,
}
"""
            ),
            md(
                """
## 2. Vol-Adjusted Momentum

Vol-adjusted momentum asks whether a smoother winner deserves a higher rank than
a very volatile winner.
"""
            ),
            code(
                """
vol_mom = compute_vol_adjusted_momentum_signal(prices)

snapshot_date = prices.index[-30]
pd.DataFrame(
    {
        "momentum": momentum.loc[snapshot_date],
        "vol_adjusted_momentum": vol_mom.loc[snapshot_date],
    }
).dropna().sort_values("vol_adjusted_momentum", ascending=False).head(10)
"""
            ),
            md(
                """
## 3. Reversal And Low Volatility

Reversal ranks recent losers higher. Low volatility ranks stocks with lower
realized volatility higher. These are intentionally simple baselines.
"""
            ),
            code(
                """
reversal = compute_short_term_reversal_signal(prices)
low_vol = compute_low_volatility_signal(prices)
value = compute_value_signal(prices, dividends)

latest = prices.index[-1]
pd.DataFrame(
    {
        "reversal": reversal.loc[latest],
        "low_volatility": low_vol.loc[latest],
        "dividend_yield_value": value.loc[latest],
    }
).dropna().rank(ascending=False).head()
"""
            ),
            md(
                """
## 4. Rank IC

Rank IC is a first diagnostic before building a portfolio. It does not include
transaction costs or position sizing, but it tells us whether the signal ranking
has predictive information.
"""
            ),
            code(
                """
signals = {
    "momentum_12_1": momentum,
    "vol_adjusted_momentum": vol_mom,
    "short_term_reversal": reversal,
    "low_volatility": low_vol,
    "dividend_yield_value": value,
}
fwd = forward_returns(prices, horizon_days=21)
ic = pd.DataFrame({name: rank_ic_by_date(signal, fwd) for name, signal in signals.items()})

pd.DataFrame(
    {
        "mean_ic": ic.mean(),
        "t_stat": ic.mean() / ic.std(ddof=1) * np.sqrt(ic.count()),
        "positive_ic_rate": (ic > 0).mean(),
    }
).sort_values("mean_ic", ascending=False).round(4)
"""
            ),
            md(
                """
## 5. Engineering Notes

- Signals should be vectorized DataFrames when possible.
- Avoid using future prices inside today's signal.
- Keep raw signal construction separate from portfolio construction.
- A signal with positive IC can still lose money if turnover and implementation
  costs are too high.
"""
            ),
        ],
    ),
    (
        "04_backtest_and_risk_lab.ipynb",
        "Backtest And Risk Lab",
        [
            md(
                """
# Backtest And Risk Lab

This notebook focuses on portfolio construction, turnover, transaction costs,
and risk metrics. The most important engineering detail is the one-day delay:
signals observed at date `t` are traded at `t + 1`.
"""
            ),
            code(COMMON_SETUP),
            code(
                """
from empirical_alpha_lab.backtest import (
    backtest_long_short,
    backtest_time_series_positions,
    combine_returns,
    long_short_weights,
)
from empirical_alpha_lab.data import CTA_UNIVERSE, load_price_data, resolve_universe
from empirical_alpha_lab.factors import (
    compute_cta_trend_positions,
    compute_momentum_signal,
    compute_short_term_reversal_signal,
)
"""
            ),
            code(
                """
symbols = resolve_universe("core")
data = load_price_data(symbols=list(dict.fromkeys([*symbols, *CTA_UNIVERSE])), start="2015-01-01")
cs_symbols = [s for s in symbols if s in data.prices.columns]
cta_symbols = [s for s in CTA_UNIVERSE if s in data.prices.columns]

cs_prices = data.prices.loc[:, cs_symbols]
cta_prices = data.prices.loc[:, cta_symbols]

momentum = compute_momentum_signal(cs_prices)
reversal = compute_short_term_reversal_signal(cs_prices)
cta_positions = compute_cta_trend_positions(cta_prices)
"""
            ),
            md(
                """
## 1. One Rebalance Date

`long_short_weights` converts one cross-sectional signal row into equal-weight
longs and shorts. Positive weights are longs; negative weights are shorts.
"""
            ),
            code(
                """
sample_date = momentum.dropna(how="all").index[-1]
weights = long_short_weights(momentum.loc[sample_date], quantile=0.20, min_names=10)

pd.DataFrame(
    {
        "signal": momentum.loc[sample_date],
        "weight": weights,
    }
).sort_values("weight")
"""
            ),
            md(
                """
## 2. Strategy Backtests

Compare a slower medium-term momentum strategy with a faster reversal strategy.
The reversal strategy often has much higher turnover.
"""
            ),
            code(
                """
mom_result = backtest_long_short(cs_prices, momentum, name="momentum_12_1", cost_bps=5.0)
rev_result = backtest_long_short(cs_prices, reversal, name="short_term_reversal", cost_bps=5.0)
cta_result = backtest_time_series_positions(
    cta_prices,
    cta_positions,
    name="cta_trend_10",
    cost_bps=2.0,
)
combo = combine_returns([mom_result, cta_result], name="momentum_cta_combo")

results = [mom_result, rev_result, cta_result, combo]
metrics = pd.DataFrame({result.name: result.metrics for result in results}).T
metrics[["annual_return", "annual_volatility", "sharpe", "max_drawdown", "avg_turnover"]].round(4)
"""
            ),
            md(
                """
## 3. Cost Sensitivity

A research result that only works at zero cost is fragile. Test cost assumptions
before believing a high-turnover signal.
"""
            ),
            code(
                """
cost_grid = [0.0, 2.0, 5.0, 10.0, 25.0]
cost_rows = []
for cost in cost_grid:
    result = backtest_long_short(
        cs_prices,
        reversal,
        name=f"reversal_cost_{cost:g}",
        cost_bps=cost,
    )
    row = result.metrics | {"cost_bps": cost}
    cost_rows.append(row)

pd.DataFrame(cost_rows).set_index("cost_bps")[
    ["annual_return", "sharpe", "max_drawdown", "avg_turnover"]
].round(4)
"""
            ),
            md(
                """
## 4. Equity And Drawdown

Equity curves show compounding. Drawdowns show the pain path.
"""
            ),
            code(
                """
returns = pd.concat([result.returns for result in results], axis=1)
equity = (1.0 + returns.fillna(0.0)).cumprod()
drawdown = equity / equity.cummax() - 1.0

display(equity.tail())
display(drawdown.min().sort_values().to_frame("max_drawdown"))
"""
            ),
            md(
                """
## 5. Reading The Result Like A Researcher

Ask:

- Is the return coming from a plausible economic effect?
- Is the drawdown survivable?
- Is turnover realistic?
- Does the result depend on one or two symbols?
- What would happen if costs doubled?
"""
            ),
        ],
    ),
    (
        "05_alpha_research_extensions.ipynb",
        "Alpha Research Extensions",
        [
            md(
                """
# Alpha Research Extensions

This notebook is a sandbox for improving weak or mixed signals. The example
focuses on short-term reversal because it can show positive rank IC while still
losing money after turnover and costs.
"""
            ),
            code(COMMON_SETUP),
            code(
                """
from empirical_alpha_lab.backtest import backtest_long_short
from empirical_alpha_lab.data import CTA_UNIVERSE, load_price_data, resolve_universe
from empirical_alpha_lab.factors import (
    compute_short_term_reversal_signal,
    forward_returns,
    rank_ic_by_date,
)
"""
            ),
            md(
                """
## 1. Choose A Universe

Start with `core` for speed. Switch to `expanded` when you want to test whether
a result survives a broader stock universe.
"""
            ),
            code(
                """
UNIVERSE_NAME = "core"
symbols = resolve_universe(UNIVERSE_NAME)
data = load_price_data(symbols=list(dict.fromkeys([*symbols, *CTA_UNIVERSE])), start="2015-01-01")
prices = data.prices.loc[:, [s for s in symbols if s in data.prices.columns]]

{"source": data.source, "message": data.message, "shape": prices.shape}
"""
            ),
            md(
                """
## 2. Reversal Lookback Sweep

We test several lookback windows. A good notebook experiment should produce a
small table, not hundreds of manual cells.
"""
            ),
            code(
                """
lookbacks = [5, 10, 21, 42, 63]
rows = []
fwd_21d = forward_returns(prices, horizon_days=21)

for lookback in lookbacks:
    signal = compute_short_term_reversal_signal(prices, lookback_days=lookback)
    ic = rank_ic_by_date(signal, fwd_21d)
    result = backtest_long_short(
        prices,
        signal,
        name=f"reversal_{lookback}d",
        cost_bps=5.0,
    )
    rows.append(
        {
            "lookback_days": lookback,
            "mean_rank_ic": ic.mean(),
            "rank_ic_tstat": ic.mean() / ic.std(ddof=1) * np.sqrt(ic.count()),
            **result.metrics,
        }
    )

sweep = pd.DataFrame(rows).set_index("lookback_days")
sweep[["mean_rank_ic", "rank_ic_tstat", "annual_return", "sharpe", "avg_turnover"]].round(4)
"""
            ),
            md(
                """
## 3. Quantile Sweep

Narrower quantiles make a more concentrated portfolio. Wider quantiles diversify
more names. Neither is automatically better.
"""
            ),
            code(
                """
quantiles = [0.10, 0.15, 0.20, 0.30]
signal = compute_short_term_reversal_signal(prices, lookback_days=21)
rows = []

for quantile in quantiles:
    result = backtest_long_short(
        prices,
        signal,
        name=f"reversal_q{quantile:.2f}",
        quantile=quantile,
        min_names=10,
        cost_bps=5.0,
    )
    rows.append({"quantile": quantile, **result.metrics})

pd.DataFrame(rows).set_index("quantile")[
    ["annual_return", "sharpe", "max_drawdown", "avg_turnover"]
].round(4)
"""
            ),
            md(
                """
## 4. New Signal Template

Use this template when adding another signal. Keep it simple first. Then test
coverage, IC, turnover, and cost sensitivity.
"""
            ),
            code(
                """
def compute_placeholder_signal(prices: pd.DataFrame) -> pd.DataFrame:
    \"\"\"Example template: replace this with a real hypothesis.\"\"\"

    returns = prices.pct_change(fill_method=None)
    trailing_mean = returns.rolling(63, min_periods=21).mean()
    trailing_vol = returns.rolling(63, min_periods=21).std()
    return trailing_mean.div(trailing_vol.replace(0.0, np.nan))


candidate = compute_placeholder_signal(prices)
candidate_ic = rank_ic_by_date(candidate, fwd_21d)
candidate_result = backtest_long_short(prices, candidate, name="placeholder_signal")

{
    "mean_rank_ic": candidate_ic.mean(),
    "rank_ic_tstat": candidate_ic.mean() / candidate_ic.std(ddof=1) * np.sqrt(candidate_ic.count()),
    "sharpe": candidate_result.metrics["sharpe"],
    "max_drawdown": candidate_result.metrics["max_drawdown"],
}
"""
            ),
            md(
                """
## 5. Research Log Prompt

For every experiment, write down:

- Hypothesis: why should this signal work?
- Data: which universe and dates?
- Construction: exact formula and rebalance rule.
- Result: return, Sharpe, drawdown, turnover, IC.
- Decision: keep, revise, or reject.
"""
            ),
        ],
    ),
]


if __name__ == "__main__":
    main()
