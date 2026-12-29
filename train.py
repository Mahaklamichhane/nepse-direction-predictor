"""Test every saved company and write results/summary.csv. Run after scraper.py."""
import pandas as pd

from src.data import DATA_DIR, ROOT, clean, load_companies
from src.model import BASELINES, MODELS, NotEnoughData, verdict, walk_forward

WORDS = {"loses": "No", "unclear": "Ahead, could be luck", "beats": "Yes"}
rows = []
for symbol in ["NEPSE", *load_companies()["symbol"]]:
    path = DATA_DIR / f"{symbol}.csv"
    if not path.exists():
        continue
    try:
        tested = walk_forward(clean(pd.read_csv(path))[0])
    except NotEnoughData as problem:
        print(symbol, "skipped:", problem)
        continue
    row = {"Symbol": symbol, "Days tested": len(tested.predictions)}
    row |= {m: f"{tested.scores.loc[m, 'accuracy']:.1%}" for m in [*MODELS, *BASELINES]}
    row |= {f"{m} beats baselines?": WORDS[verdict(tested, m)["status"]] for m in MODELS}
    rows.append(row)
    print(row, flush=True)
(ROOT / "results").mkdir(exist_ok=True)
pd.DataFrame(rows).to_csv(ROOT / "results" / "summary.csv", index=False)
