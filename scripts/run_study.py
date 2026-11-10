#!/usr/bin/env python3
"""Run the Empirical Alpha Lab factor study end to end."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from empirical_alpha_lab.backtest import (  # noqa: E402
    backtest_long_short,
    backtest_time_series_positions,
    combine_returns,
)
from empirical_alpha_lab.data import (  # noqa: E402
    CTA_UNIVERSE,
    UNIVERSES,
    load_price_data,
    load_symbol_file,
    resolve_universe,
)
from empirical_alpha_lab.factors import (  # noqa: E402
    compute_cta_trend_positions,
    compute_low_volatility_signal,
    compute_momentum_signal,
    compute_short_term_reversal_signal,
    compute_vol_adjusted_momentum_signal,
    compute_value_signal,
    forward_returns,
    rank_ic_by_date,
)
from empirical_alpha_lab.plots import (  # noqa: E402
    plot_correlation_heatmap,
    plot_drawdown,
    plot_equity_curve,
    plot_ic_diagnostics,
    plot_metric_bars,
    plot_monthly_return_heatmap,
    plot_research_dashboard,
    plot_turnover,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a simple empirical factor study.")
    parser.add_argument("--start", default="2015-01-01", help="Inclusive start date")
    parser.add_argument("--end", default=None, help="Inclusive end date; omit for latest")
    parser.add_argument(
        "--symbols",
        default=None,
        help="Comma-separated ticker list; overrides --universe and --universe-file",
    )
    parser.add_argument(
        "--universe",
        default="core",
        choices=sorted(UNIVERSES),
        help="Named cross-sectional universe to use when --symbols is omitted",
    )
    parser.add_argument(
        "--universe-file",
        default=None,
        help="Text file of comma or newline separated tickers; ignored when --symbols is set",
    )
    parser.add_argument("--output-dir", default=str(PROJECT_ROOT / "outputs"))
    parser.add_argument("--cost-bps", type=float, default=5.0)
    parser.add_argument("--quantile", type=float, default=0.20)
    parser.add_argument("--min-names", type=int, default=10)
    parser.add_argument(
        "--no-clickhouse",
        action="store_true",
        help="Skip ClickHouse and use yfinance directly",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    symbols, universe_label = _resolve_symbols(args)
    data_symbols = _ordered_union(symbols, CTA_UNIVERSE)

    data = load_price_data(
        symbols=data_symbols,
        start=args.start,
        end=args.end,
        prefer_clickhouse=not args.no_clickhouse,
    )
    print(data.message)
    print(f"Cross-sectional universe requested: {len(symbols)} symbols ({universe_label})")
    print(f"Universe after data cleaning: {len(data.prices.columns)} symbols")

    cross_sectional_symbols = [s for s in symbols if s in data.prices.columns]
    cta_symbols = [s for s in CTA_UNIVERSE if s in data.prices.columns]

    cross_sectional_prices = data.prices.loc[:, cross_sectional_symbols]
    cross_sectional_dividends = data.dividends.loc[:, cross_sectional_symbols]
    cta_prices = data.prices.loc[:, cta_symbols]

    cross_sectional_signals = {
        "momentum_12_1": compute_momentum_signal(cross_sectional_prices),
        "vol_adjusted_momentum": compute_vol_adjusted_momentum_signal(cross_sectional_prices),
        "short_term_reversal": compute_short_term_reversal_signal(cross_sectional_prices),
        "low_volatility": compute_low_volatility_signal(cross_sectional_prices),
        "dividend_yield_value": compute_value_signal(
            cross_sectional_prices,
            cross_sectional_dividends,
        ),
    }
    cta_positions = compute_cta_trend_positions(cta_prices)

    factor_results = [
        backtest_long_short(
            cross_sectional_prices,
            signal,
            name=name,
            quantile=args.quantile,
            min_names=args.min_names,
            cost_bps=args.cost_bps,
        )
        for name, signal in cross_sectional_signals.items()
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
    all_results = [
        *factor_results,
        cta_result,
        momentum_cta_combo,
        diversified_alpha_combo,
    ]

    factor_returns = pd.concat([r.returns for r in all_results], axis=1)
    factor_returns.index.name = "date"
    factor_returns.to_csv(output_dir / "factor_returns.csv")

    metrics = pd.DataFrame({r.name: r.metrics for r in all_results}).T
    fwd_21d = forward_returns(cross_sectional_prices, horizon_days=21)
    ic_by_factor = pd.DataFrame(
        {
            name: rank_ic_by_date(signal, fwd_21d)
            for name, signal in cross_sectional_signals.items()
        }
    )
    ic_by_factor.index.name = "date"
    ic_by_factor.to_csv(output_dir / "rank_ic.csv")
    ic_summary = pd.DataFrame({col: _ic_summary(ic_by_factor[col]) for col in ic_by_factor}).T
    metrics = metrics.join(ic_summary)
    metrics.to_csv(output_dir / "portfolio_metrics.csv")

    turnover = pd.concat([r.turnover for r in all_results], axis=1)
    turnover.index.name = "date"
    turnover.to_csv(output_dir / "turnover.csv")

    plot_equity_curve(factor_returns, output_dir / "equity_curve.png")
    plot_drawdown(factor_returns, output_dir / "drawdown.png")
    plot_metric_bars(metrics, output_dir / "factor_metric_bars.png")
    plot_research_dashboard(factor_returns, metrics, output_dir / "research_dashboard.png")
    plot_monthly_return_heatmap(
        factor_returns,
        output_dir / "monthly_return_heatmap.png",
        strategy="diversified_alpha_combo",
    )
    plot_ic_diagnostics(ic_by_factor, output_dir / "rank_ic_diagnostics.png")
    plot_correlation_heatmap(factor_returns, output_dir / "factor_correlation_heatmap.png")
    plot_turnover(turnover, output_dir / "turnover_trend.png")
    _write_summary(
        output_dir / "summary.md",
        data,
        metrics,
        factor_returns,
        args,
        universe_label=universe_label,
        n_requested_cross_sectional=len(symbols),
        n_cross_sectional=len(cross_sectional_symbols),
        n_cta=len(cta_symbols),
    )

    print(f"Wrote outputs to {output_dir}")
    print(metrics[["annual_return", "annual_volatility", "sharpe", "max_drawdown"]].round(3))


def _resolve_symbols(args: argparse.Namespace) -> tuple[list[str], str]:
    if args.symbols:
        return _parse_symbols(args.symbols), "custom --symbols"
    if args.universe_file:
        return load_symbol_file(args.universe_file), f"file:{args.universe_file}"
    return resolve_universe(args.universe), args.universe


def _parse_symbols(text: str) -> list[str]:
    out: list[str] = []
    for symbol in text.split(","):
        clean = symbol.strip().upper().replace(".", "-")
        if clean and clean not in out:
            out.append(clean)
    if not out:
        raise ValueError("At least one symbol is required")
    return out


def _ordered_union(first: list[str], second: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for symbol in [*first, *second]:
        if symbol not in out:
            out.append(symbol)
    return out


def _ic_summary(ic: pd.Series) -> dict[str, float]:
    clean = ic.dropna()
    if clean.empty:
        return {"rank_ic_mean": 0.0, "rank_ic_tstat": 0.0}
    tstat = clean.mean() / clean.std(ddof=1) * (len(clean) ** 0.5) if clean.std(ddof=1) > 0 else 0.0
    return {"rank_ic_mean": float(clean.mean()), "rank_ic_tstat": float(tstat)}


def _write_summary(
    path: Path,
    data,
    metrics: pd.DataFrame,
    factor_returns: pd.DataFrame,
    args: argparse.Namespace,
    universe_label: str,
    n_requested_cross_sectional: int,
    n_cross_sectional: int,
    n_cta: int,
) -> None:
    metrics_display = metrics[
        [
            "annual_return",
            "annual_volatility",
            "sharpe",
            "max_drawdown",
            "hit_rate",
            "avg_turnover",
            "rank_ic_mean",
            "rank_ic_tstat",
        ]
    ].round(4)
    metrics_display = metrics_display.astype(object).where(pd.notna(metrics_display), "")

    lines = [
        "# Empirical Alpha Lab - Results Summary",
        "",
        "## Research Question",
        "",
        "Do simple momentum, reversal, defensive, value, and trend-following "
        "signals earn positive risk-adjusted returns in a liquid US equity universe?",
        "",
        "## Data",
        "",
        f"- Source used: `{data.source}`",
        f"- Message: {data.message}",
        f"- Date range: {factor_returns.index.min().date()} to {factor_returns.index.max().date()}",
        f"- Cross-sectional universe requested: `{universe_label}` "
        f"({n_requested_cross_sectional} symbols)",
        f"- Cross-sectional universe after cleaning: {n_cross_sectional} symbols",
        f"- CTA trend universe after cleaning: {n_cta} symbols",
        "",
        "## Methodology",
        "",
        "- Cross-sectional momentum: past 12-month return skipping the most recent month.",
        "- Vol-adjusted momentum: the same 12-1 signal divided by trailing realized volatility.",
        "- Short-term reversal: recent 1-month losers are ranked higher than recent winners.",
        "- Low-volatility signal: lower trailing realized-volatility names are ranked higher.",
        "- Value proxy: trailing 12-month dividend yield, retained as a transparent "
        "academic baseline.",
        "- CTA trend alpha: 10 liquid names using 12-1 TSM, Donchian breakout, "
        "MA cross, and vol-scaled TSM rules.",
        "- Portfolio construction: cross-sectional signals use monthly top-minus-bottom "
        "quintiles; CTA uses per-symbol positions traded with a one-day delay.",
        "- Diversified alpha combo: equal-weight blend of vol-adjusted momentum, "
        "short-term reversal, low volatility, and CTA trend.",
        f"- Transaction cost assumptions: {args.cost_bps:.1f} bps for cross-sectional "
        "rebalances; 2.0 bps for liquid CTA name turnover.",
        "",
        "## Visual Outputs",
        "",
        "- `research_dashboard.png`: one-page view of equity curves, drawdowns, "
        "rolling Sharpe, and headline Sharpe ratios.",
        "- `monthly_return_heatmap.png`: calendar-style return map for the "
        "diversified alpha combo.",
        "- `rank_ic_diagnostics.png`: distribution and rolling average of cross-sectional rank IC.",
        "- `factor_correlation_heatmap.png`: correlation across factor return streams.",
        "- `turnover_trend.png`: rolling turnover by strategy.",
        "",
        "## Results",
        "",
        metrics_display.to_markdown(),
        "",
        "## Interpretation",
        "",
        "This run compares classic academic baselines with a broader alpha menu. "
        "The value proxy remains a useful null-result candidate, while reversal, "
        "low-volatility, and vol-adjusted momentum give the project more room for "
        "research triage across predictive IC, realized return, turnover, and drawdown.",
        "",
        "## Limitations",
        "",
        "- The named universes are current large-cap samples, so they are not fully "
        "survivorship-bias-free CRSP-style universes.",
        "- The value signal is dividend yield, a stable observable proxy, not full "
        "book-to-market.",
        "- The CTA trend alpha is directional and concentrated in 10 liquid names; "
        "it should be discussed as trend-following, not market-neutral stock selection.",
        "- The backtest is vectorized and educational; it is not a production trading system.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
