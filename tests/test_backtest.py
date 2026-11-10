from __future__ import annotations

import pandas as pd
import pytest

from empirical_alpha_lab.backtest import (
    backtest_long_short,
    backtest_time_series_positions,
    combine_returns,
    compute_performance_metrics,
    long_short_weights,
)


def test_long_short_weights_are_balanced() -> None:
    signal = pd.Series({f"S{i}": float(i) for i in range(20)})
    weights = long_short_weights(signal, quantile=0.2, min_names=10)

    assert weights[weights > 0].sum() == pytest.approx(1.0)
    assert weights[weights < 0].sum() == pytest.approx(-1.0)
    assert weights.sum() == pytest.approx(0.0)


def test_performance_metrics_on_constant_returns() -> None:
    returns = pd.Series([0.001] * 252, index=pd.bdate_range("2020-01-01", periods=252))
    metrics = compute_performance_metrics(returns)

    assert metrics["total_return"] > 0
    assert metrics["annual_return"] > 0
    assert metrics["max_drawdown"] == pytest.approx(0.0)
    assert metrics["hit_rate"] == pytest.approx(1.0)


def test_backtest_shifts_weights_to_avoid_same_day_signal_trading() -> None:
    idx = pd.bdate_range("2020-01-01", periods=70)
    symbols = [f"S{i}" for i in range(20)]
    prices = pd.DataFrame(100.0, index=idx, columns=symbols)
    rebalance_date = pd.Timestamp("2020-01-31")
    next_trading_day = pd.Timestamp("2020-02-03")
    prices.loc[next_trading_day:, "S19"] = 110.0

    signals = pd.DataFrame(0.0, index=idx, columns=symbols)
    signals.loc[rebalance_date, "S19"] = 10.0
    signals.loc[rebalance_date, "S0"] = -10.0

    result = backtest_long_short(prices, signals, name="toy", min_names=10, cost_bps=0)

    assert result.weights.loc[rebalance_date].abs().sum() == pytest.approx(0.0)
    assert result.weights.loc[next_trading_day].abs().sum() > 0


def test_time_series_backtest_accepts_direct_positions() -> None:
    idx = pd.bdate_range("2020-01-01", periods=80)
    prices = pd.DataFrame({"AAA": [100.0 + i for i in range(80)]}, index=idx)
    positions = pd.DataFrame({"AAA": 1.0}, index=idx)

    result = backtest_time_series_positions(prices, positions, name="trend", cost_bps=0)

    assert result.returns.sum() > 0
    assert result.weights.max().max() <= 1.0


def test_combine_returns_handles_different_weight_universes() -> None:
    idx = pd.bdate_range("2020-01-01", periods=80)
    prices_a = pd.DataFrame({"AAA": [100.0 + i for i in range(80)]}, index=idx)
    pos_a = pd.DataFrame({"AAA": 1.0}, index=idx)
    prices_b = pd.DataFrame({"BBB": [100.0 + i for i in range(80)]}, index=idx)
    pos_b = pd.DataFrame({"BBB": 1.0}, index=idx)

    a = backtest_time_series_positions(prices_a, pos_a, name="a", cost_bps=0)
    b = backtest_time_series_positions(prices_b, pos_b, name="b", cost_bps=0)
    combo = combine_returns([a, b], name="combo")

    assert set(combo.weights.columns) == {"AAA", "BBB"}
    assert combo.metrics["n_days"] == pytest.approx(80.0)
