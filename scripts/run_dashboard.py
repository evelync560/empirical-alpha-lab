#!/usr/bin/env python3
"""Lightweight web server serving the Quant Research & Performance Dashboard."""

from __future__ import annotations

import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import webbrowser

# Add project src to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pandas as pd
import numpy as np

from empirical_alpha_lab.data import (
    CTA_UNIVERSE,
    UNIVERSES,
    load_price_data,
    resolve_universe,
)
from empirical_alpha_lab.factors import (
    compute_momentum_signal,
    compute_vol_adjusted_momentum_signal,
    compute_short_term_reversal_signal,
    compute_low_volatility_signal,
    compute_value_signal,
    compute_cta_trend_positions,
)
from empirical_alpha_lab.backtest import (
    backtest_long_short,
    backtest_time_series_positions,
    combine_returns,
)

class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler supporting static asset delivery and REST API endpoints."""

    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        # 1. API Endpoint: Fetch lists of tickers per universe
        if path == "/api/universes":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = {
                "core": list(UNIVERSES["core"]),
                "expanded": list(UNIVERSES["expanded"]),
                "cta": list(CTA_UNIVERSE),
            }
            self.wfile.write(json.dumps(data).encode("utf-8"))
            return

        # 2. API Endpoint: Execute backtests dynamically
        elif path == "/api/run_backtest":
            params = urllib.parse.parse_qs(parsed_url.query)
            try:
                universe_name = params.get("universe", ["core"])[0]
                start_date = params.get("start", ["2015-01-01"])[0]
                end_date = params.get("end", [None])[0]
                if end_date == "":
                    end_date = None
                
                cost_bps = float(params.get("cost_bps", [5.0])[0])
                quantile = float(params.get("quantile", [0.20])[0])
                min_names = int(params.get("min_names", [10])[0])
                no_clickhouse = params.get("no_clickhouse", ["false"])[0].lower() == "true"

                # Resolve tickers to load
                if universe_name in UNIVERSES:
                    symbols = resolve_universe(universe_name)
                    universe_label = universe_name
                elif universe_name == "cta":
                    symbols = list(CTA_UNIVERSE)
                    universe_label = "cta"
                else:
                    # Treat universe_name as custom comma-separated list of symbols
                    symbols = [s.strip().upper().replace(".", "-") for s in universe_name.split(",")]
                    symbols = [s for s in symbols if s]
                    universe_label = "custom"

                if not symbols:
                    self._send_error_response(400, "No symbols provided or parsed.")
                    return

                # Load data (including CTA symbols for trend component)
                data_symbols = []
                for s in [*symbols, *CTA_UNIVERSE]:
                    if s not in data_symbols:
                        data_symbols.append(s)

                data = load_price_data(
                    symbols=data_symbols,
                    start=start_date,
                    end=end_date,
                    prefer_clickhouse=not no_clickhouse,
                )

                if data.prices.empty:
                    self._send_error_response(400, "No price data returned from database/yfinance.")
                    return

                # Align symbols that are actually available in loaded dataset
                cross_sectional_symbols = [s for s in symbols if s in data.prices.columns]
                cta_symbols = [s for s in CTA_UNIVERSE if s in data.prices.columns]

                if not cross_sectional_symbols:
                    self._send_error_response(400, "None of the requested cross-sectional symbols were found in dataset.")
                    return

                cross_sectional_prices = data.prices.loc[:, cross_sectional_symbols]
                cross_sectional_dividends = data.dividends.loc[:, cross_sectional_symbols]
                cta_prices = data.prices.loc[:, cta_symbols]

                # Compute factors/signals
                cross_sectional_signals = {
                    "momentum_12_1": compute_momentum_signal(cross_sectional_prices),
                    "vol_adjusted_momentum": compute_vol_adjusted_momentum_signal(cross_sectional_prices),
                    "short_term_reversal": compute_short_term_reversal_signal(cross_sectional_prices),
                    "low_volatility": compute_low_volatility_signal(cross_sectional_prices),
                    "dividend_yield_value": compute_value_signal(cross_sectional_prices, cross_sectional_dividends),
                }
                cta_positions = compute_cta_trend_positions(cta_prices)

                # Backtest factor signals
                factor_results = [
                    backtest_long_short(
                        cross_sectional_prices,
                        signal,
                        name=name,
                        quantile=quantile,
                        min_names=min_names,
                        cost_bps=cost_bps,
                    )
                    for name, signal in cross_sectional_signals.items()
                ]
                result_by_name = {result.name: result for result in factor_results}

                # Backtest CTA Trend
                cta_result = backtest_time_series_positions(
                    cta_prices,
                    cta_positions,
                    name="cta_trend_10",
                    cost_bps=2.0,
                )

                # Combine returns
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

                # Construct JSON response payload
                dates_list = [d.strftime("%Y-%m-%d") for d in data.prices.index]
                equity_curves = {}
                drawdowns = {}
                metrics_summary = {}

                for r in all_results:
                    ret_series = r.returns.reindex(data.prices.index).fillna(0.0)
                    cum_ret = (1.0 + ret_series).cumprod()
                    running_max = cum_ret.cummax()
                    dd = cum_ret / running_max - 1.0
                    
                    equity_curves[r.name] = cum_ret.tolist()
                    drawdowns[r.name] = dd.tolist()
                    metrics_summary[r.name] = r.metrics

                # Compute Correlation Matrix between strategy return streams
                returns_df = pd.concat([r.returns for r in all_results], axis=1).fillna(0.0)
                corr_matrix = returns_df.corr().round(4).to_dict()

                # Compute Monthly returns heatmap data for the combo strategy
                combo_strategy = result_by_name.get("diversified_alpha_combo", diversified_alpha_combo)
                combo_ret = combo_strategy.returns
                monthly_ret = combo_ret.groupby([combo_ret.index.year, combo_ret.index.month]).apply(
                    lambda x: float((1.0 + x).prod() - 1.0)
                )
                monthly_data = [
                    {"year": int(year), "month": int(month), "return": float(val)}
                    for (year, month), val in monthly_ret.items()
                ]

                response_data = {
                    "universe": universe_label,
                    "loader_message": data.message,
                    "loader_source": data.source,
                    "n_symbols": len(cross_sectional_symbols),
                    "dates": dates_list,
                    "equity_curves": equity_curves,
                    "drawdowns": drawdowns,
                    "metrics": metrics_summary,
                    "correlations": corr_matrix,
                    "monthly_returns": monthly_data,
                }

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(json.dumps(response_data).encode("utf-8"))

            except Exception as e:
                import traceback
                traceback.print_exc()
                self._send_error_response(500, f"Internal backtesting error: {str(e)}")
            return

        # 3. Static Files Serving
        dashboard_dir = PROJECT_ROOT / "src" / "empirical_alpha_lab" / "dashboard"
        
        # Route root to index.html
        if path == "/":
            file_path = dashboard_dir / "index.html"
        else:
            # Prevent directory traversal attacks
            relative_path = path.lstrip("/")
            file_path = (dashboard_dir / relative_path).resolve()
            if not str(file_path).startswith(str(dashboard_dir.resolve())):
                self.send_response(403)
                self.end_headers()
                self.wfile.write(b"Access Forbidden")
                return

        if file_path.exists() and file_path.is_file():
            self.send_response(200)
            # Content Type Headers
            if file_path.suffix == ".html":
                self.send_header("Content-Type", "text/html; charset=utf-8")
            elif file_path.suffix == ".css":
                self.send_header("Content-Type", "text/css; charset=utf-8")
            elif file_path.suffix == ".js":
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
            else:
                self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"File Not Found")

    def _send_error_response(self, code: int, message: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps({"error": message}).encode("utf-8"))

    # Silent logging to console to keep outputs clean unless there's an error
    def log_message(self, format: str, *args: object) -> None:
        pass


def run(port: int = 8050) -> None:
    server_address = ("", port)
    httpd = HTTPServer(server_address, DashboardHTTPRequestHandler)
    print("================================================================================")
    print(f"Empirical Alpha Lab Dashboard is running at http://localhost:{port}")
    print("Press Ctrl+C to terminate the dashboard server.")
    print("================================================================================")
    
    # Auto-open browser tab
    try:
        webbrowser.open(f"http://localhost:{port}")
    except Exception:
        pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard server...")
        httpd.server_close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run the Quant Research Dashboard Server.")
    parser.add_argument("--port", type=int, default=8050, help="Port to bind dashboard server to")
    args = parser.parse_args()
    
    run(port=args.port)
