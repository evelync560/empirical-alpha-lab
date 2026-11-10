"""Plotting helpers for the research outputs."""

from __future__ import annotations

from math import sqrt
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PALETTE = {
    "momentum_12_1": "#007A78",
    "vol_adjusted_momentum": "#6F4E9B",
    "short_term_reversal": "#D1495B",
    "low_volatility": "#0EAD69",
    "dividend_yield_value": "#C98200",
    "cta_trend_10": "#3A6EA5",
    "equal_weight_combo": "#2D3142",
    "momentum_cta_combo": "#2D3142",
    "diversified_alpha_combo": "#17212B",
    "positive": "#0EAD69",
    "negative": "#D1495B",
    "muted": "#7A869A",
}

DISPLAY_NAMES = {
    "momentum_12_1": "Momentum 12-1",
    "vol_adjusted_momentum": "Vol-Adjusted Momentum",
    "short_term_reversal": "Short-Term Reversal",
    "low_volatility": "Low Volatility",
    "dividend_yield_value": "Dividend Yield Value",
    "cta_trend_10": "CTA Trend 10",
    "equal_weight_combo": "Equal-Weight Combo",
    "momentum_cta_combo": "Momentum + CTA Combo",
    "diversified_alpha_combo": "Diversified Alpha Combo",
}

COMBO_NAMES = {"equal_weight_combo", "momentum_cta_combo", "diversified_alpha_combo"}


def plot_equity_curve(factor_returns: pd.DataFrame, output_path: str | Path) -> None:
    _set_style()
    equity = (1.0 + factor_returns.fillna(0.0)).cumprod()
    fig, ax = plt.subplots(figsize=(11, 5.8))
    for col in equity.columns:
        ax.plot(
            equity.index,
            equity[col],
            label=_label(col),
            linewidth=2.2 if col in COMBO_NAMES else 1.8,
            color=_color(col),
        )
    fill_col = (
        "diversified_alpha_combo"
        if "diversified_alpha_combo" in equity
        else "equal_weight_combo"
    )
    if fill_col in equity:
        ax.fill_between(
            equity.index,
            equity[fill_col].to_numpy(),
            1.0,
            color=_color(fill_col),
            alpha=0.08,
        )
    ax.set_title("Cumulative performance of long-short factor portfolios")
    ax.set_xlabel("")
    ax.set_ylabel("Growth of $1")
    _finish_axis(ax)
    ax.legend(loc="upper left", frameon=False)
    _save_current_figure(output_path)


def plot_drawdown(factor_returns: pd.DataFrame, output_path: str | Path) -> None:
    _set_style()
    equity = (1.0 + factor_returns.fillna(0.0)).cumprod()
    drawdown = equity / equity.cummax() - 1.0
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for col in drawdown.columns:
        ax.plot(
            drawdown.index,
            drawdown[col],
            label=_label(col),
            linewidth=2.0 if col in COMBO_NAMES else 1.4,
            color=_color(col),
        )
    fill_col = (
        "diversified_alpha_combo"
        if "diversified_alpha_combo" in drawdown
        else "equal_weight_combo"
    )
    if fill_col in drawdown:
        ax.fill_between(
            drawdown.index,
            drawdown[fill_col].to_numpy(),
            0,
            color=PALETTE["negative"],
            alpha=0.10,
        )
    ax.set_title("Drawdown")
    ax.set_xlabel("")
    ax.set_ylabel("Drawdown")
    _finish_axis(ax)
    ax.legend(loc="lower left", frameon=False)
    _save_current_figure(output_path)


def plot_metric_bars(metrics: pd.DataFrame, output_path: str | Path) -> None:
    _set_style()
    fig_width = max(13, 1.35 * len(metrics.index) + 5)
    fig, axes = plt.subplots(1, 3, figsize=(fig_width, 4.8))
    chart_specs = [
        ("annual_return", "Annual Return", "{:.1%}"),
        ("sharpe", "Sharpe", "{:.2f}"),
        ("max_drawdown", "Max Drawdown", "{:.1%}"),
    ]
    colors = [_color(idx) for idx in metrics.index]
    for ax, (col, title, fmt) in zip(axes, chart_specs, strict=True):
        values = metrics[col].astype(float)
        ax.bar(range(len(values)), values, color=colors, width=0.58)
        ax.axhline(0, color="#263238", linewidth=0.9)
        ax.set_title(title)
        ax.set_xticks(range(len(values)))
        ax.set_xticklabels([_short_label(idx) for idx in values.index], rotation=25, ha="right")
        _finish_axis(ax)
        for i, value in enumerate(values):
            va = "bottom" if value >= 0 else "top"
            offset = 0.015 if value >= 0 else -0.015
            ax.text(i, value + offset, fmt.format(value), ha="center", va=va, fontsize=9)
    fig.suptitle("Performance Snapshot", fontsize=15, fontweight="bold", y=1.02)
    _save_current_figure(output_path)


def plot_research_dashboard(
    factor_returns: pd.DataFrame,
    metrics: pd.DataFrame,
    output_path: str | Path,
) -> None:
    """Create a polished one-page dashboard for presentation."""

    _set_style()
    returns = factor_returns.fillna(0.0)
    equity = (1.0 + returns).cumprod()
    drawdown = equity / equity.cummax() - 1.0
    rolling_sharpe = _rolling_sharpe(returns)

    fig = plt.figure(figsize=(16, 9.5))
    grid = fig.add_gridspec(2, 2, height_ratios=[1.25, 1], hspace=0.35, wspace=0.22)
    ax_equity = fig.add_subplot(grid[0, 0])
    ax_sharpe = fig.add_subplot(grid[0, 1])
    ax_drawdown = fig.add_subplot(grid[1, 0])
    ax_metrics = fig.add_subplot(grid[1, 1])

    for col in equity.columns:
        ax_equity.plot(equity.index, equity[col], label=_label(col), color=_color(col), linewidth=2.0)
    ax_equity.set_title("Growth of $1")
    ax_equity.set_ylabel("Cumulative value")
    _finish_axis(ax_equity)
    ax_equity.legend(frameon=False, loc="upper left", ncols=2)

    for col in rolling_sharpe.columns:
        ax_sharpe.plot(
            rolling_sharpe.index,
            rolling_sharpe[col],
            label=_label(col),
            color=_color(col),
            linewidth=1.8,
        )
    ax_sharpe.axhline(0, color="#263238", linewidth=0.9)
    ax_sharpe.set_title("Rolling 12-Month Sharpe")
    _finish_axis(ax_sharpe)

    for col in drawdown.columns:
        ax_drawdown.plot(
            drawdown.index,
            drawdown[col],
            label=_label(col),
            color=_color(col),
            linewidth=1.8,
        )
    ax_drawdown.fill_between(
        drawdown.index,
        drawdown.min(axis=1).to_numpy(),
        0,
        color=PALETTE["negative"],
        alpha=0.08,
    )
    ax_drawdown.set_title("Drawdown Profile")
    ax_drawdown.set_ylabel("Drawdown")
    _finish_axis(ax_drawdown)

    display = metrics["sharpe"].astype(float).sort_values()
    bar_colors = [_color(idx) for idx in display.index]
    ax_metrics.barh([_short_label(idx) for idx in display.index], display.values, color=bar_colors)
    ax_metrics.axvline(0, color="#263238", linewidth=0.9)
    ax_metrics.set_title("Sharpe by Strategy")
    _finish_axis(ax_metrics)
    for i, value in enumerate(display.values):
        if value >= 0:
            ax_metrics.text(
                value - 0.015, i, f"{value:.2f}", va="center", ha="right", fontsize=10, color="white"
            )
        else:
            ax_metrics.text(
                value + 0.015, i, f"{value:.2f}", va="center", ha="left", fontsize=10, color="white"
            )

    fig.suptitle("Empirical Alpha Lab Research Dashboard", fontsize=18, fontweight="bold", y=0.98)
    _save_current_figure(output_path)


def plot_monthly_return_heatmap(
    factor_returns: pd.DataFrame,
    output_path: str | Path,
    strategy: str = "equal_weight_combo",
) -> None:
    """Plot a calendar heatmap for the combo strategy's monthly returns."""

    _set_style()
    if strategy not in factor_returns:
        strategy = factor_returns.columns[-1]
    monthly = (1.0 + factor_returns[strategy].fillna(0.0)).resample("ME").prod() - 1.0
    table = monthly.to_frame("return")
    table["year"] = table.index.year
    table["month"] = table.index.month
    heat = table.pivot(index="year", columns="month", values="return").sort_index()
    heat = heat.reindex(columns=range(1, 13))

    fig, ax = plt.subplots(figsize=(12, max(4.8, 0.42 * len(heat))))
    values = heat.to_numpy(dtype=float)
    vmax = np.nanquantile(np.abs(values), 0.95)
    vmax = float(vmax) if np.isfinite(vmax) and vmax > 0 else 0.05
    image = ax.imshow(values, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)

    ax.set_title(f"Monthly Returns - {_label(strategy)}")
    ax.set_xticks(range(12))
    ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_yticks(range(len(heat.index)))
    ax.set_yticklabels(heat.index.astype(str))
    ax.tick_params(length=0)
    for row in range(values.shape[0]):
        for col in range(values.shape[1]):
            value = values[row, col]
            if np.isfinite(value):
                color = "white" if abs(value) > vmax * 0.55 else "#17212B"
                ax.text(col, row, f"{value:.1%}", ha="center", va="center", fontsize=8, color=color)
    cbar = fig.colorbar(image, ax=ax, fraction=0.025, pad=0.02)
    cbar.ax.set_ylabel("Monthly return", rotation=270, labelpad=15)
    for spine in ax.spines.values():
        spine.set_visible(False)
    _save_current_figure(output_path)


def plot_ic_diagnostics(ic_by_factor: pd.DataFrame, output_path: str | Path) -> None:
    """Plot rank-IC distribution and rolling mean diagnostics."""

    _set_style()
    clean = ic_by_factor.dropna(how="all")
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))

    for col in clean.columns:
        series = clean[col].dropna()
        axes[0].hist(series, bins=35, alpha=0.52, color=_color(col), label=_label(col))
    axes[0].axvline(0, color="#263238", linewidth=1)
    axes[0].set_title("Rank IC Distribution")
    axes[0].set_xlabel("21-day rank IC")
    axes[0].legend(frameon=False)
    _finish_axis(axes[0])

    rolling = clean.rolling(126, min_periods=42).mean()
    for col in rolling.columns:
        axes[1].plot(rolling.index, rolling[col], color=_color(col), label=_label(col), linewidth=1.8)
    axes[1].axhline(0, color="#263238", linewidth=1)
    axes[1].set_title("Rolling 6-Month Mean IC")
    _finish_axis(axes[1])

    means = clean.mean().sort_values()
    axes[2].barh(
        [_short_label(idx) for idx in means.index],
        means.values,
        color=[_color(idx) for idx in means.index],
    )
    axes[2].axvline(0, color="#263238", linewidth=1)
    axes[2].set_title("Average Rank IC")
    _finish_axis(axes[2])
    for i, value in enumerate(means.values):
        if value >= 0:
            axes[2].text(value + 0.0015, i, f"{value:.3f}", va="center", ha="left", fontsize=10)
        else:
            axes[2].text(
                value + 0.002, i, f"{value:.3f}", va="center", ha="left", fontsize=10, color="white"
            )

    fig.suptitle("Predictive Signal Diagnostics", fontsize=15, fontweight="bold", y=1.02)
    _save_current_figure(output_path)


def plot_correlation_heatmap(factor_returns: pd.DataFrame, output_path: str | Path) -> None:
    """Plot a compact correlation heatmap across factor return streams."""

    _set_style()
    corr = factor_returns.dropna(how="all").corr()
    size = max(6.8, 0.82 * len(corr.columns) + 2.4)
    fig, ax = plt.subplots(figsize=(size, size * 0.86))
    image = ax.imshow(corr.to_numpy(), cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_title("Factor Return Correlation")
    ax.set_xticks(range(len(corr.columns)))
    ax.set_xticklabels([_label(c) for c in corr.columns], rotation=25, ha="right")
    ax.set_yticks(range(len(corr.index)))
    ax.set_yticklabels([_label(c) for c in corr.index])
    ax.tick_params(length=0)
    for row in range(len(corr.index)):
        for col in range(len(corr.columns)):
            value = corr.iloc[row, col]
            ax.text(col, row, f"{value:.2f}", ha="center", va="center", fontsize=10)
    fig.colorbar(image, ax=ax, fraction=0.04, pad=0.04)
    for spine in ax.spines.values():
        spine.set_visible(False)
    _save_current_figure(output_path)


def plot_turnover(turnover: pd.DataFrame, output_path: str | Path) -> None:
    """Plot rolling average turnover by strategy."""

    _set_style()
    rolling = turnover.fillna(0.0).rolling(63, min_periods=21).mean()
    fig, ax = plt.subplots(figsize=(11, 4.8))
    for col in rolling.columns:
        name = col.removesuffix("_turnover")
        ax.plot(rolling.index, rolling[col], color=_color(name), label=_label(name), linewidth=1.8)
    ax.set_title("Rolling 3-Month Average Turnover")
    ax.set_ylabel("Daily turnover")
    _finish_axis(ax)
    ax.legend(frameon=False, loc="upper left")
    _save_current_figure(output_path)


def _save_current_figure(output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(path, dpi=160, bbox_inches="tight")
    plt.close()


def _rolling_sharpe(returns: pd.DataFrame, window: int = 252) -> pd.DataFrame:
    vol = returns.rolling(window, min_periods=63).std()
    mean = returns.rolling(window, min_periods=63).mean()
    return mean.div(vol.replace(0, np.nan)) * sqrt(252)


def _set_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#D6DAE0",
            "axes.labelcolor": "#263238",
            "axes.titlecolor": "#17212B",
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "font.size": 10,
            "grid.color": "#D6DAE0",
            "grid.linestyle": "-",
            "grid.linewidth": 0.7,
            "xtick.color": "#455A64",
            "ytick.color": "#455A64",
            "legend.fontsize": 9,
        }
    )


def _finish_axis(ax: plt.Axes) -> None:
    ax.grid(True, alpha=0.55)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#D6DAE0")
    ax.spines["bottom"].set_color("#D6DAE0")


def _label(name: object) -> str:
    return DISPLAY_NAMES.get(str(name), str(name).replace("_", " ").title())


def _short_label(name: object) -> str:
    labels = {
        "momentum_12_1": "Momentum",
        "vol_adjusted_momentum": "Vol-Mom",
        "short_term_reversal": "Reversal",
        "low_volatility": "Low-Vol",
        "dividend_yield_value": "Value",
        "cta_trend_10": "CTA",
        "equal_weight_combo": "Combo",
        "momentum_cta_combo": "Mom+CTA",
        "diversified_alpha_combo": "Alpha Combo",
    }
    return labels.get(str(name), _label(name))


def _color(name: object) -> str:
    return PALETTE.get(str(name), "#607D8B")
