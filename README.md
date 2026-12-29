# NEPSE Direction Predictor

A data science study project. It predicts whether the NEPSE index, or one of 10 companies, will close
**UP** or **NOT UP** on the next trading day, and shows honestly how good those predictions are.

**Study project only. Not investment advice.**

## The website (nothing to install)

The full website is in the `docs` folder: intro, predictions, charts, accuracy, company comparison and CSV upload.
Download this repository (green **Code** button, then **Download ZIP**), unzip it, and double-click `docs/index.html`.
It needs an internet connection for the chart library. Uploaded files are processed in the browser and sent nowhere.

To host it free on GitHub Pages: **Settings > Pages > Deploy from a branch > main > /docs**. On a free GitHub plan
this only works if the repository is public.

Everything below is optional. It is for the Python version and for downloading new prices.

## Run the Python version on your laptop

You need Python 3.11 or newer. Open Terminal in this folder, then:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

(On Windows, use `.venv\Scripts\` instead of `.venv/bin/`.)

## Daily updates

`.github/workflows/daily-update.yml` runs on GitHub's computers at about 16:15 Nepal time, Monday to Friday. It
downloads only the new day, retrains the models and updates the website. Your laptop can be off. If something goes
wrong, the site keeps its last good data and GitHub emails you. To run it now: **Actions > Daily update > Run workflow**.

## Get the newest prices yourself

```
.venv/bin/python scraper.py
.venv/bin/python train.py
.venv/bin/python build_site.py
```

`scraper.py` downloads only the days you do not have, one request every 3.5 seconds. Run it after the market
closes. If it stops halfway, run it again and it continues. `train.py` rebuilds the all-companies accuracy table, and
`build_site.py` puts the new prices and predictions into the no-install website.

**Add a company:** add a line to `companies.csv` (for example `HRL,Himalayan Reinsurance Limited,Insurance`)
and run both commands again. A new company takes about 5 minutes.

**No scraper?** Use the Upload data page with a CSV that has `date, open, high, low, close, volume`.

## Put changes on GitHub

```
git add .
git commit -m "Update prices"
git push
```

## Put it online for free (Streamlit Community Cloud)

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Allow it to see your repositories, including private ones, if it asks.
3. Click **Create app**, then choose to deploy from GitHub.
4. Repository: `nepse-direction-predictor`. Branch: `main`. Main file: `app.py`.
5. Under **Advanced settings**, choose Python 3.14 (the version this was tested with).
6. Click **Deploy** and wait a few minutes. Each later `git push` updates the site by itself.

The hosted site only reads the saved CSV files. It never runs the scraper.

## How the prediction works

- **Inputs, all from past days:** daily returns, moving averages, volatility, volume change, RSI.
- **Test:** walk-forward. The first 40% of history is only for learning. The rest is tested in 12 steps, and the
  models are retrained before each step using earlier days only. Nothing is shuffled.
- **Models:** logistic regression and random forest.
- **Baselines:** "always the most common class" and "same direction as yesterday".
- **"Beats"** is only claimed when the gap over the better baseline is larger than luck would explain (95% range).
  With 22 comparisons, one could still pass by chance.

## Limits of the data

- Source: sharesansar.com. Its robots.txt allowed access and its published terms had no rule against it when
  checked on 29 December 2026. The data belongs to its owners, so think before republishing it.
- The index has turnover (rupees), not share volume, and only from 2016, so index models start in 2016.
- Prices are not adjusted for bonus and right shares. One-day jumps above the daily limit (10% until
  20 April 2026, then 15%, with a small margin) are left out of the features and
  answers. Smaller adjustments cannot be detected and add some noise.
- Missing and odd values are reported on the Charts page, never filled in.

## Files

| File | Purpose |
|---|---|
| `docs/` | the no-install website |
| `build_site.py` | refreshes `docs/data.js` |
| `app.py`, `views/` | the Python (Streamlit) version |
| `src/` | data cleaning, models, upload checks, design |
| `scraper.py` | downloads prices (laptop only) |
| `train.py` | builds the all-companies accuracy table |
| `companies.csv`, `data/` | company list and saved prices |
| `tests/` | checks, including data leakage: `pip install pytest`, then `python -m pytest -q` |
