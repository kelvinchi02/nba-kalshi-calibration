"""Stage 11 parts C and D (ANALYSIS_PLAN.md sections 11.2 and 11.3).

Library for notebooks/11_robustness.ipynb.

Part C. The Stage 8 tipoff calibration with two other prices in place of the midpoint: the
last trade (p_home_last) and the 10-minute volume-weighted price (p_home_vwap_10m). For
each: Brier score against the constant baseline, a and b with standard errors clustered by
home team, the LR test of a = 0 and b = 1, and the block bootstrap by date.

Part D. Descriptive. The season-half model of 10.5 and the monthly fits of X2, put in
probability units: the fitted home-win probability of a home team priced at 0.6, 0.7 and
0.8 in each group, with bootstrap intervals.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import all_tests
import calibration
import stats_tools
import subgroups
from csv_io import read_csv
from plot_style import COLORS, apply_style
from stats_tools import B, SEED, brier, fit_logit, logit, lr_test

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAP_PATH = REPO_ROOT / "data" / "processed" / "snapshots.csv"
RESULTS_DIR = REPO_ROOT / "results"
PART = "alternative_prices"
STAGE = "stage11"

# column, label in the tables, start of the test ids
MIDPOINT = ("p_home_mid", "midpoint")
ALTERNATIVES = (("p_home_last", "last trade", "last_price"),
                ("p_home_vwap_10m", "10-minute VWAP", "vwap_price"))


# ================================================================ Part C

def load_prices() -> pd.DataFrame:
    """Main sample at horizon 0, one row per game, with the three price types."""
    sn = read_csv(SNAP_PATH)
    d = sn[(sn["horizon_h"] == 0) & sn["main_sample"]]
    d = d[["game_id", "game_date", "home_team", "away_team", "home_win", "p_home",
           "p_home_mid", "p_home_last", "p_home_vwap_10m"]].copy()
    d["home_win"] = d["home_win"].astype(int)
    return d.sort_values("game_id", ignore_index=True)


def usable(p: pd.Series) -> pd.Series:
    """True where the price exists and lies strictly between 0 and 1."""
    return p.notna() & (p > 0) & (p < 1)


def price_counts(d: pd.DataFrame) -> pd.DataFrame:
    """Per price type: games with a usable price and games dropped."""
    rows = []
    for col, label in (MIDPOINT, *[(c, name) for c, name, _ in ALTERNATIVES]):
        ok = usable(d[col])
        rows.append({"price": label, "column": col, "main_sample_games": len(d),
                     "missing": int(d[col].isna().sum()),
                     "not_between_0_and_1": int((d[col].notna() & ~ok).sum()),
                     "games_used": int(ok.sum()),
                     "game_dates_used": d.loc[ok, "game_date"].nunique()})
    return pd.DataFrame(rows)


def price_differences(d: pd.DataFrame) -> pd.DataFrame:
    """Descriptive: how far each alternative price is from the midpoint, game by game."""
    rows = []
    for col, label, _ in ALTERNATIVES:
        x = d[usable(d[col]) & usable(d[MIDPOINT[0]])]
        diff = x[col] - x[MIDPOINT[0]]
        rows.append({"price": label, "n": len(x), "mean_diff": diff.mean(),
                     "mean_abs_diff": diff.abs().mean(), "median_abs_diff": diff.abs().median(),
                     "max_abs_diff": diff.abs().max(),
                     "share_abs_diff_above_0.02": float((diff.abs() > 0.02).mean()),
                     "correlation_with_midpoint": float(np.corrcoef(x[col], x[MIDPOINT[0]])[0, 1])})
    return pd.DataFrame(rows)


def calibrate(d: pd.DataFrame, col: str, n_boot: int = B, seed: int = SEED) -> dict:
    """The Stage 8 tables for one price column, on the games where it is usable."""
    x = d[usable(d[col])].sort_values("game_id", ignore_index=True)
    p, y = x[col].to_numpy(float), x["home_win"].to_numpy(float)
    bs = brier(p, y)
    fit = fit_logit(p, y, groups=x["home_team"])
    logistic = calibration.logistic_table(fit, x["home_team"].nunique())
    lr = lr_test(p, y)
    no_bins = np.zeros(len(x), dtype=int)
    boot = stats_tools.block_bootstrap(
        x["game_date"],
        lambda idx: calibration.replicate_statistics(p[idx], y[idx], no_bins[idx], n_bins=0),
        n_boot=n_boot, seed=seed)
    point = {k: bs[k] for k in ("brier", "brier_baseline", "brier_diff", "brier_skill")}
    point |= {"intercept_a": fit.params[0], "slope_b": fit.params[1], "lr_stat": lr["lr_stat"]}
    summary = stats_tools.percentile_summary(boot, point, x["game_date"].nunique())
    ci = summary.set_index("statistic")
    logistic["boot_lo"] = [ci.loc[t, "boot_lo"] for t in logistic["term"]]
    logistic["boot_hi"] = [ci.loc[t, "boot_hi"] for t in logistic["term"]]
    return {"brier": bs, "logistic": logistic, "lr": lr, "bootstrap": summary, "boot": boot,
            "n": len(x)}


def alternative_price_tables(d: pd.DataFrame, n_boot: int = B, seed: int = SEED) -> dict:
    """Parts of the calibration for every price, side by side.

    Rows are labeled by price and sample. The midpoint on the full main sample is Stage 8.
    Where an alternative price drops games, the midpoint is refitted on the same games.
    """
    runs = [("midpoint", "main sample (Stage 8)", calibrate(d, MIDPOINT[0], n_boot, seed))]
    alternatives = {}
    for col, label, prefix in ALTERNATIVES:
        kept = d[usable(d[col])]
        run = calibrate(d, col, n_boot, seed)
        alternatives[prefix] = (label, run)
        runs.append((label, f"games with a {label} price", run))
        if len(kept) < len(d):
            runs.append(("midpoint", f"games with a {label} price",
                         calibrate(kept, MIDPOINT[0], n_boot, seed)))

    def stack(key: str) -> pd.DataFrame:
        frames = []
        for price, sample, run in runs:
            t = run[key] if isinstance(run[key], pd.DataFrame) else pd.DataFrame([run[key]])
            t = t.copy()
            t.insert(0, "sample", sample)
            t.insert(0, "price", price)
            frames.append(t)
        return pd.concat(frames, ignore_index=True)

    tables = {"brier": stack("brier"), "logistic": stack("logistic"), "lr": stack("lr"),
              "bootstrap": stack("bootstrap")}
    tables["tests"] = tests_table(alternatives)
    return tables


def tests_table(alternatives: dict) -> pd.DataFrame:
    """The tests of part C in the common layout. <prefix>_lr with the last trade price is
    the primary test."""
    rows = []
    for prefix, (label, run) in alternatives.items():
        n, lr = run["n"], run["lr"]
        rows.append(all_tests.joint_row(
            PART, f"{prefix}_lr",
            f"calibration at tipoff with the {label} price: LR test of a = 0 and b = 1",
            "a = 0 and b = 1", n, lr["lr_stat"], 2, lr["p_value"], "LR", "LR chi2"))
        for r in run["logistic"].itertuples(index=False):
            short = "a" if r.term == "intercept_a" else "b"
            rows.append(all_tests.wald_row(
                PART, f"{prefix}_{short}", f"calibration at tipoff with the {label} price: {short}",
                f"{short} = {r.null_value:g}", r.n, r.estimate, r.se_cluster, r.p_value,
                null_value=r.null_value, boot=(r.boot_lo, r.boot_hi)))
        rows.append(all_tests.bootstrap_row(
            PART, f"{prefix}_brier_diff",
            f"Brier score of the {label} price minus the constant baseline",
            "the two are equal", n, run["brier"]["brier_diff"], run["boot"]["brier_diff"],
            unit="games"))
    return all_tests.table(rows)


# ================================================================ Part D

PRICES = (0.6, 0.7, 0.8)
CURVE = np.round(np.arange(0.05, 0.951, 0.01), 2)
HALVES = subgroups.SPLITS["season_half"]            # ("early", "late")


def logistic(x):
    return 1 / (1 + np.exp(-np.asarray(x, dtype=float)))


def fitted_probability(a: float, b: float, price) -> np.ndarray:
    """Fitted home-win probability of a home team priced at `price`."""
    return logistic(a + b * logit(price))


def group_coefficients(d: pd.DataFrame) -> pd.DataFrame:
    """a and b of every group, from the fits that already exist: the season-half
    interaction model of 10.5 and the monthly fits of X2."""
    fit, names = subgroups.fit_interaction(d, "season_half")
    coef = dict(zip(names, fit.params))
    rows = [{"grouping": "season_half", "group": "early",
             "a": coef["intercept_a"], "b": coef["slope_b"]},
            {"grouping": "season_half", "group": "late",
             "a": coef["intercept_a"] + coef["intercept_shift_late"],
             "b": coef["slope_b"] + coef["slope_shift_late"]}]
    for r in subgroups.monthly_slopes(d).itertuples(index=False):
        rows.append({"grouping": "month", "group": r.month, "a": r.intercept_a, "b": r.slope_b})
    out = pd.DataFrame(rows)
    labels = group_labels(d)
    out["n"] = [int((labels[g] == name).sum()) for g, name in zip(out["grouping"], out["group"])]
    return out


def group_labels(d: pd.DataFrame) -> dict[str, np.ndarray]:
    """Each game's group in the two groupings, as assigned in the full sample."""
    return {"season_half": d["season_half"].to_numpy(),
            "month": subgroups.month_group(d["game_date"]).to_numpy()}


def _fit_ab(p, y) -> tuple[float, float]:
    """a and b of one group's recalibration fit. Missing when the model cannot be fitted."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")          # separation or no convergence: no fit
            fit = fit_logit(p, y)
        if np.all(np.isfinite(fit.params)):
            return float(fit.params[0]), float(fit.params[1])
    except Exception:  # noqa: BLE001 - a replicate without a fit is counted, not fatal
        pass
    return np.nan, np.nan


def bootstrap_coefficients(d: pd.DataFrame, n_boot: int = B, seed: int = SEED) -> pd.DataFrame:
    """One block bootstrap by date over the whole sample. Each replicate refits every
    group's model on that replicate's games of the group. Columns a|<grouping>|<group> and
    b|<grouping>|<group>."""
    p, y = d["p_home"].to_numpy(float), d["home_win"].to_numpy(float)
    labels = group_labels(d)
    groups = [(g, name) for g, lab in labels.items() for name in sorted(set(lab))]

    def replicate(idx: np.ndarray) -> dict:
        rec = {}
        for g, name in groups:
            mask = labels[g][idx] == name
            a, b = _fit_ab(p[idx][mask], y[idx][mask]) if mask.sum() > 2 else (np.nan, np.nan)
            rec[f"a|{g}|{name}"], rec[f"b|{g}|{name}"] = a, b
        return rec

    return stats_tools.block_bootstrap(d["game_date"], replicate, n_boot=n_boot, seed=seed)


def _boot_fitted(boot: pd.DataFrame, grouping: str, group: str, price) -> np.ndarray:
    """Replicates (rows) by prices (columns) of the fitted probability of one group."""
    a = boot[f"a|{grouping}|{group}"].to_numpy(float)[:, None]
    b = boot[f"b|{grouping}|{group}"].to_numpy(float)[:, None]
    return logistic(a + b * logit(np.atleast_1d(price))[None, :])


def _interval(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(2.5th percentile, 97.5th percentile, replicates used) per column, missing left out."""
    return (np.nanpercentile(x, 2.5, axis=0), np.nanpercentile(x, 97.5, axis=0),
            np.sum(~np.isnan(x), axis=0))


def fitted_table(coef: pd.DataFrame, boot: pd.DataFrame, prices=PRICES) -> pd.DataFrame:
    """One row per group and price: the fitted probability, its distance from the price and
    the bootstrap interval. The last rows are late minus early."""
    prices = np.asarray(prices, dtype=float)
    rows = []
    for r in coef.itertuples(index=False):
        lo, hi, used = _interval(_boot_fitted(boot, r.grouping, r.group, prices))
        for j, price in enumerate(prices):
            fitted = float(fitted_probability(r.a, r.b, price))
            rows.append({"grouping": r.grouping, "group": r.group, "n": r.n, "price": price,
                         "fitted_probability": fitted, "fitted_minus_price": fitted - price,
                         "boot_lo": lo[j], "boot_hi": hi[j], "B": int(used[j])})
    c = coef[coef["grouping"] == "season_half"].set_index("group")
    diff_boot = (_boot_fitted(boot, "season_half", "late", prices)
                 - _boot_fitted(boot, "season_half", "early", prices))
    lo, hi, used = _interval(diff_boot)
    for j, price in enumerate(prices):
        diff = float(fitted_probability(c.loc["late", "a"], c.loc["late", "b"], price)
                     - fitted_probability(c.loc["early", "a"], c.loc["early", "b"], price))
        rows.append({"grouping": "season_half", "group": "late minus early",
                     "n": int(c["n"].sum()), "price": price, "fitted_probability": diff,
                     "fitted_minus_price": np.nan, "boot_lo": lo[j], "boot_hi": hi[j],
                     "B": int(used[j])})
    return pd.DataFrame(rows)


def curve_table(coef: pd.DataFrame, boot: pd.DataFrame, prices=CURVE) -> pd.DataFrame:
    """The fitted probability of the two halves over a grid of prices, with pointwise
    bootstrap bands."""
    frames = []
    for r in coef[coef["grouping"] == "season_half"].itertuples(index=False):
        lo, hi, _ = _interval(_boot_fitted(boot, "season_half", r.group, prices))
        frames.append(pd.DataFrame({"group": r.group, "price": prices,
                                    "fitted_probability": fitted_probability(r.a, r.b, prices),
                                    "boot_lo": lo, "boot_hi": hi}))
    return pd.concat(frames, ignore_index=True)


def curve_figure(curve: pd.DataFrame, coef: pd.DataFrame, path: Path) -> plt.Figure:
    """Fitted home-win probability against price for the early and the late half."""
    apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    ax.plot([0, 1], [0, 1], color=COLORS["reference"], lw=1.2, ls=(0, (4, 3)), zorder=1,
            label="Fitted = price (calibrated)")
    counts = coef[coef["grouping"] == "season_half"].set_index("group")["n"]
    for group in HALVES:
        c = curve[curve["group"] == group]
        color = subgroups.GROUP_COLORS[group]
        ax.fill_between(c["price"], c["boot_lo"], c["boot_hi"], color=color, alpha=0.16, lw=0,
                        zorder=2)
        ax.plot(c["price"], c["fitted_probability"], color=color, lw=2, zorder=3,
                label=f"{subgroups.GROUP_LABELS[group]} ({counts[group]:,} games)")
    for price in PRICES:
        ax.axvline(price, color=COLORS["grid"], lw=1.0, zorder=0)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_xlabel("Kalshi price of the home team at tipoff")
    ax.set_ylabel("Fitted home-win probability")
    ax.set_title("Fitted win probability against price, early and late 2025-26", loc="left")
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.text(0.98, 0.04, "Bands: pointwise 95% bootstrap intervals\n"
                        "Vertical lines: prices 0.6, 0.7 and 0.8",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=9,
            color=COLORS["text_secondary"])
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    return fig
