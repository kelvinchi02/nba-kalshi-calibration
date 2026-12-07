"""Stage 11 part A: the Kalshi price against a public statistics model
(ANALYSIS_PLAN.md section 11.4).

Library for notebooks/12_model_benchmark.ipynb.

The model uses public box scores only, and only what was known before each game:

  feature   x = home team's average point differential per game - away team's, each over
            the team's regular-season games on earlier US Eastern dates
  model     logit P(home_win = 1) = alpha + beta * x, alpha being the home court effect
  window    expanding: the forecast for a game on date D comes from the model fitted to
            the games on dates before D in which x exists

Eligible games are the main-sample games in which both teams have at least 10 earlier
games. On those, the model forecast is compared with the Kalshi tipoff price
(encompassing.py).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from csv_io import read_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
GAMES_PATH = REPO_ROOT / "data" / "processed" / "nba_games_2025_26.csv"
SNAP_PATH = REPO_ROOT / "data" / "processed" / "snapshots.csv"
RESULTS_DIR = REPO_ROOT / "results"
PART = "model_benchmark"
STAGE = "stage11"
PREFIX = "model"
MODEL_NAME = "the statistics model"
MIN_EARLIER_GAMES = 10


# ---------------------------------------------------------------- feature

def add_feature(games: pd.DataFrame) -> pd.DataFrame:
    """Each team's record before the game, and the feature x.

    For each game: home_games_before, away_games_before (regular-season games on earlier
    dates), home_avg_diff, away_avg_diff (average point differential per game over them,
    missing when there are none) and x = home_avg_diff - away_avg_diff. Games of the same
    date never count as earlier, whatever their tipoff time.
    """
    out = games.sort_values(["game_date", "game_id"], ignore_index=True).copy()
    total: dict[str, float] = {}
    played: dict[str, int] = {}
    cols = {k: np.full(len(out), np.nan) for k in ("home_avg_diff", "away_avg_diff")}
    counts = {k: np.zeros(len(out), dtype=int) for k in ("home_games_before", "away_games_before")}
    for _, day in out.groupby("game_date", sort=True):
        for i, g in zip(day.index, day.itertuples(index=False)):
            for side, team in (("home", g.home_team), ("away", g.away_team)):
                n = played.get(team, 0)
                counts[f"{side}_games_before"][i] = n
                if n:
                    cols[f"{side}_avg_diff"][i] = total[team] / n
        for g in day.itertuples(index=False):        # the day's results, after its features
            margin = float(g.home_score) - float(g.away_score)
            for team, diff in ((g.home_team, margin), (g.away_team, -margin)):
                total[team] = total.get(team, 0.0) + diff
                played[team] = played.get(team, 0) + 1
    for k, v in {**counts, **cols}.items():
        out[k] = v
    out["x"] = out["home_avg_diff"] - out["away_avg_diff"]
    return out


# ---------------------------------------------------------------- expanding forecasts

def fit_model(x, y):
    """Logit of home_win on [1, x]."""
    X = np.column_stack([np.ones(len(x)), np.asarray(x, dtype=float)])
    return sm.Logit(np.asarray(y, dtype=float), X).fit(disp=0)


def expanding_forecasts(games: pd.DataFrame, min_earlier: int = MIN_EARLIER_GAMES) -> pd.DataFrame:
    """Add the forecast of every game in which both teams have `min_earlier` earlier games.

    New columns: n_train (training games behind the forecast), alpha, beta (the fitted
    coefficients) and p_model. They are missing for the other games. The model for date D
    is fitted on the games of earlier dates in which x exists, so every game of one date
    shares one model.
    """
    out = games.copy()
    for col in ("n_train", "alpha", "beta", "p_model"):
        out[col] = np.nan
    has_x = out["x"].notna()
    forecast = (out["home_games_before"] >= min_earlier) & (out["away_games_before"] >= min_earlier)
    y = out["home_win"].astype(float)
    for day in sorted(out.loc[forecast, "game_date"].unique()):
        train = has_x & (out["game_date"] < day)
        fit = fit_model(out.loc[train, "x"], y[train])
        if not np.all(np.isfinite(fit.params)):
            raise ValueError(f"the model for {day} could not be fitted")
        alpha, beta = (float(v) for v in fit.params)
        rows = forecast & (out["game_date"] == day)
        out.loc[rows, "n_train"] = int(train.sum())
        out.loc[rows, "alpha"] = alpha
        out.loc[rows, "beta"] = beta
        out.loc[rows, "p_model"] = 1 / (1 + np.exp(-(alpha + beta * out.loc[rows, "x"])))
    return out


# ---------------------------------------------------------------- sample

def load() -> dict:
    """Everything notebook 12 needs: every regular-season game with its feature and
    forecast, the eligible main-sample games with the Kalshi price, and the counts."""
    games = expanding_forecasts(add_feature(read_csv(GAMES_PATH)))
    sn = read_csv(SNAP_PATH)
    at0 = sn.loc[(sn["horizon_h"] == 0) & sn["main_sample"], ["game_id", "p_home"]]
    return build_sample(games, at0)


def build_sample(games: pd.DataFrame, at0: pd.DataFrame) -> dict:
    """Join the forecasts to the main-sample tipoff prices and count each step."""
    main = games.merge(at0, on="game_id", how="inner", validate="one_to_one")
    eligible = main[main["p_model"].notna()].sort_values("game_id", ignore_index=True)
    sample = eligible[["game_id", "game_date", "home_team", "away_team", "home_win",
                       "home_games_before", "away_games_before", "home_avg_diff",
                       "away_avg_diff", "x", "n_train", "alpha", "beta", "p_model",
                       "p_home"]].copy()
    sample["home_win"] = sample["home_win"].astype(int)
    sample["n_train"] = sample["n_train"].astype(int)
    last = games.loc[games["p_model"].notna()].sort_values(["game_date", "game_id"]).iloc[-1]
    counts = pd.DataFrame([
        ("regular-season games in the NBA file", len(games)),
        ("of those, games in which the feature exists (both teams have an earlier game)",
         int(games["x"].notna().sum())),
        ("main-sample games", len(main)),
        ("main-sample games in which a team has fewer than 10 earlier games (not eligible)",
         len(main) - len(eligible)),
        ("eligible games (evaluated)", len(sample)),
        ("game dates of the eligible games", sample["game_date"].nunique()),
        ("training games behind the first forecast", int(sample["n_train"].min())),
        ("training games behind the last forecast", int(sample["n_train"].max())),
    ], columns=["group", "count"])
    counts["first_eligible_date"] = str(sample["game_date"].min())
    counts["last_eligible_date"] = str(sample["game_date"].max())
    fits = sample.sort_values(["game_date", "game_id"]).drop_duplicates("game_date")
    return {"games": games, "sample": sample, "counts": counts,
            "fits": fits[["game_date", "n_train", "alpha", "beta"]].reset_index(drop=True),
            "last_fit": {"game_date": str(last["game_date"]), "n_train": int(last["n_train"]),
                         "alpha": float(last["alpha"]), "beta": float(last["beta"])}}
