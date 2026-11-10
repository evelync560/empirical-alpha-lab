"""Factor definitions used in the study."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_momentum_signal(
    prices: pd.DataFrame,
    lookback_days: int = 252,
    skip_days: int = 21,
) -> pd.DataFrame:
    """Compute classic 12-1 momentum.

    At date t, the signal is price[t - skip] / price[t - lookback] - 1.
    Skipping the most recent month avoids mixing medium-term momentum with
    short-term reversal. The next-day backtest shift is handled separately.
    """

    if lookback_days <= skip_days:
        raise ValueError("lookback_days must be greater than skip_days")
    return prices.shift(skip_days) / prices.shift(lookback_days) - 1.0


def compute_vol_adjusted_momentum_signal(
    prices: pd.DataFrame,
    lookback_days: int = 252,
    skip_days: int = 21,
    vol_lookback_days: int = 126,
) -> pd.DataFrame:
    """Compute 12-1 momentum scaled by trailing realized volatility."""

    if vol_lookback_days <= 1:
        raise ValueError("vol_lookback_days must be greater than 1")
    momentum = compute_momentum_signal(
        prices,
        lookback_days=lookback_days,
        skip_days=skip_days,
    )
    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
    min_periods = min(vol_lookback_days, max(21, vol_lookback_days // 2))
    realized_vol = returns.shift(skip_days).rolling(
        vol_lookback_days,
        min_periods=min_periods,
    ).std() * np.sqrt(252)
    return momentum.div(realized_vol.replace(0.0, np.nan))


def compute_short_term_reversal_signal(
    prices: pd.DataFrame,
    lookback_days: int = 21,
) -> pd.DataFrame:
    """Rank recent losers higher to test short-horizon reversal."""

    if lookback_days <= 0:
        raise ValueError("lookback_days must be positive")
    recent_return = prices / prices.shift(lookback_days) - 1.0
    return -recent_return


def compute_low_volatility_signal(
    prices: pd.DataFrame,
    lookback_days: int = 126,
) -> pd.DataFrame:
    """Rank lower realized volatility names higher."""

    if lookback_days <= 1:
        raise ValueError("lookback_days must be greater than 1")
    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)
    min_periods = min(lookback_days, max(21, lookback_days // 2))
    realized_vol = returns.rolling(
        lookback_days,
        min_periods=min_periods,
    ).std() * np.sqrt(252)
    return -realized_vol


def compute_value_signal(
    prices: pd.DataFrame,
    dividends: pd.DataFrame,
    trailing_days: int = 252,
) -> pd.DataFrame:
    """Compute a dividend-yield value proxy.

    This is intentionally modest: it is not full Fama-French book-to-market.
    It gives the student a stable, observable value proxy that works with both
    yfinance and the local daily-bar table.
    """

    if trailing_days <= 0:
        raise ValueError("trailing_days must be positive")
    aligned_dividends = dividends.reindex_like(prices).fillna(0.0)
    trailing_cash = aligned_dividends.rolling(trailing_days, min_periods=63).sum()
    return trailing_cash / prices


def compute_cta_trend_positions(
    prices: pd.DataFrame,
    momentum_lookback_days: int = 252,
    momentum_skip_days: int = 21,
    donchian_window: int = 20,
    fast_ma: int = 50,
    slow_ma: int = 200,
    vol_target: float = 0.15,
    vol_lookback_days: int = 21,
) -> pd.DataFrame:
    """Compute a simple per-symbol trend-following CTA position.

    This educational version mirrors the strongest portable idea from the
    larger research platform: combine several transparent trend rules on a
    small liquid universe, then average them per symbol.
    """

    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan)

    tsm = np.sign(prices.shift(momentum_skip_days) / prices.shift(momentum_lookback_days) - 1.0)
    tsm = tsm.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    realized_vol = returns.rolling(vol_lookback_days, min_periods=10).std() * np.sqrt(252)
    vol_scaled_tsm = (tsm * (vol_target / realized_vol).clip(upper=1.0))
    vol_scaled_tsm = vol_scaled_tsm.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    fast = prices.rolling(fast_ma, min_periods=fast_ma).mean()
    slow = prices.rolling(slow_ma, min_periods=slow_ma).mean()
    ma_cross = (fast > slow).astype(float).fillna(0.0)

    donchian = _donchian_long_flat_positions(prices, window=donchian_window)

    positions = (tsm + vol_scaled_tsm + ma_cross + donchian) / 4.0
    return positions.clip(lower=-1.0, upper=1.0).fillna(0.0)


def forward_returns(prices: pd.DataFrame, horizon_days: int = 21) -> pd.DataFrame:
    """Forward returns used for information coefficient diagnostics."""

    if horizon_days <= 0:
        raise ValueError("horizon_days must be positive")
    return prices.shift(-horizon_days) / prices - 1.0


def rank_ic_by_date(signal: pd.DataFrame, fwd_returns: pd.DataFrame) -> pd.Series:
    """Cross-sectional Spearman rank IC for each date."""

    common_index = signal.index.intersection(fwd_returns.index)
    common_columns = signal.columns.intersection(fwd_returns.columns)
    signal = signal.loc[common_index, common_columns]
    fwd_returns = fwd_returns.loc[common_index, common_columns]

    ics: dict[pd.Timestamp, float] = {}
    for dt in common_index:
        x = signal.loc[dt]
        y = fwd_returns.loc[dt]
        valid = x.notna() & y.notna()
        if valid.sum() >= 10:
            ics[dt] = x[valid].corr(y[valid], method="spearman")
    return pd.Series(ics, name="rank_ic").dropna()


def _donchian_long_flat_positions(prices: pd.DataFrame, window: int) -> pd.DataFrame:
    upper = prices.rolling(window, min_periods=window).max().shift(1)
    lower = prices.rolling(window, min_periods=window).min().shift(1)
    out = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)

    for symbol in prices.columns:
        state = 0.0
        for dt in prices.index:
            price = prices.at[dt, symbol]
            upper_band = upper.at[dt, symbol]
            lower_band = lower.at[dt, symbol]
            if pd.isna(price) or pd.isna(upper_band) or pd.isna(lower_band):
                out.at[dt, symbol] = 0.0
                continue
            if price > upper_band:
                state = 1.0
            elif price < lower_band:
                state = 0.0
            out.at[dt, symbol] = state
    return out
