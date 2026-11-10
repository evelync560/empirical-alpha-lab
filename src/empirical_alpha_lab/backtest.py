"""Small, transparent long-short backtest helpers."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestResult:
    name: str
    returns: pd.Series
    gross_returns: pd.Series
    costs: pd.Series
    weights: pd.DataFrame
    turnover: pd.Series
    metrics: dict[str, float]


def month_end_rebalance_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Return the last observed trading date in each calendar month."""

    if len(index) == 0:
        return pd.DatetimeIndex([])
    dates = pd.Series(index=index, data=index)
    return pd.DatetimeIndex(dates.groupby(index.to_period("M")).max().values)


def long_short_weights(
    signal: pd.Series,
    quantile: float = 0.20,
    min_names: int = 10,
) -> pd.Series:
    """Equal-weight top-minus-bottom quantile portfolio for one rebalance date."""

    if not 0 < quantile < 0.5:
        raise ValueError("quantile must be between 0 and 0.5")

    clean = signal.dropna().sort_values()
    weights = pd.Series(0.0, index=signal.index, dtype=float)
    if len(clean) < min_names:
        return weights

    n_side = max(1, int(np.floor(len(clean) * quantile)))
    shorts = clean.iloc[:n_side].index
    longs = clean.iloc[-n_side:].index
    weights.loc[longs] = 1.0 / len(longs)
    weights.loc[shorts] = -1.0 / len(shorts)
    return weights


def build_rebalance_weights(
    signals: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex | None = None,
    quantile: float = 0.20,
    min_names: int = 10,
) -> pd.DataFrame:
    """Build target weights on rebalance dates only."""

    if rebalance_dates is None:
        rebalance_dates = month_end_rebalance_dates(signals.index)

    rows: list[pd.Series] = []
    dates: list[pd.Timestamp] = []
    for dt in rebalance_dates:
        if dt not in signals.index:
            continue
        rows.append(long_short_weights(signals.loc[dt], quantile=quantile, min_names=min_names))
        dates.append(pd.Timestamp(dt))

    if not rows:
        return pd.DataFrame(columns=signals.columns, dtype=float)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(dates)).reindex(columns=signals.columns).fillna(0.0)


def backtest_long_short(
    prices: pd.DataFrame,
    signals: pd.DataFrame,
    name: str,
    quantile: float = 0.20,
    min_names: int = 10,
    cost_bps: float = 5.0,
) -> BacktestResult:
    """Run a monthly-rebalanced long-short factor backtest.

    Signals at date t become tradable on t+1 through a one-day weight shift.
    This convention keeps the implementation simple and avoids look-ahead.
    """

    prices, signals = prices.align(signals, join="inner", axis=0)
    common_cols = prices.columns.intersection(signals.columns)
    prices = prices.loc[:, common_cols]
    signals = signals.loc[:, common_cols]

    daily_stock_returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
    rebalance_weights = build_rebalance_weights(
        signals,
        quantile=quantile,
        min_names=min_names,
    )
    target_weights = rebalance_weights.reindex(daily_stock_returns.index).ffill().fillna(0.0)
    held_weights = target_weights.shift(1).fillna(0.0)

    gross_returns = (held_weights * daily_stock_returns).sum(axis=1, min_count=1).fillna(0.0)
    turnover = held_weights.diff().abs().sum(axis=1).fillna(held_weights.abs().sum(axis=1))
    costs = turnover * (cost_bps / 10_000.0)
    net_returns = gross_returns - costs
    metrics = compute_performance_metrics(net_returns, turnover)

    return BacktestResult(
        name=name,
        returns=net_returns.rename(name),
        gross_returns=gross_returns.rename(f"{name}_gross"),
        costs=costs.rename(f"{name}_costs"),
        weights=held_weights,
        turnover=turnover.rename(f"{name}_turnover"),
        metrics=metrics,
    )


def backtest_time_series_positions(
    prices: pd.DataFrame,
    positions: pd.DataFrame,
    name: str,
    cost_bps: float = 2.0,
    per_symbol_vol_target: float = 0.15,
    vol_lookback_days: int = 21,
) -> BacktestResult:
    """Backtest per-symbol time-series positions.

    Positions are signals observed at date t and traded on t+1. Portfolio PnL
    is the equal-weight average of per-symbol strategy PnLs.
    """

    prices, positions = prices.align(positions, join="inner", axis=0)
    common_cols = prices.columns.intersection(positions.columns)
    prices = prices.loc[:, common_cols]
    positions = positions.loc[:, common_cols].fillna(0.0).clip(lower=-1.0, upper=1.0)

    stock_returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    raw_strategy_returns = positions.shift(1).fillna(0.0) * stock_returns
    realized_vol = raw_strategy_returns.rolling(vol_lookback_days, min_periods=10).std() * sqrt(252)
    scale = (per_symbol_vol_target / realized_vol).clip(upper=1.0)
    scale = scale.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    target_positions = (positions * scale).clip(lower=-1.0, upper=1.0)
    held_positions = target_positions.shift(1).fillna(0.0)
    per_symbol_gross = held_positions * stock_returns
    gross_returns = per_symbol_gross.mean(axis=1).fillna(0.0)

    n_symbols = max(1, len(common_cols))
    turnover = target_positions.diff().abs().sum(axis=1).fillna(target_positions.abs().sum(axis=1))
    turnover = turnover / n_symbols
    costs = turnover * (cost_bps / 10_000.0)
    net_returns = gross_returns - costs
    metrics = compute_performance_metrics(net_returns, turnover)

    return BacktestResult(
        name=name,
        returns=net_returns.rename(name),
        gross_returns=gross_returns.rename(f"{name}_gross"),
        costs=costs.rename(f"{name}_costs"),
        weights=held_positions,
        turnover=turnover.rename(f"{name}_turnover"),
        metrics=metrics,
    )


def compute_performance_metrics(
    returns: pd.Series,
    turnover: pd.Series | None = None,
    periods_per_year: int = 252,
) -> dict[str, float]:
    """Compute compact performance metrics for a daily return series."""

    clean = returns.dropna().astype(float)
    if clean.empty:
        return {
            "total_return": 0.0,
            "annual_return": 0.0,
            "annual_volatility": 0.0,
            "sharpe": 0.0,
            "max_drawdown": 0.0,
            "hit_rate": 0.0,
            "avg_turnover": 0.0,
            "n_days": 0.0,
        }

    equity = (1.0 + clean).cumprod()
    total_return = equity.iloc[-1] - 1.0
    annual_return = equity.iloc[-1] ** (periods_per_year / len(clean)) - 1.0
    annual_vol = clean.std(ddof=1) * sqrt(periods_per_year) if len(clean) > 1 else 0.0
    sharpe = clean.mean() / clean.std(ddof=1) * sqrt(periods_per_year) if clean.std(ddof=1) > 0 else 0.0
    drawdown = equity / equity.cummax() - 1.0
    avg_turnover = float(turnover.reindex(clean.index).mean()) if turnover is not None else 0.0

    return {
        "total_return": float(total_return),
        "annual_return": float(annual_return),
        "annual_volatility": float(annual_vol),
        "sharpe": float(sharpe),
        "max_drawdown": float(drawdown.min()),
        "hit_rate": float((clean > 0).mean()),
        "avg_turnover": avg_turnover,
        "n_days": float(len(clean)),
    }


def combine_returns(results: list[BacktestResult], name: str = "combo") -> BacktestResult:
    """Equal-weight a list of already-computed factor return streams."""

    if not results:
        raise ValueError("At least one result is required")

    returns = pd.concat([r.returns for r in results], axis=1).mean(axis=1).rename(name)
    gross = pd.concat([r.gross_returns for r in results], axis=1).mean(axis=1).rename(f"{name}_gross")
    costs = pd.concat([r.costs for r in results], axis=1).mean(axis=1).rename(f"{name}_costs")
    turnover = pd.concat([r.turnover for r in results], axis=1).mean(axis=1).rename(f"{name}_turnover")
    all_columns = sorted(set().union(*(set(r.weights.columns) for r in results)))
    all_index = returns.index
    weights = sum(
        (r.weights.reindex(index=all_index, columns=all_columns).fillna(0.0) for r in results),
        start=pd.DataFrame(0.0, index=all_index, columns=all_columns),
    ) / len(results)
    metrics = compute_performance_metrics(returns, turnover)
    return BacktestResult(
        name=name,
        returns=returns,
        gross_returns=gross,
        costs=costs,
        weights=weights,
        turnover=turnover,
        metrics=metrics,
    )
