"""Empirical Alpha Lab: a small empirical asset pricing research toolkit."""

from empirical_alpha_lab.backtest import BacktestResult, backtest_long_short, backtest_time_series_positions
from empirical_alpha_lab.data import CTA_UNIVERSE, DEFAULT_UNIVERSE, PriceData, load_price_data
from empirical_alpha_lab.factors import (
    compute_cta_trend_positions,
    compute_momentum_signal,
    compute_value_signal,
)

__all__ = [
    "BacktestResult",
    "CTA_UNIVERSE",
    "DEFAULT_UNIVERSE",
    "PriceData",
    "backtest_long_short",
    "backtest_time_series_positions",
    "compute_cta_trend_positions",
    "compute_momentum_signal",
    "compute_value_signal",
    "load_price_data",
]
