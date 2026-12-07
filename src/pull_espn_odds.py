"""Stage 11 part G data: sportsbook moneylines for the 2025-26 regular season, from ESPN's
public endpoints (ANALYSIS_PLAN.md section 11.7). No account and no key.

  scoreboard   .../scoreboard?dates=YYYYMMDD     the games of one US Eastern date, with
                                                 ESPN's event id
  summary      .../summary?event=<id>            field `pickcenter`: one entry per
                                                 sportsbook, with its moneylines

Steps:
  1. Read the scoreboard of every game date in game_map.csv and match ESPN's events to NBA
     game IDs by date, away team and home team (team codes in sportsbook.py). Every
     unmatched game on either side is printed.
  2. Read the summary of every matched event and keep its `pickcenter` and `odds` fields.
  3. Pick one provider for all games (the one with a two-sided moneyline in the most
     main-sample games) and write one row per game.

Raw cache (gitignored), one gzipped JSON file per request, so a rerun does not ask again:
  data/raw/espn/scoreboard/<YYYYMMDD>.json.gz    the events of the date (id, time, teams)
  data/raw/espn/summary/<event_id>.json.gz       pickcenter and odds as returned
Outputs:
  data/processed/espn_moneylines_2025_26.csv            one row per game
  data/processed/espn_moneyline_providers_2025_26.csv   coverage of each provider seen

Usage:
    python src/pull_espn_odds.py            # fetch what is not cached, then build
    python src/pull_espn_odds.py --cached   # build from the cache only
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from tenacity import before_sleep_log, retry, stop_after_attempt, wait_exponential

import sportsbook
from csv_io import read_csv, write_csv
from seasons import get_season

REPO_ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
RAW_DIR = REPO_ROOT / "data" / "raw" / "espn"
EASTERN = ZoneInfo("America/New_York")
MIN_INTERVAL_S = 0.25                      # at most 4 requests a second
REGULAR_SEASON_TYPE = 2                    # ESPN's season type of the regular season

log = logging.getLogger("pull_espn_odds")


# ---------------------------------------------------------------- requests and cache

class Client:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0 (research script)"
        self._last = 0.0

    @retry(stop=stop_after_attempt(6), wait=wait_exponential(multiplier=1, min=1, max=60),
           before_sleep=before_sleep_log(log, logging.WARNING), reraise=True)
    def get(self, path: str, params: dict) -> dict:
        wait = self._last + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        resp = self.session.get(f"{BASE_URL}/{path}", params=params, timeout=60)
        resp.raise_for_status()
        return resp.json()


def cache_path(kind: str, key: str) -> Path:
    return RAW_DIR / kind / f"{key}.json.gz"


def read_cache(kind: str, key: str) -> dict | None:
    path = cache_path(kind, key)
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, EOFError):
        return None                                   # partial file: fetch again


def write_cache(kind: str, key: str, record: dict) -> None:
    path = cache_path(kind, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(record, f)
    os.replace(tmp, path)


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- scoreboard

def scoreboard_events(payload: dict) -> list[dict]:
    """The events of a scoreboard response: id, start time, season type and the two teams."""
    rows = []
    for e in payload.get("events") or []:
        comp = (e.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): (c.get("team") or {}).get("abbreviation")
                 for c in comp.get("competitors") or []}
        rows.append({"espn_event_id": str(e.get("id")), "espn_event_utc": e.get("date"),
                     "season_type": (e.get("season") or {}).get("type"),
                     "espn_home": teams.get("home"), "espn_away": teams.get("away"),
                     "status": ((comp.get("status") or {}).get("type") or {}).get("name")})
    return rows


def fetch_scoreboard(client: Client | None, day) -> dict:
    key = pd.Timestamp(day).strftime("%Y%m%d")
    cached = read_cache("scoreboard", key)
    if cached is not None:
        return cached
    if client is None:
        raise SystemExit(f"scoreboard {key} is not in the cache")
    payload = client.get("scoreboard", {"dates": key, "limit": 100})
    record = {"date": key, "retrieved_utc": now_utc(), "events": scoreboard_events(payload)}
    write_cache("scoreboard", key, record)
    return record


def match_events(games: pd.DataFrame, events: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(games with espn_event_id where one matches, ESPN regular-season events left over).

    The key is the US Eastern date, the away team and the home team.
    """
    ev = events.copy()
    unknown = sorted((set(ev["espn_home"]) | set(ev["espn_away"])) - set(sportsbook.ESPN_TEAMS))
    ev["home_team"] = ev["espn_home"].map(sportsbook.ESPN_TEAMS)
    ev["away_team"] = ev["espn_away"].map(sportsbook.ESPN_TEAMS)
    known = ev.dropna(subset=["home_team", "away_team"])
    if known.duplicated(["game_date", "away_team", "home_team"]).any():
        raise ValueError("two ESPN events for one date and pair of teams")
    out = games.merge(known[["game_date", "away_team", "home_team", "espn_event_id",
                             "espn_event_utc"]],
                      on=["game_date", "away_team", "home_team"], how="left",
                      validate="one_to_one")
    left = ev[~ev["espn_event_id"].isin(out["espn_event_id"].dropna())
              & (ev["season_type"] == REGULAR_SEASON_TYPE)]
    if unknown:
        log.info("ESPN team codes not in the table (not NBA teams): %s", unknown)
    return out, left.reset_index(drop=True)


# ---------------------------------------------------------------- summary

def fetch_summary(client: Client | None, event_id: str) -> dict:
    cached = read_cache("summary", event_id)
    if cached is not None:
        return cached
    if client is None:
        raise SystemExit(f"summary {event_id} is not in the cache")
    payload = client.get("summary", {"event": event_id})
    record = {"espn_event_id": event_id, "retrieved_utc": now_utc(),
              "pickcenter": payload.get("pickcenter"), "odds": payload.get("odds")}
    write_cache("summary", event_id, record)
    return record


def all_provider_lines(matched: pd.DataFrame, client: Client | None) -> pd.DataFrame:
    """One row per game and provider, with the line read from the summary's pickcenter."""
    rows = []
    todo = matched.dropna(subset=["espn_event_id"])
    for i, g in enumerate(todo.itertuples(index=False), start=1):
        summary = fetch_summary(client, g.espn_event_id)
        for line in sportsbook.provider_lines(summary.get("pickcenter")):
            rows.append({"game_id": g.game_id, "retrieved_date": summary["retrieved_utc"][:10],
                         **line})
        if i % 200 == 0 or i == len(todo):
            log.info("summaries read: %d/%d", i, len(todo))
    cols = ["game_id", "retrieved_date", "provider_id", "provider_name", "home_ml", "away_ml",
            "label", "home_ml_open", "away_ml_open", "home_ml_unlabeled", "away_ml_unlabeled"]
    return pd.DataFrame(rows, columns=cols)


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
    events = []
    for day in sorted(games["game_date"].unique()):
        for e in fetch_scoreboard(client, day)["events"]:
            events.append({"game_date": day, **e})
    events = pd.DataFrame(events)
    log.info("scoreboards: %d dates, %d ESPN events", games["game_date"].nunique(), len(events))

    matched, left = match_events(games, events)
    print(f"NBA regular-season games: {len(matched)}, matched to an ESPN event: "
          f"{matched['espn_event_id'].notna().sum()}")
    if matched["espn_event_id"].isna().any():
        print("NBA games with no ESPN event:")
        print(matched.loc[matched["espn_event_id"].isna(),
                          ["game_id", "game_date", "away_team", "home_team"]].to_string(index=False))
    print(f"ESPN regular-season events on those dates with no NBA game: {len(left)}")
    if len(left):
        print(left[["game_date", "espn_event_id", "espn_away", "espn_home"]].to_string(index=False))
    # ESPN's start time should be the official tipoff.
    start = pd.to_datetime(matched["espn_event_utc"], utc=True)
    shift_min = (start - matched["tipoff_utc"]).dt.total_seconds().abs() / 60
    print(f"ESPN start time equals the official tipoff in {(shift_min == 0).sum()} games; "
          f"differs by more than 15 minutes in {(shift_min > 15).sum()}")

    lines = all_provider_lines(matched, client)
    main_ids = set(matched.loc[matched["main_sample"], "game_id"])
    coverage = sportsbook.provider_coverage(lines[lines["game_id"].isin(main_ids)], len(main_ids))
    print("\nProviders in pickcenter, by main-sample games with a two-sided moneyline:")
    print(coverage.to_string(index=False))
    chosen = sportsbook.choose_provider(coverage)
    one = lines[lines["provider_id"] == chosen]
    out = matched.merge(one, on="game_id", how="left", validate="one_to_one")
    out["espn_event_utc"] = pd.to_datetime(out["espn_event_utc"], utc=True)
    out = out[["game_id", "game_date", "away_team", "home_team", "espn_event_id",
               "espn_event_utc", "provider_id", "provider_name", "label", "home_ml", "away_ml",
               "home_ml_open", "away_ml_open", "home_ml_unlabeled", "away_ml_unlabeled",
               "retrieved_date"]].sort_values("game_id", ignore_index=True)
    write_csv(out, sportsbook.LINES_PATH)
    write_csv(coverage, sportsbook.PROVIDERS_PATH)
    usable = out["home_ml"].notna() & out["game_id"].isin(main_ids)
    print(f"\nChosen provider: {coverage.iloc[0]['provider_name']} (id {chosen})")
    print(f"Main-sample games with a usable two-sided moneyline: {usable.sum()} of "
          f"{len(main_ids)} ({usable.sum() / len(main_ids):.1%})")
    print("Timing label of the line used:", out.loc[usable, "label"].value_counts().to_dict())
    print(f"Saved {sportsbook.LINES_PATH.relative_to(REPO_ROOT)} and "
          f"{sportsbook.PROVIDERS_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
