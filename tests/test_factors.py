from __future__ import annotations

import pandas as pd
import pytest

from empirical_alpha_lab.factors import (
    compute_cta_trend_positions,
    compute_low_volatility_signal,
    compute_momentum_signal,
    compute_short_term_reversal_signal,
    compute_vol_adjusted_momentum_signal,
    compute_value_signal,
)


def test_momentum_uses_lookback_and_skip_without_future_data() -> None:
    idx = pd.bdate_range("2020-01-01", periods=300)
    prices = pd.DataFrame(
        {
            "AAA": range(100, 400),
            "BBB": range(200, 500),
        },
        index=idx,
        dtype=float,
    )

    signal = compute_momentum_signal(prices, lookback_days=252, skip_days=21)
    dt = idx[260]

    expected = prices.shift(21).loc[dt, "AAA"] / prices.shift(252).loc[dt, "AAA"] - 1.0
    assert signal.loc[dt, "AAA"] == pytest.approx(expected)
    assert signal.iloc[:252].isna().all().all()


def test_value_signal_is_trailing_dividend_yield() -> None:
    idx = pd.bdate_range("2020-01-01", periods=90)
    prices = pd.DataFrame({"AAA": 100.0, "BBB": 50.0}, index=idx)
    dividends = pd.DataFrame(0.0, index=idx, columns=prices.columns)
    dividends.loc[idx[10], "AAA"] = 1.0
    dividends.loc[idx[80], "AAA"] = 9.0

    signal = compute_value_signal(prices, dividends, trailing_days=63)

    assert signal.loc[idx[70], "AAA"] == pytest.approx(0.01)
    assert signal.loc[idx[70], "BBB"] == pytest.approx(0.0)


def test_vol_adjusted_momentum_scales_by_lagged_realized_volatility() -> None:
    idx = pd.bdate_range("2020-01-01", periods=12)
    prices = pd.DataFrame(
        {"AAA": [100, 101, 103, 106, 110, 115, 121, 128, 136, 145, 155, 166]},
        index=idx,
    )

    signal = compute_vol_adjusted_momentum_signal(
        prices,
        lookback_days=6,
        skip_days=2,
        vol_lookback_days=4,
    )
    returns = prices.pct_change(fill_method=None)
    expected_momentum = (
        prices.shift(2).loc[idx[8], "AAA"] / prices.shift(6).loc[idx[8], "AAA"] - 1.0
    )
    expected_vol = returns.shift(2).rolling(4, min_periods=4).std().loc[idx[8], "AAA"] * (252**0.5)

    assert signal.loc[idx[8], "AAA"] == pytest.approx(expected_momentum / expected_vol)


def test_short_term_reversal_ranks_recent_losers_higher() -> None:
    idx = pd.bdate_range("2020-01-01", periods=5)
    prices = pd.DataFrame(
        {
            "WINNER": [100, 101, 102, 103, 104],
            "LOSER": [100, 99, 98, 97, 96],
        },
        index=idx,
    )

    signal = compute_short_term_reversal_signal(prices, lookback_days=4)

    assert signal.loc[idx[-1], "LOSER"] > signal.loc[idx[-1], "WINNER"]


def test_low_volatility_ranks_smoother_names_higher() -> None:
    idx = pd.bdate_range("2020-01-01", periods=80)
    prices = pd.DataFrame(
        {
            "SMOOTH": [100.0 + i * 0.1 for i in range(80)],
            "CHOPPY": [100.0 + ((-1) ** i) * 3 + i * 0.1 for i in range(80)],
        },
        index=idx,
    )

    signal = compute_low_volatility_signal(prices, lookback_days=40)

    assert signal.loc[idx[-1], "SMOOTH"] > signal.loc[idx[-1], "CHOPPY"]


def test_cta_positions_are_bounded_and_aligned() -> None:
    idx = pd.bdate_range("2020-01-01", periods=320)
    prices = pd.DataFrame(
        {
            "AAA": [100.0 + i * 0.2 for i in range(320)],
            "BBB": [100.0 - i * 0.1 for i in range(320)],
        },
        index=idx,
    )

    positions = compute_cta_trend_positions(prices)

    assert positions.index.equals(prices.index)
    assert positions.columns.equals(prices.columns)
    assert positions.max().max() <= 1.0
    assert positions.min().min() >= -1.0
