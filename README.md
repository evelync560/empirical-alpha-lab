# Empirical Alpha Lab

A compact empirical asset pricing project designed for an early undergraduate
student who wants a project that is academically credible, technically concrete,
and useful for future empirical finance / hedge fund / research-assistant
applications.

The project tests a transparent menu of equity signals:

- **Cross-sectional momentum**: buy recent winners and short recent losers.
- **Vol-adjusted momentum**: scale the same momentum idea by realized volatility.
- **Short-term reversal**: test whether recent losers rebound over the next month.
- **Low-volatility**: test whether calmer stocks have better risk-adjusted returns.
- **Dividend-yield value proxy**: test whether higher-yielding stocks outperform.
- **10-name CTA trend alpha**: trade each liquid stock from its own trend rules.

The project now supports both a compact 40-stock core universe and a larger
100+ name liquid large-cap universe for broader alpha exploration.

![Research dashboard](outputs/research_dashboard.png)

## What You Will Learn

By completing and presenting this project, the student should be able to explain:

- How to turn an economic hypothesis into a measurable trading signal.
- The difference between **cross-sectional** signals and **time-series**
  trend-following signals.
- How to build a simple long-short factor portfolio.
- Why backtests must avoid look-ahead bias by trading signals with a delay.
- How transaction costs, turnover, volatility, and drawdown affect performance.
- Why a negative result can still be academically useful.
- How to communicate results with charts, tables, and honest limitations.

The intended learning outcome is not "I built a production trading system." It
is: **I designed, tested, evaluated, and explained a small empirical finance
research question in Python.**

## Why This Project Is Useful

For academic / empirical finance applications, this project demonstrates:

- Hypothesis-driven research design.
- Familiarity with classic asset-pricing ideas such as momentum and value.
- Ability to distinguish signal intuition from realized empirical performance.
- Clear discussion of limitations, including survivorship bias and proxy choice.

For hedge fund / quant internship conversations, this project demonstrates:

- Practical data handling in Python.
- Portfolio construction and backtesting.
- Risk-adjusted evaluation using Sharpe, drawdown, turnover, and hit rate.
- A broader alpha menu covering momentum, reversal, low-volatility, value, and
  a 10-name CTA trend sleeve.
- Ability to explain both what worked and what did not.

## Research Question

Do simple momentum, reversal, defensive, value, and trend-following signals earn
positive risk-adjusted returns in a liquid US large-cap universe?

## Economic Motivation

**Momentum** follows the empirical finding that medium-term winners often
continue to outperform medium-term losers, associated with the Jegadeesh and
Titman return-continuation literature.

**Vol-adjusted momentum** asks whether momentum works better after penalizing
high-volatility names. **Short-term reversal** tests whether recent losers are
temporarily oversold. **Low volatility** tests a classic defensive-equity effect.

**Value** follows the idea that cheaper assets may earn higher expected returns.
This project uses trailing dividend yield as a stable observable proxy. It is
not a full Fama-French book-to-market implementation, and that limitation should
be stated clearly.

**CTA trend following** follows the time-series momentum / managed-futures
literature. Instead of ranking stocks against each other, each symbol receives
its own long/flat/short-style exposure from its own price history. This is the
main successful alpha in the project.

## Technical Stack

- **Python 3.10+**
- **pandas** for tabular data manipulation.
- **NumPy / SciPy** for numerical calculations.
- **matplotlib** for charts and research visuals.
- **yfinance** as the public-data fallback source.
- **clickhouse-connect** for optional local ClickHouse data access.
- **pytest** for small regression tests.
- **uv** for lightweight environment and dependency management.

No machine learning model is required for this version. That is deliberate: the
student should be able to explain every line of the signal logic.

## Project Goals

The project is successful if it produces:

- A clean research question and economic motivation.
- At least one positive, defensible alpha.
- A visible null result that can be discussed honestly.
- Reproducible outputs from one command.
- Charts that can be used in a presentation or interview.
- A CV bullet supported by actual files and results.

Core-universe headline results from the current yfinance verification run:

| Strategy | Annual Return | Sharpe | Max Drawdown | Interpretation |
|---|---:|---:|---:|---|
| `cta_trend_10` | ~9.9% | ~1.17 | ~-12.1% | Main successful alpha |
| `momentum_cta_combo` | ~6.1% | ~0.52 | ~-20.6% | Best simple blend |
| `momentum_12_1` | ~1.4% | ~0.17 | ~-43.1% | Weak standalone baseline |
| `vol_adjusted_momentum` | ~0.5% | ~0.12 | ~-45.2% | Still weak after vol scaling |
| `short_term_reversal` | ~-7.3% | ~-0.31 | ~-66.7% | High-turnover null result |
| `low_volatility` | ~-16.4% | ~-0.67 | ~-88.8% | Negative in this construction |
| `dividend_yield_value` | ~-12.6% | ~-0.48 | ~-79.9% | Academic null result |
| `diversified_alpha_combo` | ~-2.5% | ~-0.28 | ~-32.7% | Needs signal refinement |

In the expanded-universe verification run, `momentum_cta_combo` improved to
approximately **Sharpe 0.57** with **max drawdown -18.6%**, while the new
cross-sectional alphas remained mixed or negative as standalone portfolios.

## Deliverables

Running the study creates the following outputs in `outputs/`:

- `summary.md`: written research summary and headline metrics.
- `portfolio_metrics.csv`: numerical performance table.
- `factor_returns.csv`: daily return streams for each strategy.
- `rank_ic.csv`: cross-sectional rank-IC diagnostics for each stock-selection signal.
- `turnover.csv`: daily turnover by strategy.
- `research_dashboard.png`: one-page dashboard for presentation.
- `equity_curve.png`: growth of $1 for all strategies.
- `drawdown.png`: drawdown curves.
- `monthly_return_heatmap.png`: monthly return heatmap for the diversified alpha combo.
- `rank_ic_diagnostics.png`: IC distribution and rolling IC diagnostics.
- `factor_correlation_heatmap.png`: return correlation between strategies.
- `turnover_trend.png`: rolling turnover chart.

![Monthly return heatmap](outputs/monthly_return_heatmap.png)

![Rank IC diagnostics](outputs/rank_ic_diagnostics.png)

## Core Functions To Understand

The code is intentionally small. These are the most important functions to read:

- `load_price_data()` in `src/empirical_alpha_lab/data.py`
  - Tries local ClickHouse first.
  - Falls back to yfinance if ClickHouse is unavailable.
  - Returns clean adjusted prices and dividends.

- `compute_momentum_signal()` in `src/empirical_alpha_lab/factors.py`
  - Computes 12-1 momentum: past 12-month return, skipping the most recent month.

- `compute_vol_adjusted_momentum_signal()` in `src/empirical_alpha_lab/factors.py`
  - Divides 12-1 momentum by trailing realized volatility.

- `compute_short_term_reversal_signal()` in `src/empirical_alpha_lab/factors.py`
  - Ranks recent 1-month losers higher than recent winners.

- `compute_low_volatility_signal()` in `src/empirical_alpha_lab/factors.py`
  - Ranks lower realized-volatility stocks higher.

- `compute_value_signal()` in `src/empirical_alpha_lab/factors.py`
  - Computes trailing dividend yield as a simple value proxy.

- `compute_cta_trend_positions()` in `src/empirical_alpha_lab/factors.py`
  - Builds the successful CTA trend alpha from four simple rules:
    12-1 time-series momentum, Donchian breakout, 50/200 moving-average cross,
    and vol-scaled time-series momentum.

- `backtest_long_short()` in `src/empirical_alpha_lab/backtest.py`
  - Converts cross-sectional signals into top-minus-bottom quintile portfolios.

- `backtest_time_series_positions()` in `src/empirical_alpha_lab/backtest.py`
  - Backtests per-symbol trend-following positions with a one-day trading delay.

- `plot_research_dashboard()` in `src/empirical_alpha_lab/plots.py`
  - Produces the main presentation chart.

The one-command orchestrator is:

- `scripts/run_study.py`

## Run It

Using `uv`:

```bash
cd /srv/projects/empirical-alpha-lab
uv run --extra dev python3 scripts/run_study.py
uv run --extra dev python3 scripts/run_study.py --universe expanded --output-dir outputs_expanded
uv run --extra dev pytest
```

Using a standard virtual environment:

```bash
cd /srv/projects/empirical-alpha-lab
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 scripts/run_study.py
python3 scripts/run_study.py --universe expanded --output-dir outputs_expanded
pytest
```

Universe controls:

```bash
# Built-in compact universe, useful for quick reproducible demos.
python3 scripts/run_study.py --universe core

# Built-in larger universe for broader alpha exploration.
python3 scripts/run_study.py --universe expanded --output-dir outputs_expanded

# External universe file, comma or newline separated, with # comments allowed.
python3 scripts/run_study.py --universe-file data/universes/expanded_large_cap.txt

# Explicit symbols override both named universes and universe files.
python3 scripts/run_study.py --symbols AAPL,MSFT,NVDA,SPY
```

## Optional ClickHouse Configuration

The loader first tries `market_data.bars_1d` on local ClickHouse. Configure it
with environment variables when credentials are available:

```bash
export CLICKHOUSE_HOST=localhost
export CLICKHOUSE_PORT=8123
export CLICKHOUSE_USER=default
export CLICKHOUSE_PASSWORD=your_password
python3 scripts/run_study.py
```

If ClickHouse is unavailable, credentials are missing, or the table does not
have matching rows, the script falls back to yfinance. If ClickHouse only has a
partial universe, the loader now fills missing requested symbols from yfinance
and returns a combined dataset.

## Suggested Presentation Structure

1. **Research question**: Can simple factor and trend signals earn positive
   risk-adjusted returns?
2. **Data**: Liquid US large-cap stocks, adjusted daily prices, dividends.
3. **Signals**: Momentum, vol-adjusted momentum, reversal, low-volatility,
   dividend-yield value, and CTA trend-following.
4. **Portfolio construction**: Long-short quintiles for factors; per-symbol
   positions for CTA.
5. **Results**: Compare realized returns, Sharpe, drawdown, turnover, and rank IC.
6. **Risk discussion**: Drawdown, turnover, concentration, survivorship bias.
7. **Conclusion**: A small empirical study can still produce a credible,
   explainable alpha and teach disciplined research practice.

## Notebooks and Onboarding Practice Labs

The `notebooks/` directory contains guided project walkthroughs and hands-on onboarding labs:

1. `01_empirical_alpha_study.ipynb`: end-to-end research overview.
2. `02_data_universe_pipeline.ipynb`: data loading, universe design, and coverage checks.
3. `03_signal_engineering_lab.ipynb`: signal formulas, alignment, and rank IC.
4. `04_backtest_and_risk_lab.ipynb`: weights, one-day delay, costs, turnover, and risk.
5. `05_alpha_research_extensions.ipynb`: parameter sweeps and next-step alpha experiments.
6. `06_database_connection_practice.ipynb`: onboarding lab on connecting to ClickHouse, querying, and checking data health.
7. `07_data_analysis_practice.ipynb`: onboarding lab on returns calculation, performance metrics (Sharpe), correlations, and drawdowns.
8. `08_normalization_and_allocation.ipynb`: bilingual walkthrough of how a raw feature is normalized and how rank IC becomes a tradeable long-short allocation.

Reference solutions for the onboarding labs are available in the subfolder:
- [notebooks/solutions/](file:///srv/projects/empirical-alpha-lab/notebooks/solutions/)

### Methodology Notes / 方法论文档

- [docs/feature_normalization_and_allocation_guide.md](file:///srv/projects/empirical-alpha-lab/docs/feature_normalization_and_allocation_guide.md):
  bilingual guide on normalization / feature engineering and the exact chain that
  turns rank IC into a dollar-neutral allocation. Companion to notebook 08.
- [docs/signal_design_and_combination_faq.md](file:///srv/projects/empirical-alpha-lab/docs/signal_design_and_combination_faq.md):
  signal conventions ("higher = better") and how return streams are combined.

## Interactive Research Dashboard

The project integrates an interactive Quant Dashboard to run and evaluate strategy combinations visually. It runs as a zero-dependency server using Python's built-in libraries.

To run the dashboard:

```bash
cd /srv/projects/empirical-alpha-lab
source .venv/bin/activate
python scripts/run_dashboard.py
```

This starts the local web server and automatically opens http://localhost:8050 in your default browser. You can select universes (core, expanded, cta, or custom), adjust start/end dates, modify transaction costs, choose quantile sizes, and run backtests interactively. The dashboard displays:
- Cumulative equity curves ($1 growth) and drawdown charts.
- Annualized performance tables (return, volatility, Sharpe, turnover, etc.).
- Strategy return correlation heatmaps.
- Calendar heatmaps showing monthly performance for combos.


## CV Bullet

Built a Python empirical asset pricing project testing cross-sectional momentum,
vol-adjusted momentum, short-term reversal, low-volatility, dividend-yield value,
and a 10-name trend-following alpha on liquid US equities, including configurable
universes, portfolio backtesting, transaction costs, Sharpe/drawdown analysis,
rank-IC diagnostics, and presentation-ready research charts.

## Limitations

- The named universes are current large-cap samples, so they are not
  survivorship-bias-free CRSP universes.
- The value factor is dividend yield, not full book-to-market.
- The CTA trend strategy is directional and concentrated in 10 liquid names; it
  should be discussed as trend-following, not market-neutral stock selection.
- The backtest is educational and vectorized; it does not model intraday
  execution, borrow constraints, taxes, or live trading infrastructure.
