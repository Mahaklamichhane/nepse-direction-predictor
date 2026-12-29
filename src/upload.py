"""Checks for uploaded CSV files, with error messages that say how to fix the file."""
from __future__ import annotations

import io

import pandas as pd

from .data import ALIASES, BIG_MOVE, COLUMNS, DataProblem, clean


def _normal(name: object) -> str:
    text = str(name).replace("\ufeff", "").strip().lower()
    for character in " -./":
        text = text.replace(character, "_")
    return text.strip("_")


def read_upload(content: bytes) -> tuple[pd.DataFrame, list[str]]:
    if not content.strip():
        raise DataProblem("The file is empty.")
    try:
        raw = pd.read_csv(io.BytesIO(content), dtype=str, encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise DataProblem("This does not look like a CSV text file. In Excel, use "
                          "File > Save As > CSV UTF-8.") from error
    except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as error:
        raise DataProblem("The file could not be read as a CSV table. Check that every row has the "
                          "same number of columns, separated by commas.") from error

    original = list(raw.columns)
    names = [_normal(c) for c in original]
    renamed: list[str] = []
    for name in names:                       # an exact name wins over an alternative spelling
        target = ALIASES.get(name, name)
        renamed.append(name if target != name and (target in names or target in renamed) else target)
    raw.columns = renamed
    repeated = sorted({c for c in COLUMNS if renamed.count(c) > 1})
    if repeated:
        raise DataProblem(f"These columns appear more than once: {', '.join(repeated)}.")
    missing = [c for c in COLUMNS if c not in renamed]
    if missing:
        raise DataProblem(f"Missing column(s): {', '.join(missing)}. The file needs: "
                          f"{', '.join(COLUMNS)}. Your file has: {', '.join(map(str, original))}.")
    if raw.empty:
        raise DataProblem("The file has column names but no rows.")

    # Only year-first dates are accepted: 03/04/2026 could be March or April, and guessing is unsafe.
    text = raw["date"].astype("string").str.strip().str.replace("/", "-", regex=False)
    good = text.str.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}(?:[ T].*)?").fillna(False).astype(bool)
    if not good.all():
        row = int((~good).to_numpy().argmax())
        raise DataProblem(f"Row {row + 2} has the date '{raw['date'].iloc[row]}'. "
                          "Write every date as YYYY-MM-DD, for example 2026-12-28.")
    dates = pd.to_datetime(text.str.slice(0, 10).str.replace(r"[ T].*", "", regex=True),
                           format="%Y-%m-%d", errors="coerce")
    if dates.isna().any():
        row = int(dates.isna().to_numpy().argmax())
        raise DataProblem(f"Row {row + 2} has a date that does not exist: '{raw['date'].iloc[row]}'.")
    if (dates > pd.Timestamp.now() + pd.Timedelta(days=1)).any():
        raise DataProblem("Some dates are in the future. If they are Nepali (B.S.) dates, "
                          "convert them to A.D. first.")
    raw["date"] = dates

    for column in COLUMNS[1:]:
        values = raw[column].astype("string").str.replace(",", "", regex=False).str.strip()
        wrong = pd.to_numeric(values, errors="coerce").isna() & values.notna() & ~values.isin(["", "-"])
        if wrong.any():
            row = int(wrong.to_numpy().argmax())
            raise DataProblem(f"Row {row + 2}, column '{column}' should be a number "
                              f"but is '{raw[column].iloc[row]}'.")
    if (pd.to_numeric(raw["volume"].astype("string").str.replace(",", ""), errors="coerce") < 0).any():
        raise DataProblem("The volume column has negative numbers.")
    frame, notes = clean(raw)
    if frame.empty:
        raise DataProblem("No row has both a date and a closing price above zero.")
    return frame, notes


def merge(saved: pd.DataFrame, new: pd.DataFrame, symbol: str) -> tuple[pd.DataFrame, list[str]]:
    """Add uploaded days to saved days. For a day in both, the uploaded row is used."""
    notes = []
    both = saved.merge(new, on="date", suffixes=("_old", "_new"))
    if len(both):
        apart = (both["close_new"] / both["close_old"] - 1).abs()
        if len(both) >= 3 and apart.median() > 0.05:
            raise DataProblem(f"These prices do not match the saved {symbol} prices on the same dates. "
                              "Did you choose the right company?")
        changed = int((apart > 0.0001).sum())
        notes.append(f"{len(both)} day(s) were already saved; {changed} of them had a different close "
                     "and now use your value.")
    combined, _ = clean(pd.concat([saved, new], ignore_index=True))
    notes.append(f"{len(combined) - len(saved)} new day(s) added.")
    joined = combined["close"].pct_change().abs()
    odd = int((joined[combined["date"].isin(new["date"])] > BIG_MOVE).sum())
    if odd:
        notes.append(f"Warning: {odd} uploaded day(s) jump more than {BIG_MOVE:.0%} from the day before.")
    return combined, notes
