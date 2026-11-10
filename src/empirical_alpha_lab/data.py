"""Data loading utilities.

The project is intentionally simple: it first tries the local ClickHouse daily
bar table used by the larger research platform, then falls back to yfinance.
Both paths return the same wide data shape so the research code stays readable.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import os
from pathlib import Path
import re
from typing import Iterable

import pandas as pd


DEFAULT_UNIVERSE: tuple[str, ...] = (
    "AAPL",
    "MSFT",
    "AMZN",
    "NVDA",
    "GOOGL",
    "META",
    "BRK-B",
    "JPM",
    "JNJ",
    "V",
    "PG",
    "XOM",
    "UNH",
    "HD",
    "MA",
    "BAC",
    "PFE",
    "KO",
    "PEP",
    "CSCO",
    "ADBE",
    "CRM",
    "NFLX",
    "INTC",
    "CMCSA",
    "DIS",
    "WMT",
    "T",
    "VZ",
    "MRK",
    "ABBV",
    "CVX",
    "MCD",
    "NKE",
    "COST",
    "ORCL",
    "TXN",
    "QCOM",
    "AMGN",
    "HON",
)

CTA_UNIVERSE: tuple[str, ...] = (
    "AAPL",
    "MSFT",
    "NVDA",
    "GOOGL",
    "AMZN",
    "META",
    "TSLA",
    "JPM",
    "XOM",
    "SPY",
)

EXPANDED_UNIVERSE: tuple[str, ...] = (
    *DEFAULT_UNIVERSE,
    "GOOG",
    "TSLA",
    "LLY",
    "AVGO",
    "TMO",
    "ABT",
    "ACN",
    "GE",
    "LIN",
    "IBM",
    "DHR",
    "CAT",
    "INTU",
    "NOW",
    "PM",
    "COP",
    "SPGI",
    "UNP",
    "LOW",
    "RTX",
    "BKNG",
    "GS",
    "BLK",
    "ISRG",
    "ELV",
    "SYK",
    "TJX",
    "MDLZ",
    "DE",
    "ADP",
    "GILD",
    "ADI",
    "LMT",
    "UPS",
    "PLD",
    "MSI",
    "BMY",
    "AMAT",
    "CB",
    "CVS",
    "C",
    "MU",
    "SCHW",
    "REGN",
    "SO",
    "BA",
    "PANW",
    "KLAC",
    "MO",
    "PNC",
    "ZTS",
    "EQIX",
    "BSX",
    "PGR",
    "TGT",
    "WM",
    "EOG",
    "AON",
    "SHW",
    "ICE",
    "HCA",
    "APD",
    "MCO",
    "USB",
)

UNIVERSES: dict[str, tuple[str, ...]] = {
    "core": DEFAULT_UNIVERSE,
    "expanded": EXPANDED_UNIVERSE,
}


@dataclass(frozen=True)
class PriceData:
    """Wide daily market data used by the factor study."""

    prices: pd.DataFrame
    dividends: pd.DataFrame
    source: str
    message: str


def load_price_data(
    symbols: Iterable[str] | None = None,
    start: str | date = "2015-01-01",
    end: str | date | None = None,
    prefer_clickhouse: bool = True,
) -> PriceData:
    """Load adjusted close prices and cash dividends.

    Args:
        symbols: Tickers to load. Defaults to a compact large-cap US universe.
        start: Inclusive start date.
        end: Inclusive end date. If omitted, use the latest available data.
        prefer_clickhouse: Try local ClickHouse before yfinance.

    Returns:
        PriceData with prices and dividends as date x symbol DataFrames.
    """

    symbol_list = _normalize_symbols(symbols or DEFAULT_UNIVERSE)
    last_error = ""

    if prefer_clickhouse:
        try:
            data = _load_from_clickhouse(symbol_list, start=start, end=end, source="polygon")
            if not data.prices.empty:
                return _fill_missing_from_yfinance(data, symbol_list, start, end)
        except Exception as exc:  # noqa: BLE001 - intentional fallback boundary
            last_error = f"ClickHouse polygon read failed ({_short_error(exc)})"

        try:
            data = _load_from_clickhouse(symbol_list, start=start, end=end, source=None)
            if not data.prices.empty:
                return _fill_missing_from_yfinance(data, symbol_list, start, end)
        except Exception as exc:  # noqa: BLE001 - intentional fallback boundary
            last_error = (
                f"{last_error}; ClickHouse unfiltered read failed ({_short_error(exc)})"
            ).strip("; ")

    try:
        data = _load_from_yfinance(symbol_list, start=start, end=end)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "Could not load data from ClickHouse or yfinance. "
            "Check ClickHouse credentials or internet access."
        ) from exc

    if last_error:
        return PriceData(
            prices=data.prices,
            dividends=data.dividends,
            source=data.source,
            message="ClickHouse unavailable or not configured; falling back to yfinance.",
        )
    return data


def resolve_universe(name: str) -> list[str]:
    """Resolve a named project universe into an ordered ticker list."""

    key = name.strip().lower()
    if key not in UNIVERSES:
        choices = ", ".join(sorted(UNIVERSES))
        raise ValueError(f"Unknown universe {name!r}; choose one of: {choices}")
    return _normalize_symbols(UNIVERSES[key])


def load_symbol_file(path: str | Path) -> list[str]:
    """Load tickers from a text file with comma or newline separated symbols."""

    symbols: list[str] = []
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        symbols.extend(part.strip() for part in line.split(","))
    return _normalize_symbols(symbols)


def _load_from_clickhouse(
    symbols: list[str],
    start: str | date,
    end: str | date | None,
    source: str | None,
) -> PriceData:
    import clickhouse_connect

    host = os.getenv("CLICKHOUSE_HOST", "localhost")
    port = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    username = os.getenv("CLICKHOUSE_USER", "default")
    password = os.getenv("CLICKHOUSE_PASSWORD", "")

    client = clickhouse_connect.get_client(
        host=host,
        port=port,
        username=username,
        password=password,
    )

    sym_list = ", ".join(_quote_clickhouse_string(_to_clickhouse_symbol(s)) for s in symbols)
    conditions = [f"symbol IN ({sym_list})", "date >= {start:Date}"]
    params: dict[str, object] = {"start": pd.Timestamp(start).date()}

    if end is not None:
        conditions.append("date <= {end:Date}")
        params["end"] = pd.Timestamp(end).date()
    if source is not None:
        conditions.append("source = {source:String}")
        params["source"] = source

    where = " AND ".join(conditions)
    query = f"""
        SELECT
            date,
            symbol,
            if(adj_close > 0, adj_close, close) AS price,
            ifNull(dividend, 0) AS dividend
        FROM market_data.bars_1d FINAL
        WHERE {where}
        ORDER BY date, symbol
    """
    raw = client.query_df(query, parameters=params)
    if raw.empty:
        raise RuntimeError("market_data.bars_1d returned no rows")

    raw["symbol"] = raw["symbol"].map(_from_clickhouse_symbol)
    prices = _pivot_and_clean(raw, "price", symbols)
    dividends = _pivot_and_clean(raw, "dividend", symbols).reindex_like(prices).fillna(0.0)
    message = "Loaded market_data.bars_1d from local ClickHouse"
    if source is not None:
        message += f" with source={source}"
    return PriceData(prices=prices, dividends=dividends, source="clickhouse", message=message)


def _load_from_yfinance(
    symbols: list[str],
    start: str | date,
    end: str | date | None,
) -> PriceData:
    import yfinance as yf

    yf_symbols = [_to_yfinance_symbol(s) for s in symbols]
    raw = yf.download(
        tickers=yf_symbols,
        start=start,
        end=end,
        auto_adjust=False,
        actions=True,
        progress=False,
        threads=True,
    )
    if raw.empty:
        raise RuntimeError("yfinance returned no rows")

    prices = _extract_yfinance_field(raw, "Adj Close")
    if prices.empty:
        prices = _extract_yfinance_field(raw, "Close")
    dividends = _extract_yfinance_field(raw, "Dividends")
    if dividends.empty:
        dividends = pd.DataFrame(0.0, index=prices.index, columns=prices.columns)

    rename = {_to_yfinance_symbol(s): s for s in symbols}
    prices = prices.rename(columns=rename)
    dividends = dividends.rename(columns=rename)

    prices = _clean_wide_frame(prices, symbols)
    dividends = _clean_wide_frame(dividends, symbols).reindex_like(prices).fillna(0.0)
    return PriceData(
        prices=prices,
        dividends=dividends,
        source="yfinance",
        message="Loaded adjusted close prices and dividends from yfinance",
    )


def _fill_missing_from_yfinance(
    primary: PriceData,
    symbols: list[str],
    start: str | date,
    end: str | date | None,
) -> PriceData:
    missing = [symbol for symbol in symbols if symbol not in primary.prices.columns]
    if not missing:
        return primary

    try:
        supplement = _load_from_yfinance(missing, start=start, end=end)
    except Exception as exc:  # noqa: BLE001 - partial local data is still useful
        return PriceData(
            prices=primary.prices,
            dividends=primary.dividends,
            source=primary.source,
            message=(
                f"{primary.message}; {len(missing)} requested symbols were missing "
                f"and yfinance fill failed ({_short_error(exc)})"
            ),
        )

    combined = _combine_price_data(primary, supplement, symbols)
    remaining = [symbol for symbol in symbols if symbol not in combined.prices.columns]
    message = (
        f"{primary.message}; filled {len(supplement.prices.columns)} missing symbols "
        "from yfinance"
    )
    if remaining:
        message += f"; {len(remaining)} requested symbols still unavailable after cleaning"
    return PriceData(
        prices=combined.prices,
        dividends=combined.dividends,
        source=f"{primary.source}+yfinance",
        message=message,
    )


def _combine_price_data(primary: PriceData, supplement: PriceData, symbols: list[str]) -> PriceData:
    prices = pd.concat([primary.prices, supplement.prices], axis=1)
    dividends = pd.concat([primary.dividends, supplement.dividends], axis=1)
    prices = prices.loc[:, ~prices.columns.duplicated(keep="first")]
    dividends = dividends.loc[:, ~dividends.columns.duplicated(keep="first")]
    prices = _clean_wide_frame(prices, symbols)
    dividends = _clean_wide_frame(dividends, symbols).reindex_like(prices).fillna(0.0)
    return PriceData(
        prices=prices,
        dividends=dividends,
        source=f"{primary.source}+{supplement.source}",
        message=f"{primary.message}; {supplement.message}",
    )


def _extract_yfinance_field(raw: pd.DataFrame, field: str) -> pd.DataFrame:
    if isinstance(raw.columns, pd.MultiIndex):
        levels = [raw.columns.get_level_values(i) for i in range(raw.columns.nlevels)]
        if field in set(levels[0]):
            out = raw[field]
        elif raw.columns.nlevels > 1 and field in set(levels[1]):
            out = raw.xs(field, axis=1, level=1)
        else:
            return pd.DataFrame(index=raw.index)
    elif field in raw.columns:
        out = raw[[field]].copy()
    else:
        return pd.DataFrame(index=raw.index)

    if isinstance(out, pd.Series):
        out = out.to_frame()
    return out.copy()


def _pivot_and_clean(raw: pd.DataFrame, value_col: str, symbols: list[str]) -> pd.DataFrame:
    wide = raw.pivot(index="date", columns="symbol", values=value_col)
    return _clean_wide_frame(wide, symbols)


def _clean_wide_frame(frame: pd.DataFrame, symbols: list[str]) -> pd.DataFrame:
    out = frame.copy()
    out.index = pd.to_datetime(out.index).tz_localize(None).normalize()
    out = out.sort_index()
    out = out.loc[~out.index.duplicated(keep="last")]
    out = out.apply(pd.to_numeric, errors="coerce")

    keep = [s for s in symbols if s in out.columns]
    out = out.loc[:, keep]
    out = out.dropna(axis=1, thresh=max(60, int(len(out) * 0.60)))
    return out


def _normalize_symbols(symbols: Iterable[str]) -> list[str]:
    out: list[str] = []
    for symbol in symbols:
        clean = str(symbol).strip().upper().replace(".", "-")
        if clean and clean not in out:
            out.append(clean)
    if not out:
        raise ValueError("At least one symbol is required")
    return out


def _to_yfinance_symbol(symbol: str) -> str:
    return symbol.replace(".", "-")


def _to_clickhouse_symbol(symbol: str) -> str:
    return symbol.replace("-", ".")


def _from_clickhouse_symbol(symbol: str) -> str:
    return symbol.replace(".", "-")


def _quote_clickhouse_string(value: str) -> str:
    if not re.fullmatch(r"[A-Z0-9.\-]+", value):
        raise ValueError(f"Unsafe symbol for ClickHouse query: {value}")
    return "'" + value.replace("'", "''") + "'"


def _short_error(exc: Exception) -> str:
    text = " ".join(str(exc).split())
    lower = text.lower()
    if "authentication failed" in lower or "required_password" in lower:
        return "authentication failed"
    if "connection refused" in lower:
        return "connection refused"
    if "no rows" in lower:
        return "no matching rows"
    return text[:220] + ("..." if len(text) > 220 else "")
