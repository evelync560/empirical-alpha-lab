# Onboarding Practice Labs & Solutions

Welcome to the onboarding practice labs. These exercises are designed to help new team members and research interns get up to speed with our data infrastructure and quantitative analysis workflows.

## Lab Overview

### 1. Database Connection Practice (`06_database_connection_practice.ipynb`)
- **Focus**: ClickHouse database connectivity, executing SQL queries, and basic data health diagnostic checks.
- **Tasks**:
  - Establish a connection using `clickhouse_connect` with environment defaults.
  - Query raw daily bar prices for `AAPL` from the `market_data.bars_1d` table.
  - Analyze coverage across different sources, checking row counts, date ranges, and unique symbol counts.
  - Implement diagnostics to check for zero/negative prices, negative volumes, and business date gaps.

### 2. Quantitative Data Analysis Practice (`07_data_analysis_practice.ipynb`)
- **Focus**: Data manipulation in Pandas, metric calculation (annualized return, volatility, Sharpe ratio), rolling correlation, and drawdown analysis.
- **Tasks**:
  - Load prices for five major tech stocks (`AAPL`, `MSFT`, `GOOGL`, `NVDA`, `AMZN`) and calculate daily returns.
  - Compute performance metrics.
  - Plot cumulative returns.
  - Analyze rolling return correlation.
  - Implement a drawdown function to find maximum peak-to-trough drawdowns and their corresponding dates.

## Solutions

The corresponding solutions with working Python code and outputs can be found in the current folder:
- [06_database_connection_practice_sol.ipynb](file:///srv/projects/empirical-alpha-lab/notebooks/solutions/06_database_connection_practice_sol.ipynb)
- [07_data_analysis_practice_sol.ipynb](file:///srv/projects/empirical-alpha-lab/notebooks/solutions/07_data_analysis_practice_sol.ipynb)

These notebooks should be executed in an environment with the virtual environment activated:
```bash
source .venv/bin/activate
jupyter notebook
```
