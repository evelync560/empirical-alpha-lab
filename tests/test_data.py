from __future__ import annotations

import pandas as pd

from empirical_alpha_lab.data import (
    DEFAULT_UNIVERSE,
    EXPANDED_UNIVERSE,
    PriceData,
    _combine_price_data,
    load_symbol_file,
    resolve_universe,
)


def test_expanded_universe_extends_core_universe() -> None:
    core = resolve_universe("core")
    expanded = resolve_universe("expanded")

    assert core == list(DEFAULT_UNIVERSE)
    assert set(core).issubset(expanded)
    assert len(EXPANDED_UNIVERSE) > len(DEFAULT_UNIVERSE)


def test_load_symbol_file_supports_comments_commas_and_dot_symbols(tmp_path) -> None:
    path = tmp_path / "symbols.txt"
    path.write_text(
        """
        # custom research basket
        AAPL, msft
        BRK.B
        AAPL
        """,
        encoding="utf-8",
    )

    assert load_symbol_file(path) == ["AAPL", "MSFT", "BRK-B"]


def test_combine_price_data_preserves_requested_order() -> None:
    idx = pd.bdate_range("2020-01-01", periods=80)
    primary = PriceData(
        prices=pd.DataFrame({"MSFT": range(80)}, index=idx, dtype=float),
        dividends=pd.DataFrame({"MSFT": [0.0] * 80}, index=idx),
        source="clickhouse",
        message="primary",
    )
    supplement = PriceData(
        prices=pd.DataFrame({"AAPL": range(100, 180)}, index=idx, dtype=float),
        dividends=pd.DataFrame({"AAPL": [0.0] * 80}, index=idx),
        source="yfinance",
        message="supplement",
    )

    combined = _combine_price_data(primary, supplement, ["AAPL", "MSFT"])

    assert list(combined.prices.columns) == ["AAPL", "MSFT"]
    assert list(combined.dividends.columns) == ["AAPL", "MSFT"]
