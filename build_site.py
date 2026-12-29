"""Put saved prices and model results into docs/data.js for the no-install website (docs/index.html)."""
import json

import numpy as np
import pandas as pd

from src.data import DATA_DIR, ROOT, clean, load_companies, quality_report
from src.model import BASELINES, MODELS, NotEnoughData, predict_next, verdict, walk_forward

METHODS = [*MODELS, *BASELINES]


def numbers(series, digits=2):
    return [None if pd.isna(v) else round(float(v), digits) for v in series]


def days(series):
    return ((series - pd.Timestamp("1970-01-01")) // pd.Timedelta(days=1)).astype(int).tolist()


def results(frame):
    try:
        tested, following = walk_forward(frame), predict_next(frame)
    except NotEnoughData as problem:
        return {"error": str(problem)}
    p = tested.predictions
    right = pd.DataFrame({m: (p[m] == p["target"]).astype(float) for m in METHODS}).rolling(120).mean()
    keep = right.dropna().index[::5]
    checks = {m: verdict(tested, m) for m in MODELS}
    return {
        "next": {m: round(following[m], 4) for m in MODELS}, "rsi": round(following["features"]["rsi_14"], 1),
        "n": len(p), "from": days(p["date"].iloc[[0]])[0], "to": days(p["date"].iloc[[-1]])[0],
        "scores": {m: numbers(tested.scores.loc[m], 4) for m in METHODS},
        "cm": {m: np.asarray(tested.matrices[m]).ravel().tolist() for m in METHODS},
        "verdict": {m: {k: v if isinstance(v, str) else round(v, 5) for k, v in c.items()} for m, c in checks.items()},
        "roll": {"d": days(p["date"].loc[keep]), **{m: numbers(right.loc[keep, m], 4) for m in METHODS}},
    }


state = json.loads((DATA_DIR / "download_state.json").read_text())
names = {"NEPSE": "NEPSE Index", **load_companies().set_index("symbol")["name"].to_dict()}
site = {}
for symbol, name in names.items():
    if not (symbol == "NEPSE" or state.get(symbol, {}).get("complete")):
        continue   # half-downloaded companies are left out
    frame = clean(pd.read_csv(DATA_DIR / f"{symbol}.csv"))[0]
    site[symbol] = {"name": name, "d": days(frame["date"]),
                    **{c[0]: numbers(frame[c]) for c in ("open", "high", "low", "close")},
                    "v": numbers(frame["volume"], 0), "quality": quality_report(frame), "res": results(frame)}
    print(symbol, len(frame), site[symbol]["res"].get("scores", site[symbol]["res"]), flush=True)
(ROOT / "docs" / "data.js").write_text("window.NEPSE_DATA=" + json.dumps(site, separators=(",", ":")) + ";\n")
