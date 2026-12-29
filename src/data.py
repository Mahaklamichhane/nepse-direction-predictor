"""Loading, cleaning and checking price data. Nothing here ever fills in a missing value."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
COLUMNS = ["date", "open", "high", "low", "close", "volume"]
PRICE_COLUMNS = ["open", "high", "low", "close"]
BIG_MOVE = 0.11   # NEPSE's normal daily limit is about 10%, so more than this is odd

# Other spellings accepted in uploaded files.
ALIASES = {
    "published_date": "date", "business_date": "date", "trading_date": "date", "day": "date",
    "ltp": "close", "current": "close", "close_price": "close", "closing_price": "close", "last": "close",
    "open_price": "open", "high_price": "high", "low_price": "low",
    "vol": "volume", "qty": "volume", "quantity": "volume", "traded_quantity": "volume",
    "total_traded_quantity": "volume", "shares_traded": "volume", "turnover": "volume",
}


class DataProblem(ValueError):
    """A problem with a file, written so that a person can fix it."""


def load_companies() -> pd.DataFrame:
    return pd.read_csv(ROOT / "companies.csv", dtype=str)


def clean(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Turn text into numbers, drop unusable rows and duplicates, sort by date."""
    notes = []
    out = frame[COLUMNS].copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
    for column in COLUMNS[1:]:
        text = out[column].astype("string").str.replace(",", "", regex=False).str.strip()
        out[column] = pd.to_numeric(text, errors="coerce").astype("float64")

    bad = out["date"].isna() | out["close"].isna() | (out["close"] <= 0)
    if bad.any():
        notes.append(f"Removed {int(bad.sum())} row(s) with no usable date or closing price.")
        out = out[~bad]
    before = len(out)
    out = out.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)
    if len(out) < before:
        notes.append(f"Removed {before - len(out)} duplicate date(s), keeping the last one.")
    return out, notes


def quality_report(frame: pd.DataFrame) -> list[str]:
    """Describe missing and odd values. They are reported, not repaired."""
    lines = []
    for column in ["open", "high", "low", "volume"]:
        missing = int((frame[column].isna() | (frame[column] == 0)).sum())
        if missing:
            lines.append(f"{missing} day(s) with a missing or zero {column}")
    wrong = (frame["high"] < frame["low"]) | (frame["close"] > frame["high"] * 1.0001) | (
        frame["close"] < frame["low"] * 0.9999)
    if wrong.any():
        lines.append(f"{int(wrong.sum())} day(s) where the close is outside the low-high range")
    moves = frame["close"].pct_change()
    big = frame.loc[moves.abs() > BIG_MOVE, "date"]
    if len(big):
        shown = ", ".join(d.strftime("%Y-%m-%d") for d in big.tail(5))
        lines.append(f"{len(big)} move(s) above {BIG_MOVE:.0%} in one day, usually bonus or right "
                     f"shares and not real gains or losses (latest: {shown})")
    gaps = frame["date"].diff().dt.days
    if (gaps > 10).any():
        lines.append(f"{int((gaps > 10).sum())} gap(s) longer than 10 days, longest {int(gaps.max())} days")
    weekend = int((frame["date"].dt.day_of_week == 5).sum())
    if weekend:
        lines.append(f"{weekend} row(s) dated on a Saturday, when NEPSE is normally closed")
    return lines or ["No problems found"]
