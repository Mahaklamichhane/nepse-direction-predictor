"""Run with:  python -m pytest -q      (random numbers here are for testing only, never shown on the site)"""
import numpy as np
import pandas as pd
import pytest

from src.data import DataProblem, clean
from src.model import FEATURE_NAMES, MODELS, SAME, build_features, predict_next, walk_forward
from src.upload import merge, read_upload


def fake(days=1200, seed=1):
    rng = np.random.default_rng(seed)
    close = 1000 * np.exp(np.cumsum(rng.normal(0, .012, days)))
    return pd.DataFrame({"date": pd.bdate_range("2015-01-01", periods=days), "open": close, "high": close * 1.01,
                         "low": close * .99, "close": close, "volume": rng.integers(1000, 9000, days).astype(float)})


@pytest.fixture(scope="module")
def tested():
    return walk_forward(fake())


def test_features_do_not_change_when_the_future_is_removed():
    data = fake()
    full = build_features(data)
    for cut in (200, 700, 1100):
        pd.testing.assert_frame_equal(full[FEATURE_NAMES].iloc[:cut], build_features(data.iloc[:cut])[FEATURE_NAMES])


def test_target_is_tomorrow():
    data = fake(100)
    target = build_features(data)["target"]
    assert target.iloc[10] == float(data["close"].iloc[11] > data["close"].iloc[10])
    assert np.isnan(target.iloc[-1])


def test_training_always_ends_before_testing(tested):
    assert (tested.folds["train_end"] < tested.folds["test_start"]).all()
    assert tested.predictions["date"].is_monotonic_increasing and tested.predictions["date"].is_unique


def test_changing_the_future_does_not_change_old_predictions(tested):
    changed = fake()
    changed.loc[1000:, "close"] *= np.linspace(1, 1.5, 200)
    cutoff, new = changed["date"].iloc[999], walk_forward(changed).predictions
    columns = [f"{m} p" for m in MODELS]
    old = tested.predictions
    a, b = old[old["date"] < cutoff][columns], new[new["date"] < cutoff][columns]
    assert len(a) > 200
    pd.testing.assert_frame_equal(a, b)


def test_random_prices_cannot_be_predicted():
    scores = pd.concat([walk_forward(fake(seed=s)).scores["accuracy"] for s in (2, 3, 4)], axis=1).mean(axis=1)
    assert (scores[MODELS] < .55).all()   # a leak would push this far above 50%


def test_same_direction_baseline(tested):
    data = fake().set_index("date")["close"].pct_change()
    day = tested.predictions.iloc[5]
    assert day[SAME] == int(data[day["date"]] > 0)


def test_prediction_is_a_probability():
    result = predict_next(fake())
    assert all(0 < result[m] < 1 for m in MODELS)


HEAD = "date,open,high,low,close,volume\n"


@pytest.mark.parametrize("text, message", [
    ("", "empty"), (HEAD, "no rows"), ("date,close\n2026-01-01,5\n", "Missing column"),
    (HEAD + "01/02/2026,1,1,1,1,1\n", "YYYY-MM-DD"), (HEAD + "2026-02-31,1,1,1,1,1\n", "does not exist"),
    (HEAD + "2083-01-01,1,1,1,1,1\n", "future"), (HEAD + "2026-01-01,1,1,1,abc,1\n", "should be a number"),
    (HEAD + "2026-01-01,1,1,1,1,-5\n", "negative"),
])
def test_bad_uploads_are_explained(text, message):
    with pytest.raises(DataProblem, match=message):
        read_upload(text.encode())


def test_good_upload_and_merge():
    frame, _ = read_upload(b'Date,Open,High,Low,LTP,Volume\n2026-01-02,1,1,1,"1,010.5",9\n2026-01-01,1,1,1,1000,9\n'
                           b"2026-01-01,1,1,1,1001,9\n")
    assert frame["close"].tolist() == [1001, 1010.5]
    saved = fake(50)
    extra = saved.tail(3).assign(date=lambda d: d["date"] + pd.Timedelta(days=30))
    assert len(merge(saved, extra, "X")[0]) == 53
    with pytest.raises(DataProblem, match="right company"):
        merge(saved, saved.assign(close=saved["close"] * 3), "X")


def test_clean_never_fills_gaps():
    data = fake(10).drop(index=[4])
    data.loc[6, "volume"] = np.nan
    out, _ = clean(data)
    assert len(out) == 9 and out["volume"].isna().sum() == 1
