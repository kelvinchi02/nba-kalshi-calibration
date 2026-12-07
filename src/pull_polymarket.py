"""Stage 11 part F data: Polymarket prices just before tipoff for the 2025-26 regular season
(ANALYSIS_PLAN.md section 11.8). Public endpoints, no account and no key.

  market list  gamma-api.polymarket.com/events?series_id=<NBA series>
               one event per game; its game-winner market has sportsMarketType "moneyline"
               and one outcome per team
  trades       data-api.polymarket.com/v2/trades?condition=<conditionId>
               every fill of the market, newest first, 1,000 a page, paged by cursor.
               The endpoint has no time filter for one market, so each market is read from
               its last trade back to one hour before the official tipoff.

Steps:
  1. List the NBA events whose end date lies in the regular season and keep each event's
     game-winner market.
  2. Match markets to NBA game IDs by US Eastern date and both teams (team names in
     polymarket.py). Unmatched games and unmatched markets are printed. A game with two
     markets gets neither.
  3. For every matched market, walk the trades back until a page reaches one hour before
     the official NBA tipoff (or the trades run out), and keep the trades before tipoff.
  4. Price per game: the home price of the last trade strictly before tipoff, its age, and
     the 10-minute VWAP.

Raw cache (gitignored), so a rerun does not ask again:
  data/raw/polymarket/events.json.gz              the listed events, trimmed to what is used
  data/raw/polymarket/trades/<conditionId>.json.gz   the trades before tipoff that were read
Outputs:
  data/processed/polymarket_prices_2025_26.csv              one row per regular-season game
  data/processed/polymarket_unmatched_markets_2025_26.csv   listed markets with no such game

Usage:
    python src/pull_polymarket.py            # fetch what is not cached, then build
    python src/pull_polymarket.py --cached   # build from the cache only
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests
from tenacity import before_sleep_log, retry, stop_after_attempt, wait_exponential

import polymarket as pm
from csv_io import read_csv, write_csv
from seasons import get_season

REPO_ROOT = Path(__file__).resolve().parents[1]
GAMMA_URL = "https://gamma-api.polymarket.com/events"
TRADES_URL = "https://data-api.polymarket.com/v2/trades"
RAW_DIR = REPO_ROOT / "data" / "raw" / "polymarket"
NBA_SERIES_ID = 10345                      # Gamma's series of NBA games (slug nba-2026)
PAGE = 1000                                # the trades endpoint's largest page
MIN_INTERVAL_S = 0.125                     # at most 8 requests a second, all threads together
WORKERS = 4
MAX_PAGES = 600                            # a market is never read past 600,000 trades
TRADE_FIELDS = ("timestamp", "side", "outcome", "outcome_index", "price", "size",
                "transaction_hash")

log = logging.getLogger("pull_polymarket")


# ---------------------------------------------------------------- requests and cache

class Client:
    """One session for all threads, with one shared pace."""

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0 (research script)"
        self._lock = threading.Lock()
        self._next = 0.0

    def _pace(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self._next - now
            self._next = max(now, self._next) + MIN_INTERVAL_S
        if wait > 0:
            time.sleep(wait)

    @retry(stop=stop_after_attempt(7), wait=wait_exponential(multiplier=1, min=1, max=60),
           before_sleep=before_sleep_log(log, logging.WARNING), reraise=True)
    def get(self, url: str, params: dict):
        self._pace()
        resp = self.session.get(url, params=params, timeout=90)
        resp.raise_for_status()
        return resp.json()


def read_gz(path: Path):
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, EOFError):
        return None                                   # partial file: fetch again


def write_gz(path: Path, record) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{threading.get_ident()}.tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(record, f)
    os.replace(tmp, path)


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- market list

def trim_event(event: dict) -> dict:
    """An event with only the fields that are used, and only its game-winner markets."""
    markets = [{k: m.get(k) for k in ("id", "conditionId", "slug", "question", "outcomes",
                                      "clobTokenIds", "gameStartTime", "closed", "closedTime",
                                      "volume", "sportsMarketType")}
               for m in event.get("markets") or [] if m.get("sportsMarketType") == pm.MONEYLINE]
    return {**{k: event.get(k) for k in ("id", "slug", "title", "eventDate", "startTime",
                                         "endDate", "closed")},
            "n_markets": len(event.get("markets") or []), "markets": markets}


def fetch_events(client: Client | None, first_day, last_day) -> dict:
    """The NBA events with an end date from first_day to two days after last_day."""
    path = RAW_DIR / "events.json.gz"
    cached = read_gz(path)
    if cached is not None:
        return cached
    if client is None:
        raise SystemExit("the Polymarket event list is not in the cache")
    lo = f"{pd.Timestamp(first_day):%Y-%m-%d}T00:00:00Z"
    hi = f"{pd.Timestamp(last_day) + timedelta(days=2):%Y-%m-%d}T00:00:00Z"
    events, offset = {}, 0
    while True:
        page = client.get(GAMMA_URL, {"series_id": NBA_SERIES_ID, "end_date_min": lo,
                                      "end_date_max": hi, "order": "endDate",
                                      "ascending": "true", "limit": 100, "offset": offset})
        for event in page:
            events[str(event["id"])] = trim_event(event)
        offset += len(page)
        log.info("events listed: %d", offset)
        if len(page) < 100:
            break
    record = {"retrieved_utc": now_utc(), "end_date_min": lo, "end_date_max": hi,
              "rows_returned": offset, "events": list(events.values())}
    write_gz(path, record)
    return record


# ---------------------------------------------------------------- trades

def walk_trades(client: Client, condition_id: str, tipoff_s: int) -> dict:
    """Read one market's trades from the newest back until a page reaches one hour before
    tipoff. Keeps the trades before tipoff; counts the ones at or after it."""
    floor = tipoff_s - pm.MAX_AGE_S
    kept, cursor, pages, after, oldest, complete = [], None, 0, 0, None, False
    while pages < MAX_PAGES:
        params = {"condition": condition_id, "limit": PAGE}
        if cursor:
            params["cursor"] = cursor
        body = client.get(TRADES_URL, params)
        rows, paging = body.get("data") or [], body.get("pagination") or {}
        pages += 1
        for row in rows:
            if int(row["timestamp"]) < tipoff_s:
                kept.append({k: row.get(k) for k in TRADE_FIELDS})
            else:
                after += 1
        if rows:
            oldest = min(int(row["timestamp"]) for row in rows)
        cursor = paging.get("next_cursor")
        # Done when everything from the last hour is in hand and so is the last trade
        # before tipoff, or when the market has no older trades.
        if (oldest is not None and oldest < floor) or not paging.get("has_more") or not cursor:
            complete = True
            break
    return {"condition_id": condition_id, "tipoff_s": tipoff_s, "retrieved_utc": now_utc(),
            "pages": pages, "trades_at_or_after_tipoff": after, "oldest_ts_read": oldest,
            "complete": complete, "trades": kept}


def fetch_trades(client: Client | None, condition_id: str, tipoff_s: int) -> dict:
    path = RAW_DIR / "trades" / f"{condition_id}.json.gz"
    cached = read_gz(path)
    if cached is not None and cached.get("tipoff_s") == tipoff_s and cached.get("complete"):
        return cached
    if client is None:
        raise SystemExit(f"trades of {condition_id} are not in the cache")
    record = walk_trades(client, condition_id, tipoff_s)
    write_gz(path, record)
    return record


def game_prices(matched: pd.DataFrame, client: Client | None) -> pd.DataFrame:
    """One row per matched game with the prices of polymarket.pregame_prices."""
    todo = matched.dropna(subset=["condition_id"])
    done = [0]
    lock = threading.Lock()

    def one(g) -> dict:
        tipoff_s = int(g.tipoff_utc.timestamp())
        record = fetch_trades(client, g.condition_id, tipoff_s)
        trades = pd.DataFrame(record["trades"], columns=list(TRADE_FIELDS))
        row = {"game_id": g.game_id, "retrieved_date": record["retrieved_utc"][:10],
               "pages_read": record["pages"], "read_complete": bool(record["complete"]),
               "n_trades_after_tipoff": record["trades_at_or_after_tipoff"],
               **pm.pregame_prices(trades, int(g.home_index), tipoff_s)}
        if len(trades):
            named = trades["outcome"].map(pm.POLY_TEAMS)
            want = trades["outcome_index"].astype(int).map({0: g.team_0, 1: g.team_1})
            if not (named == want).all():
                raise ValueError(f"{g.poly_slug}: a trade's outcome name does not fit its index")
        with lock:
            done[0] += 1
            if done[0] % 100 == 0 or done[0] == len(todo):
                log.info("markets read: %d/%d", done[0], len(todo))
        return row

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        rows = list(pool.map(one, list(todo.itertuples(index=False))))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- main

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--cached", action="store_true", help="build from the cache only")
    args = parser.parse_args()
    client = None if args.cached else Client()

    game_map = read_csv(get_season().game_map_path)
    games = game_map[["game_id", "game_date", "away_team", "home_team", "tipoff_utc",
                      "main_sample"]]
    listing = fetch_events(client, games["game_date"].min(), games["game_date"].max())
    markets = pm.markets_table(listing["events"])
    per_event = pd.Series([len(e["markets"]) for e in listing["events"]]).value_counts().to_dict()
    print(f"Polymarket NBA events listed ({listing['end_date_min']} to {listing['end_date_max']}): "
          f"{len(listing['events'])}; game-winner markets per event: {per_event}")
    names = set(markets["outcome_0"]) | set(markets["outcome_1"])
    print("Outcome names that are not NBA teams:", sorted(names - set(pm.POLY_TEAMS)))

    matched, left = pm.match_markets(games, markets)
    has = matched["condition_id"].notna()
    print(f"NBA regular-season games: {len(matched)}, matched to a Polymarket market: {has.sum()}")
    if (~has).any():
        print("NBA games with no Polymarket market:")
        print(matched.loc[~has, ["game_id", "game_date", "away_team", "home_team"]].to_string(index=False))
    print(f"Games with two Polymarket markets (none used): {(matched['poly_markets'] > 1).sum()}")
    print(f"Listed game-winner markets not used: {len(left)}")
    if len(left):
        print(left[["poly_slug", "poly_title", "poly_date", "poly_volume", "reason"]].to_string(index=False))
    shift_min = (matched["poly_start_utc"] - matched["tipoff_utc"]).dt.total_seconds() / 60
    print(f"Polymarket's game start equals the official tipoff in {(shift_min == 0).sum()} games; "
          f"differs by more than 15 minutes in {(shift_min.abs() > 15).sum()}. "
          "The official tipoff is the one used.")

    prices = game_prices(matched, client)
    out = matched.merge(prices, on="game_id", how="left", validate="one_to_one")
    out["last_trade_utc"] = pd.to_datetime(out["last_trade_ts"], unit="s", utc=True)
    out["poly_tipoff_shift_min"] = shift_min
    out = out[["game_id", "game_date", "away_team", "home_team", "tipoff_utc", "poly_markets",
               "poly_event_id", "poly_slug", "condition_id", "home_outcome", "poly_start_utc",
               "poly_tipoff_shift_min", "poly_volume", "p_poly_last", "last_trade_utc",
               "last_trade_age_min", "usable", "n_trades_60m", "n_trades_10m", "size_10m",
               "p_poly_vwap_10m", "n_trades_after_tipoff", "pages_read", "read_complete",
               "retrieved_date"]].sort_values("game_id", ignore_index=True)
    out["usable"] = out["usable"].astype("boolean").astype("Int64")
    out["read_complete"] = out["read_complete"].astype("boolean").astype("Int64")
    write_csv(out, pm.PRICES_PATH)
    write_csv(left, pm.UNMATCHED_PATH)

    main_ids = set(games.loc[games["main_sample"], "game_id"])
    m = out[out["game_id"].isin(main_ids)]
    usable = int(m["usable"].fillna(0).sum())
    print(f"\nMarkets not read to the end of the hour before tipoff: "
          f"{int((out['read_complete'] == 0).sum())}")
    print(f"Pages read per market: median {out['pages_read'].median():.0f}, "
          f"largest {out['pages_read'].max():.0f}")
    print(f"Main-sample games with a trade before tipoff: {m['p_poly_last'].notna().sum()} of {len(main_ids)}")
    print(f"Main-sample games with a usable p_poly: {usable} of {len(main_ids)} "
          f"({usable / len(main_ids):.1%})")
    print(f"Main-sample games with the 10-minute VWAP: {m['p_poly_vwap_10m'].notna().sum()}")
    print(f"Saved {pm.PRICES_PATH.relative_to(REPO_ROOT)} and {pm.UNMATCHED_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
