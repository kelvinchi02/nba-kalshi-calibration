"""Stage 11 part G: the Kalshi price against a sportsbook line (ANALYSIS_PLAN.md 11.7).

Library for src/pull_espn_odds.py (which builds the data) and notebooks/14_sportsbook.ipynb.

The line comes from the `pickcenter` field of ESPN's public game summary. This module holds
everything that does not touch the network:

  team codes        ESPN's abbreviations to NBA tricodes
  reading a line    the moneyline of one provider entry and its timing label
                    (close, then current, then the unlabeled moneyline; never the opener)
  provider          one provider for all games: the one with a usable two-sided moneyline
                    in the most games
  prices            American moneyline -> implied probability, the bookmaker's margin, and
                    p_book = home / (home + away)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from csv_io import read_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
PROCESSED = REPO_ROOT / "data" / "processed"
LINES_PATH = PROCESSED / "espn_moneylines_2025_26.csv"
PROVIDERS_PATH = PROCESSED / "espn_moneyline_providers_2025_26.csv"
SNAP_PATH = PROCESSED / "snapshots.csv"
RESULTS_DIR = REPO_ROOT / "results"
PART = "sportsbook"
STAGE = "stage11"
PREFIX = "book"
MIN_COVERAGE = 0.5                # plan 11.7: below this share of the main sample, G stops

# ESPN abbreviation -> NBA tricode. Explicit, and checked against every event that is read.
ESPN_TEAMS = {
    "ATL": "ATL", "BKN": "BKN", "BOS": "BOS", "CHA": "CHA", "CHI": "CHI", "CLE": "CLE",
    "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GS": "GSW", "HOU": "HOU", "IND": "IND",
    "LAC": "LAC", "LAL": "LAL", "MEM": "MEM", "MIA": "MIA", "MIL": "MIL", "MIN": "MIN",
    "NO": "NOP", "NY": "NYK", "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX",
    "POR": "POR", "SAC": "SAC", "SA": "SAS", "TOR": "TOR", "UTAH": "UTA", "WSH": "WAS",
}
LABELS = ("close", "current", "unlabeled")       # nearest to tipoff first


# ---------------------------------------------------------------- reading a line

def parse_american(value) -> float:
    """An American moneyline as a number: "-230" -> -230, "+190" -> 190, "EVEN" -> 100.
    Missing, "OFF" or anything that is not a line -> NaN. A line is never between -100
    and 100."""
    if value is None:
        return np.nan
    if isinstance(value, str):
        text = value.strip().upper().replace("−", "-")
        if text in ("EVEN", "EV", "PK"):
            return 100.0
        try:
            value = float(text)
        except ValueError:
            return np.nan
    value = float(value)
    if np.isnan(value) or abs(value) < 100:
        return np.nan
    return value


def read_line(entry: dict) -> dict:
    """The moneyline of one pickcenter entry, with its timing label.

    Returns home_ml, away_ml and label for the line nearest to tipoff that has both sides
    (close, then current, then the unlabeled homeTeamOdds / awayTeamOdds moneyLine), and
    the opening line as home_ml_open, away_ml_open. The opener is recorded and never used.
    """
    ml = entry.get("moneyline") or {}

    def labeled(side: str, label: str) -> float:
        return parse_american(((ml.get(side) or {}).get(label) or {}).get("odds"))

    lines = {label: (labeled("home", label), labeled("away", label))
             for label in ("close", "current")}
    lines["unlabeled"] = (parse_american((entry.get("homeTeamOdds") or {}).get("moneyLine")),
                          parse_american((entry.get("awayTeamOdds") or {}).get("moneyLine")))
    out = {"home_ml": np.nan, "away_ml": np.nan, "label": "",
           "home_ml_open": labeled("home", "open"), "away_ml_open": labeled("away", "open"),
           "home_ml_unlabeled": lines["unlabeled"][0], "away_ml_unlabeled": lines["unlabeled"][1]}
    for label in LABELS:
        home, away = lines[label]
        if not (np.isnan(home) or np.isnan(away)):
            out |= {"home_ml": home, "away_ml": away, "label": label}
            break
    return out


def provider_lines(pickcenter: list[dict] | None) -> list[dict]:
    """One record per provider of a game's pickcenter: its id, name and line."""
    rows = []
    for entry in pickcenter or []:
        provider = entry.get("provider") or {}
        rows.append({"provider_id": str(provider.get("id", "")),
                     "provider_name": provider.get("name", ""), **read_line(entry)})
    return rows


# ---------------------------------------------------------------- provider

def provider_coverage(lines: pd.DataFrame, n_games: int) -> pd.DataFrame:
    """Per provider: games with a usable two-sided moneyline, and the share of n_games."""
    ok = lines[lines["home_ml"].notna() & lines["away_ml"].notna()]
    out = ok.groupby(["provider_id", "provider_name"])["game_id"].nunique().reset_index(
        name="games_with_line")
    out["share_of_main_sample"] = out["games_with_line"] / n_games
    return out.sort_values(["games_with_line", "provider_id"], ascending=[False, True],
                           ignore_index=True)


def choose_provider(coverage: pd.DataFrame) -> str:
    """The provider with a line in the most games. A tie goes to the lower provider id."""
    if coverage.empty:
        raise ValueError("no provider has a moneyline")
    return str(coverage.iloc[0]["provider_id"])


# ---------------------------------------------------------------- prices

def implied_probability(moneyline) -> np.ndarray:
    """100 / (m + 100) for m > 0, and |m| / (|m| + 100) for m < 0."""
    m = np.asarray(moneyline, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):    # m = -100 in the unused branch
        return np.where(m > 0, 100 / (m + 100), np.abs(m) / (np.abs(m) + 100))


def add_prices(lines: pd.DataFrame) -> pd.DataFrame:
    """Add the two implied probabilities, the margin (their sum minus 1) and p_book, the
    home share of that sum."""
    out = lines.copy()
    out["home_implied"] = implied_probability(out["home_ml"])
    out["away_implied"] = implied_probability(out["away_ml"])
    total = out["home_implied"] + out["away_implied"]
    out["margin"] = total - 1
    out["p_book"] = out["home_implied"] / total
    return out


# ---------------------------------------------------------------- sample

def load() -> dict:
    """Everything notebook 14 needs: the main-sample games at tipoff joined to the book's
    line, the coverage table and the margin summary."""
    sn = read_csv(SNAP_PATH)
    at0 = sn.loc[(sn["horizon_h"] == 0) & sn["main_sample"],
                 ["game_id", "game_date", "home_team", "away_team", "home_win", "p_home"]]
    lines = read_csv(LINES_PATH)
    return build_sample(at0, lines, read_csv(PROVIDERS_PATH))


def build_sample(at0: pd.DataFrame, lines: pd.DataFrame, providers: pd.DataFrame) -> dict:
    keep = ["game_id", "espn_event_id", "provider_name", "label", "home_ml", "away_ml",
            "home_ml_open", "away_ml_open"]
    d = at0.merge(add_prices(lines)[keep + ["home_implied", "away_implied", "margin", "p_book"]],
                  on="game_id", how="left", validate="one_to_one")
    d["home_win"] = d["home_win"].astype(int)
    d = d.sort_values("game_id", ignore_index=True)
    has = d["p_book"].notna()
    month = pd.to_datetime(d["game_date"]).dt.strftime("%Y-%m")
    by_month = (pd.DataFrame({"month": month, "has_line": has}).groupby("month")["has_line"]
                .agg(games="size", with_line="sum").reset_index())
    by_month["share_with_line"] = by_month["with_line"] / by_month["games"]
    labels = d.loc[has, "label"].value_counts()
    coverage = pd.DataFrame(
        [("main-sample games", len(d)),
         ("matched to an ESPN event", int(d["espn_event_id"].notna().sum())),
         ("with a usable two-sided moneyline from the chosen provider", int(has.sum())),
         *[(f"of those, line labeled {label}", int(labels.get(label, 0))) for label in LABELS]],
        columns=["group", "count"])
    coverage["share_of_main_sample"] = coverage["count"] / len(d)
    m = d.loc[has, "margin"]
    margin = pd.DataFrame([{"n": int(has.sum()), "mean_margin": m.mean(),
                            "median_margin": m.median(), "min_margin": m.min(),
                            "max_margin": m.max(), "sd_margin": m.std(ddof=1)}])
    return {"sample": d, "coverage": coverage, "coverage_by_month": by_month,
            "providers": providers, "margin": margin,
            "enough": bool(has.mean() >= MIN_COVERAGE)}
