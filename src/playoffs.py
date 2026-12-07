"""Stage 11 part B: calibration at tipoff in the 2025-26 play-in and playoffs
(ANALYSIS_PLAN.md section 11.5).

Library for notebooks/13_playoffs.ipynb.

Data: data/processed/snapshots_2025_26_postseason.csv and game_map_2025_26_postseason.csv,
built by the regular-season pipeline with --season-phase postseason (git tag data-v3).

The tests are those of Stage 8 on the postseason games: Brier score against the constant
baseline, a and b, the LR test of a = 0 and b = 1, and the block bootstrap by date. The one
difference is the clustering. Standard errors are clustered by playoff series (the pair of
teams that meet in a round), and each play-in game is its own cluster.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

import all_tests
import calibration
from csv_io import read_csv
from seasons import get_season
from stats_tools import B, SEED, brier, fit_logit, lr_test

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"
PART = "playoffs"
STAGE = "stage11"
SEASON = get_season("2025-26", "postseason")
N_BINS = 5
PLAY_IN, PLAYOFF = "005", "004"            # NBA game ID prefixes


# ---------------------------------------------------------------- series

def stage_of(game_id: str) -> str:
    """"play-in" or "playoff", from the NBA game ID prefix."""
    prefix = game_id[:3]
    if prefix == PLAY_IN:
        return "play-in"
    if prefix == PLAYOFF:
        return "playoff"
    raise ValueError(f"{game_id} is not a play-in or playoff game")


def series_cluster(game_id: str, home_team: str, away_team: str) -> str:
    """The cluster of a game: its playoff series (the two teams, in alphabetical order), or
    the game itself for a play-in game."""
    if stage_of(game_id) == "play-in":
        return f"play-in {game_id}"
    return "series " + "-".join(sorted([home_team, away_team]))


def series_code(game_id: str) -> str:
    """Round and series number as the NBA encodes them in a playoff game ID
    (004YY00RSG: round R, series S, game G). Used only to check series_cluster."""
    return game_id[7:9]


# ---------------------------------------------------------------- sample

def build_sample(snapshots: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """(sample, number of main-sample games dropped for a missing or unusable p_home).

    One row per main-sample postseason game at tipoff, sorted by price with the bins of
    plan section 2.1.
    """
    at0 = snapshots[(snapshots["horizon_h"] == 0) & snapshots["main_sample"]]
    ok = at0["p_home"].notna() & (at0["p_home"] > 0) & (at0["p_home"] < 1)
    d = at0.loc[ok, ["game_id", "game_date", "tipoff_utc", "home_team", "away_team", "p_home",
                     "home_win", "price_source", "max_spread", "tipoff_moved"]].copy()
    d["home_win"] = d["home_win"].astype(int)
    d["stage"] = d["game_id"].map(stage_of)
    d["cluster"] = [series_cluster(g, h, a)
                    for g, h, a in zip(d["game_id"], d["home_team"], d["away_team"])]
    d = d.sort_values(["p_home", "game_id"]).reset_index(drop=True)
    d["bin"] = calibration.assign_bins(len(d), N_BINS)
    return d, int((~ok).sum())


def check_clusters(d: pd.DataFrame) -> None:
    """Every playoff series by team pair must be one series by the NBA's own game ID code."""
    playoff = d[d["stage"] == "playoff"]
    codes = playoff.groupby("cluster")["game_id"].agg(lambda s: s.map(series_code).nunique())
    pairs = playoff.groupby(playoff["game_id"].map(series_code))["cluster"].nunique()
    if (codes != 1).any() or (pairs != 1).any():
        raise ValueError("team pairs and NBA series codes do not agree")


def sample_counts(game_map: pd.DataFrame, sample: pd.DataFrame, n_missing: int) -> pd.DataFrame:
    stage = game_map["game_id"].map(stage_of)
    matched, main = game_map["matched"], game_map["main_sample"]
    rows = [
        ("NBA play-in games", int((stage == "play-in").sum())),
        ("NBA playoff games", int((stage == "playoff").sum())),
        ("play-in games matched to a Kalshi event", int((matched & (stage == "play-in")).sum())),
        ("playoff games matched to a Kalshi event", int((matched & (stage == "playoff")).sum())),
        ("games with no Kalshi event (not in the sample)", int((~matched).sum())),
        ("matched games flagged postponed_window (not in the sample)",
         int(game_map["postponed_window"].sum())),
        ("main sample (matched, not postponed_window)", int(main.sum())),
        ("main sample games with p_home missing or unusable at tipoff (dropped)", n_missing),
        ("games in the analysis", len(sample)),
        ("of those, play-in games", int((sample["stage"] == "play-in").sum())),
        ("of those, playoff games", int((sample["stage"] == "playoff").sum())),
        ("of those, flagged tipoff_moved (kept)", int(sample["tipoff_moved"].sum())),
        ("clusters (playoff series, and each play-in game)", sample["cluster"].nunique()),
        ("of those, playoff series", sample.loc[sample["stage"] == "playoff", "cluster"].nunique()),
        ("game dates in the analysis", sample["game_date"].nunique()),
    ]
    out = pd.DataFrame(rows, columns=["group", "count"])
    out["first_game_date"] = str(sample["game_date"].min())
    out["last_game_date"] = str(sample["game_date"].max())
    return out


def load() -> dict:
    """Everything notebook 13 needs: the sample, the games with no Kalshi event, counts."""
    snapshots = read_csv(SEASON.snapshots_path)
    game_map = read_csv(SEASON.game_map_path)
    sample, n_missing = build_sample(snapshots)
    check_clusters(sample)
    unmatched = game_map.loc[~game_map["matched"], ["game_id", "game_date", "away_team",
                                                    "home_team", "game_label"]]
    return {"sample": sample, "counts": sample_counts(game_map, sample, n_missing),
            "unmatched": unmatched.reset_index(drop=True)}


# ---------------------------------------------------------------- calibration

def calibration_tables(d: pd.DataFrame, n_boot: int = B, seed: int = SEED) -> dict:
    """Stage 8 on the postseason sample, with standard errors clustered by series."""
    bins = calibration.calibration_bins(d)
    bs = brier(d["p_home"], d["home_win"])
    fit = fit_logit(d["p_home"], d["home_win"], groups=d["cluster"])
    logistic = calibration.logistic_table(fit, d["cluster"].nunique())
    lr = lr_test(d["p_home"], d["home_win"])
    boot = calibration.block_bootstrap(d, n_boot=n_boot, seed=seed, n_bins=N_BINS,
                                       tolerate_failed_fit=True)
    summary = calibration.bootstrap_summary(
        boot, calibration.point_estimates(bs, fit, lr, bins), d["game_date"].nunique())
    ci = summary.set_index("statistic")
    logistic["boot_lo"] = [ci.loc[t, "boot_lo"] for t in logistic["term"]]
    logistic["boot_hi"] = [ci.loc[t, "boot_hi"] for t in logistic["term"]]
    return {"bins": calibration.add_bootstrap_intervals(bins, summary),
            "brier": pd.DataFrame([bs]), "logistic": logistic, "lr": pd.DataFrame([lr]),
            "bootstrap": summary, "boot": boot}


def tests_table(cal: dict) -> pd.DataFrame:
    """The tests of part B in the common layout. playoff_lr is the primary test."""
    lr = cal["lr"].iloc[0]
    bs = cal["brier"].iloc[0]
    n = int(bs["n"])
    rows = [all_tests.joint_row(
        PART, "playoff_lr",
        "2025-26 play-in and playoffs, calibration at tipoff: LR test of a = 0 and b = 1",
        "a = 0 and b = 1", n, lr["lr_stat"], 2, lr["p_value"], "LR", "LR chi2")]
    for r in cal["logistic"].itertuples(index=False):
        short = "a" if r.term == "intercept_a" else "b"
        rows.append(all_tests.wald_row(
            PART, f"playoff_{short}",
            f"2025-26 play-in and playoffs, calibration at tipoff: {short} "
            "(clustered by series)", f"{short} = {r.null_value:g}", r.n, r.estimate,
            r.se_cluster, r.p_value, null_value=r.null_value, boot=(r.boot_lo, r.boot_hi)))
    rows.append(all_tests.bootstrap_row(
        PART, "playoff_brier_diff",
        "2025-26 play-in and playoffs: Brier score minus the constant baseline",
        "the two are equal", n, bs["brier_diff"], cal["boot"]["brier_diff"], unit="games"))
    return all_tests.table(rows)
