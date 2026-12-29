"""Features, walk-forward testing and next-day prediction.

The question on day t (after the close) is: will the close on day t+1 be higher?
Every feature on day t uses only days up to and including t.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import impossible_moves

FEATURES = {
    "return_1d": "Return today",
    "return_2d_ago": "Return yesterday",
    "return_5d": "Return over 5 days",
    "return_20d": "Return over 20 days",
    "vs_ma5": "Price vs 5-day average",
    "vs_ma20": "Price vs 20-day average",
    "vs_ma50": "Price vs 50-day average",
    "volatility_5d": "Volatility, 5 days",
    "volatility_20d": "Volatility, 20 days",
    "volume_change_1d": "Volume change today",
    "volume_vs_20d": "Volume vs 20-day average",
    "rsi_14": "RSI, 14 days",
}
FEATURE_NAMES = list(FEATURES)
LOGISTIC, FOREST = "Logistic regression", "Random forest"
COMMON, SAME = "Always most common class", "Same direction as yesterday"
MODELS, BASELINES = [LOGISTIC, FOREST], [COMMON, SAME]

FIRST_TRAIN_SHARE = 0.4   # the first 40% of history is only ever used for learning
FOLDS = 12                # the rest is tested in 12 steps, retraining before each one
MIN_ROWS = 300


class NotEnoughData(ValueError):
    pass


def steady_close(prices: pd.DataFrame) -> pd.Series:
    """Price level with impossible one-day jumps (bonus and right shares) taken out.

    Works forward in time only, so it never uses a later day. Used for features, not for charts.
    """
    change = prices["close"].pct_change().mask(impossible_moves(prices), 0.0).fillna(0.0)
    return 100 * (1 + change).cumprod()


def rsi(close: pd.Series, days: int = 14) -> pd.Series:
    change = close.diff()
    gain = change.clip(lower=0).ewm(alpha=1 / days, min_periods=days, adjust=False).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1 / days, min_periods=days, adjust=False).mean()
    total = gain + loss
    return (100 * gain / total).where(total > 0, 50.0).where(total.notna())


def build_features(prices: pd.DataFrame) -> pd.DataFrame:
    """One row per day: features known at that day's close, plus the next-day answer."""
    close = steady_close(prices)
    change = close.pct_change()
    volume = prices["volume"].where(prices["volume"] > 0)   # zero means "not recorded"

    out = pd.DataFrame({"date": prices["date"], "close": prices["close"]})
    out["return_1d"] = change
    out["return_2d_ago"] = change.shift(1)
    out["return_5d"] = close.pct_change(5)
    out["return_20d"] = close.pct_change(20)
    for days in (5, 20, 50):
        out[f"vs_ma{days}"] = close / close.rolling(days).mean() - 1
    out["volatility_5d"] = change.rolling(5).std()
    out["volatility_20d"] = change.rolling(20).std()
    out["volume_change_1d"] = np.log(volume / volume.shift(1))
    out["volume_vs_20d"] = np.log(volume / volume.rolling(20, min_periods=15).mean())
    out["rsi_14"] = rsi(close)

    # The answer is the ONLY column that looks forward, and it is never a feature.
    next_change = prices["close"].shift(-1) / prices["close"] - 1
    out["target"] = (next_change > 0).astype("float64")
    out.loc[next_change.isna() | impossible_moves(prices).shift(-1, fill_value=False), "target"] = np.nan
    return out


def make_model(name: str):
    if name == LOGISTIC:
        return make_pipeline(StandardScaler(), LogisticRegression(alpha=10.0, max_iter=1000))
    return RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=25,
                                  max_features="sqrt", random_state=42, n_jobs=2)


@dataclass
class Evaluation:
    predictions: pd.DataFrame   # one row per tested day
    folds: pd.DataFrame
    scores: pd.DataFrame        # one row per method
    matrices: dict[str, np.ndarray]


def walk_forward(prices: pd.DataFrame) -> Evaluation:
    """Learn from the past, test on the days that follow, move forward, repeat."""
    rows = build_features(prices).dropna(subset=[*FEATURE_NAMES, "target"]).reset_index(drop=True)
    if len(rows) < MIN_ROWS:
        raise NotEnoughData(
            f"Only {len(rows)} usable days. At least {MIN_ROWS} are needed to train and test fairly "
            "(the first 50 days are used up by the 50-day average, and days with no volume are skipped).")
    X, y = rows[FEATURE_NAMES], rows["target"].astype(int)
    edges = np.linspace(int(len(rows) * FIRST_TRAIN_SHARE), len(rows), FOLDS + 1).astype(int)

    parts, folds = [], []
    for begin, end in zip(edges[:-1], edges[1:]):
        past, future = slice(0, begin), slice(begin, end)
        part = rows.loc[begin:end - 1, ["date", "target"]].copy()
        for name in MODELS:
            model = make_model(name).fit(X.iloc[past], y.iloc[past])   # scaler is fitted here too
            part[f"{name} p"] = model.predict_proba(X.iloc[future])[:, 1]
            part[name] = (part[f"{name} p"] > 0.5).astype(int)
        part[COMMON] = int(y.iloc[past].mean() > 0.5)                  # from the past only
        part[SAME] = (X["return_1d"].iloc[future] > 0).astype(int)
        parts.append(part)
        folds.append({"train_start": rows["date"].iloc[0], "train_end": rows["date"].iloc[begin - 1],
                      "test_start": rows["date"].iloc[begin], "test_end": rows["date"].iloc[end - 1],
                      "train_days": begin, "test_days": end - begin})

    predictions = pd.concat(parts, ignore_index=True)
    predictions["target"] = predictions["target"].astype(int)
    truth = predictions["target"]
    scores, matrices = [], {}
    for name in [*MODELS, *BASELINES]:
        guess = predictions[name]
        matrices[name] = confusion_matrix(truth, guess, labels=[1, 0])
        scores.append({"method": name, "accuracy": accuracy_score(truth, guess),
                       "precision": precision_score(truth, guess, zero_division=np.nan),
                       "recall": recall_score(truth, guess, zero_division=np.nan),
                       "said_up": guess.mean()})
    return Evaluation(predictions, pd.DataFrame(folds), pd.DataFrame(scores).set_index("method"), matrices)


def verdict(evaluation: Evaluation, name: str) -> dict:
    """Compare a model with the better baseline, day by day, and allow for luck."""
    scores = evaluation.scores["accuracy"]
    rival = scores[BASELINES].idxmax()
    p = evaluation.predictions
    difference = (p[name] == p["target"]).astype(int) - (p[rival] == p["target"]).astype(int)
    edge = float(difference.mean())
    error = float(difference.std(ddof=1) / np.sqrt(len(difference)))
    low, high = edge - 1.96 * error, edge + 1.96 * error
    status = "loses" if edge <= 0 else ("beats" if low > 0 else "unclear")
    return {"status": status, "edge": edge, "low": low, "high": high, "rival": rival}


def best_model(evaluation: Evaluation) -> str:
    return evaluation.scores.loc[MODELS, "accuracy"].idxmax()


def predict_next(prices: pd.DataFrame) -> dict:
    """Train on every finished day, then predict the day after the last close."""
    rows = build_features(prices)
    latest = rows.iloc[[-1]]
    if latest[FEATURE_NAMES].isna().any(axis=None):
        missing = [FEATURES[c] for c in FEATURE_NAMES if latest[c].isna().iloc[0]]
        raise NotEnoughData("The newest day is missing: " + ", ".join(missing) + ".")
    known = rows.dropna(subset=[*FEATURE_NAMES, "target"])
    if len(known) < MIN_ROWS:
        raise NotEnoughData(f"Only {len(known)} usable days; at least {MIN_ROWS} are needed.")
    result = {"date": latest["date"].iloc[0], "features": latest[FEATURE_NAMES].iloc[0].to_dict()}
    for name in MODELS:
        model = make_model(name).fit(known[FEATURE_NAMES], known["target"].astype(int))
        result[name] = float(model.predict_proba(latest[FEATURE_NAMES])[0, 1])
    return result
