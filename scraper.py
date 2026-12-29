"""Download daily price history from sharesansar.com into data/*.csv.

Run this on your own laptop (the hosted website never runs it):

    python scraper.py                 update the index and every company in companies.csv
    python scraper.py NABIL HDL       update only these symbols
    python scraper.py --check         no download; just print the data quality report

How it stays polite:
  * reads robots.txt first and stops if the pages are not allowed
  * one request at a time, at least 3 seconds apart
  * only asks for days it has not saved yet, and can be stopped and restarted
  * stops (never works around it) if the site answers with a block or CAPTCHA
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests

from src.data import COLUMNS, DATA_DIR, clean, load_companies, quality_report

BASE = "https://www.sharesansar.com"
USER_AGENT = "nepse-study-project/1.0 (student data science project)"
DELAY_SECONDS = 3.5          # never set this below 3
PAGE_SIZE = 50               # the largest page the website itself offers
NEPSE_INDEX_ID = 12          # "NEPSE Index" in the website's own drop-down list
FIRST_DATE = "1994-01-01"    # before NEPSE's first trading day
STATE_FILE = DATA_DIR / "download_state.json"
NEPAL = timezone(timedelta(hours=5, minutes=45))


class Blocked(RuntimeError):
    """The site refused us. We stop instead of trying to get around it."""


class SessionExpired(RuntimeError):
    """The page was open too long (for example the laptop slept). Opening it again is enough."""


class Site:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.last_request = 0.0
        self.token = None
        self.company_ids: dict[str, int] = {}
        self.requests_made = 0

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        for attempt in range(4):
            wait = DELAY_SECONDS * (1 + 3 * attempt) - (time.monotonic() - self.last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                response = self.session.request(method, BASE + path, timeout=40, **kwargs)
            except requests.RequestException as error:
                print(f"    network problem ({type(error).__name__}), trying again")
                continue
            finally:
                self.last_request = time.monotonic()
                self.requests_made += 1
            if response.status_code == 419:
                raise SessionExpired
            if response.status_code in (401, 403, 429):
                raise Blocked(f"The site answered {response.status_code} for {path}.")
            if response.status_code >= 500:
                print(f"    site error {response.status_code}, trying again")
                continue
            response.raise_for_status()
            return response
        raise RuntimeError(f"Could not load {path} after 4 tries. Run the script again later.")

    def check_robots(self) -> None:
        robots = RobotFileParser()
        robots.parse(self.request("GET", "/robots.txt").text.splitlines())
        for path in ("/index-history-data", "/company-price-history", "/company/nabil"):
            if not robots.can_fetch(USER_AGENT, BASE + path):
                raise Blocked(f"robots.txt no longer allows {path}. Use the CSV upload page instead.")

    def json(self, method: str, path: str, **kwargs) -> dict:
        headers = {"X-Requested-With": "XMLHttpRequest", **kwargs.pop("headers", {})}
        response = self.request(method, path, headers=headers, **kwargs)
        try:
            return response.json()
        except ValueError as error:
            raise Blocked(f"{path} returned a web page instead of data (possibly a CAPTCHA).") from error

    def open_company_page(self, symbol: str) -> None:
        """One normal page view gives us the session token and the id of every company."""
        html = self.request("GET", f"/company/{symbol.lower()}").text
        token = re.search(r'<meta name="_token" content="([^"]+)"', html)
        listing = re.search(r"var cmpjson = (\[.*?\]);", html, re.S)
        if not token or not listing:
            raise RuntimeError("The company page layout has changed; the scraper needs updating.")
        self.token = token.group(1)
        self.company_ids = {c["symbol"].upper(): c["id"] for c in json.loads(listing.group(1))}


def drop_unfinished_day(frame: pd.DataFrame) -> pd.DataFrame:
    """Before the market has closed, today's row is not a real daily close yet."""
    now = datetime.now(NEPAL)
    if (now.hour, now.minute) < (15, 30):
        frame = frame[frame["date"] < now.strftime("%Y-%m-%d")]
    return frame


def index_rows(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows).rename(
        columns={"published_date": "date", "current": "close", "turnover": "volume"})
    return frame[COLUMNS]


def company_rows(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows).rename(columns={"published_date": "date", "traded_quantity": "volume"})
    return frame[COLUMNS]


def read_raw(symbol: str) -> pd.DataFrame:
    path = DATA_DIR / f"{symbol}.csv"
    return pd.read_csv(path, dtype=str) if path.exists() else pd.DataFrame(columns=COLUMNS)


def save(symbol: str, frame: pd.DataFrame) -> pd.DataFrame:
    frame, _ = clean(drop_unfinished_day(frame))
    temporary = DATA_DIR / f"{symbol}.csv.tmp"
    frame.to_csv(temporary, index=False, date_format="%Y-%m-%d")
    temporary.replace(DATA_DIR / f"{symbol}.csv")   # never leaves a half-written file
    return frame


def download_index(site: Site) -> None:
    saved = read_raw("NEPSE")
    begin = saved["date"].max() if len(saved) else FIRST_DATE   # oldest first, so this resumes
    today = datetime.now(NEPAL).strftime("%Y-%m-%d")
    start = 0
    while True:
        page = site.json("GET", "/index-history-data", params={
            "draw": 1, "start": start, "length": PAGE_SIZE,
            "index_id": NEPSE_INDEX_ID, "from": begin, "to": today})
        rows = page["data"]
        if not rows:
            break
        dates = [r["published_date"] for r in rows]
        if dates != sorted(dates):
            raise RuntimeError("The index history order has changed; the scraper needs updating.")
        saved = pd.concat([saved, index_rows(rows)])
        save("NEPSE", saved)
        start += len(rows)
        print(f"  NEPSE  {min(start, page['recordsTotal'])}/{page['recordsTotal']} rows, up to {dates[-1]}", flush=True)
        if start >= page["recordsTotal"]:
            break


def download_company(site: Site, symbol: str, state: dict) -> None:
    if not site.token:
        site.open_company_page(symbol)
    if symbol not in site.company_ids:
        print(f"  {symbol}: not found on sharesansar.com, skipped. Check the spelling.")
        return

    def page(start: int) -> dict:
        try:
            return ask(start)
        except SessionExpired:
            print("    the page session expired, opening the page once more", flush=True)
            site.open_company_page(symbol)
        try:
            return ask(start)
        except SessionExpired as error:
            raise Blocked("The site refused a freshly opened page.") from error

    def ask(start: int) -> dict:
        return site.json("POST", "/company-price-history",
                         headers={"X-CSRF-Token": site.token},
                         data={"draw": 1, "start": start, "length": PAGE_SIZE,
                               "company": site.company_ids[symbol]})

    saved = read_raw(symbol)
    # Step 1: newest days. Saved only once they join up with what we have, so no gap can appear.
    if len(saved):
        newest, fresh, start = saved["date"].max(), [], 0
        while True:
            rows = page(start)["data"]
            fresh += rows
            start += len(rows)
            if not rows or min(r["published_date"] for r in rows) <= newest:
                break
        if fresh:
            saved = pd.concat([saved, company_rows(fresh)])
            save(symbol, saved)
    # Step 2: older days, if the first full download has not finished yet.
    start = int(state.get(symbol, {}).get("offset", 0))
    while not state.get(symbol, {}).get("complete"):
        answer = page(start)
        rows = answer["data"]
        if rows:
            saved = pd.concat([saved, company_rows(rows)])
            save(symbol, saved)
        start += len(rows)
        state[symbol] = {"offset": start, "complete": not rows or start >= answer["recordsTotal"]}
        STATE_FILE.write_text(json.dumps(state, indent=1))
        if start % 500 == 0 or state[symbol]["complete"]:
            print(f"  {symbol}  {start}/{answer['recordsTotal']} rows", flush=True)


def print_report(symbols: list[str]) -> None:
    print("\nDATA QUALITY REPORT (nothing is ever filled in or invented)")
    for symbol in symbols:
        path = DATA_DIR / f"{symbol}.csv"
        if not path.exists():
            continue
        frame, _ = clean(pd.read_csv(path))
        print(f"\n{symbol}: {len(frame)} days, {frame['date'].min():%Y-%m-%d} to {frame['date'].max():%Y-%m-%d}")
        for line in quality_report(frame):
            print("   -", line)


def main() -> int:
    parser = argparse.ArgumentParser(description="Update the saved NEPSE price history.")
    parser.add_argument("symbols", nargs="*", help="e.g. NEPSE NABIL HDL (default: everything)")
    parser.add_argument("--check", action="store_true", help="only print the quality report")
    args = parser.parse_args()

    symbols = [s.upper() for s in args.symbols] or ["NEPSE", *load_companies()["symbol"]]
    if not args.check:
        state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
        site = Site()
        try:
            site.check_robots()
            for symbol in symbols:
                print(f"{symbol} ...", flush=True)
                download_index(site) if symbol == "NEPSE" else download_company(site, symbol, state)
        except Blocked as error:
            print(f"\nSTOPPED: {error}\nData saved so far is safe. Do not try to get around this.")
            return 1
        except KeyboardInterrupt:
            print("\nStopped by you. Run the script again to carry on from here.")
            return 1
        print(f"\nDone with {site.requests_made} polite requests.")
    print_report(symbols)
    return 0


if __name__ == "__main__":
    sys.exit(main())
