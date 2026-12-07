"""Stage 11: the Kalshi price against a second forecast of the same games
(ANALYSIS_PLAN.md section 11.1, used by parts A, G and F).

The second forecast q is a public statistics model, a sportsbook line or the Polymarket
price. On the games that have both:

  Brier scores    of Kalshi, of q and of a constant forecast, and Brier(Kalshi) - Brier(q)
                  with the paired block bootstrap by date
  encompassing    logit P(home_win = 1) = a + b * logit(p_kalshi) + k * logit(q),
                  standard errors clustered by home team. The test is k = 0: given the
                  Kalshi price, q carries no further information
  reverse         the same fit read from the other side (b = 0: given q, the Kalshi price
                  adds nothing), and the two one-forecast fits with their log-likelihoods
  calibration     of q itself: a, b and the LR test of a = 0 and b = 1 (parts G and F)

One block bootstrap serves all of it: each replicate draws the dates once, scores both
forecasts on the same games and refits the models.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy import stats

import all_tests
import stats_tools
from stats_tools import B, SEED, Z, bootstrap_p_value, fit_logit, logit, lr_test

KALSHI = "p_home"
STAGE = "stage11"
# term, null value, what the test says
TERMS = (("intercept_a", 0.0), ("kalshi_b", 1.0), ("second_k", 0.0))


# ---------------------------------------------------------------- sample

def usable(p) -> pd.Series:
    """True where a price exists and lies strictly between 0 and 1."""
    p = pd.Series(p, dtype=float)
    return p.notna() & (p > 0) & (p < 1)


def both_prices(d: pd.DataFrame, q_col: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(games with a usable Kalshi price and a usable q, counts of what was dropped)."""
    ok_kalshi, ok_q = usable(d[KALSHI]), usable(d[q_col])
    keep = d[ok_kalshi & ok_q].sort_values("game_id", ignore_index=True)
    counts = pd.DataFrame([
        ("games", len(d)),
        ("Kalshi price missing or not strictly between 0 and 1 (dropped)", int((~ok_kalshi).sum())),
        (f"{q_col} missing or not strictly between 0 and 1 (dropped)",
         int((ok_kalshi & ~ok_q).sum())),
        ("games with both prices", len(keep)),
        ("game dates with both prices", keep["game_date"].nunique()),
    ], columns=["group", "count"])
    return keep, counts


# ---------------------------------------------------------------- fits

def fit_encompassing(d: pd.DataFrame, q_col: str, clustered: bool = True):
    """Logit of home_win on [1, logit(p_kalshi), logit(q)]."""
    groups = d["home_team"] if clustered else None
    return fit_logit(d[KALSHI], d["home_win"], groups=groups, extra=logit(d[q_col]))


def encompassing_table(fit, n_clusters: int) -> pd.DataFrame:
    """a, b and k with clustered SEs, 95% intervals and Wald tests of a = 0, b = 1 and
    k = 0. The last row is the reverse reading: the same b tested against 0."""
    rows = []
    position = {"intercept_a": 0, "kalshi_b": 1, "second_k": 2, "kalshi_b_against_0": 1}
    for term, null in (*TERMS, ("kalshi_b_against_0", 0.0)):
        est, se = float(fit.params[position[term]]), float(fit.bse[position[term]])
        z = (est - null) / se
        rows.append({"term": term, "estimate": est, "se_cluster": se, "ci_lo": est - Z * se,
                     "ci_hi": est + Z * se, "null_value": null, "z": z,
                     "p_value": 2 * stats.norm.sf(abs(z)), "n": int(fit.nobs),
                     "n_clusters": n_clusters})
    return pd.DataFrame(rows)


def single_fits(d: pd.DataFrame, q_col: str, q_name: str) -> pd.DataFrame:
    """The two one-forecast fits and the fit with both, with their log-likelihoods, so the
    gain from adding each forecast to the other can be read off."""
    y, groups = d["home_win"], d["home_team"]
    fits = (("Kalshi only", fit_logit(d[KALSHI], y, groups=groups), ("kalshi_b",)),
            (f"{q_name} only", fit_logit(d[q_col], y, groups=groups), ("second_k",)),
            ("both", fit_encompassing(d, q_col), ("kalshi_b", "second_k")))
    rows = []
    for name, fit, slopes in fits:
        row = {"model": name, "n": int(fit.nobs), "intercept_a": float(fit.params[0]),
               "a_se_cluster": float(fit.bse[0]), "kalshi_b": np.nan, "b_se_cluster": np.nan,
               "second_k": np.nan, "k_se_cluster": np.nan, "loglik": float(fit.llf)}
        for i, slope in enumerate(slopes, start=1):
            row[slope] = float(fit.params[i])
            row["b_se_cluster" if slope == "kalshi_b" else "k_se_cluster"] = float(fit.bse[i])
        rows.append(row)
    out = pd.DataFrame(rows)
    out["loglik_gain_to_both"] = out["loglik"].iloc[-1] - out["loglik"]
    return out


# ---------------------------------------------------------------- Brier and calibration

def brier_score(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def brier_table(d: pd.DataFrame, q_col: str, q_name: str) -> pd.DataFrame:
    """Brier score of Kalshi, of q and of the constant baseline on the same games."""
    y = d["home_win"].to_numpy(float)
    ybar = y.mean()
    base = float(ybar * (1 - ybar))
    rows = []
    for name, p in (("Kalshi", d[KALSHI]), (q_name, d[q_col])):
        bs = brier_score(p, y)
        rows.append({"forecast": name, "n": len(d), "home_win_rate": ybar, "brier": bs,
                     "brier_baseline": base, "brier_diff": bs - base,
                     "brier_skill": 1 - bs / base})
    rows.append({"forecast": "constant", "n": len(d), "home_win_rate": ybar, "brier": base,
                 "brier_baseline": base, "brier_diff": 0.0, "brier_skill": 0.0})
    return pd.DataFrame(rows)


def calibration_table(d: pd.DataFrame, q_col: str) -> tuple[pd.DataFrame, dict]:
    """(a and b of q with clustered Wald tests, the LR test of a = 0 and b = 1)."""
    from calibration import logistic_table
    fit = fit_logit(d[q_col], d["home_win"], groups=d["home_team"])
    return logistic_table(fit, d["home_team"].nunique()), lr_test(d[q_col], d["home_win"])


# ---------------------------------------------------------------- bootstrap

def _coefficients(p, q, y, with_calibration: bool) -> dict:
    """a, b, k of the encompassing fit (and a, b of q alone). Missing when a fit fails."""
    names = ["intercept_a", "kalshi_b", "second_k"]
    rec = dict.fromkeys(names, np.nan)
    if with_calibration:
        rec |= {"calibration_a": np.nan, "calibration_b": np.nan}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")          # separation or no convergence: no fit
            fit = fit_logit(p, y, extra=logit(q))
            if np.all(np.isfinite(fit.params)):
                rec |= dict(zip(names, fit.params))
            if with_calibration:
                cal = fit_logit(q, y)
                rec |= {"calibration_a": cal.params[0], "calibration_b": cal.params[1]}
    except Exception:  # noqa: BLE001 - a replicate without a fit is counted, not fatal
        pass
    return rec


def statistics(p, q, y, with_calibration: bool = False) -> dict:
    """Everything one replicate computes."""
    bs_p, bs_q = brier_score(p, y), brier_score(q, y)
    return {"brier_kalshi": bs_p, "brier_second": bs_q, "brier_diff": bs_p - bs_q,
            **_coefficients(p, q, y, with_calibration)}


def bootstrap(d: pd.DataFrame, q_col: str, with_calibration: bool = False, n_boot: int = B,
              seed: int = SEED) -> pd.DataFrame:
    """Paired block bootstrap by game date. The forecasts are fixed; the models are refitted."""
    p, q, y = (d[c].to_numpy(dtype=float) for c in (KALSHI, q_col, "home_win"))
    return stats_tools.block_bootstrap(
        d["game_date"], lambda idx: statistics(p[idx], q[idx], y[idx], with_calibration),
        n_boot=n_boot, seed=seed)


# ---------------------------------------------------------------- one forecast, start to end

def analyze(d: pd.DataFrame, q_col: str, q_name: str, part: str, prefix: str,
            with_calibration: bool = False, n_boot: int = B, seed: int = SEED) -> dict:
    """Every table of one comparison, and its tests in the common layout.

    d has one row per game with game_id, game_date, home_team, home_win, p_home and q_col,
    all prices usable (see both_prices). `prefix` starts the test ids: <prefix>_k is the
    primary test.
    """
    n_clusters = d["home_team"].nunique()
    fit = fit_encompassing(d, q_col)
    p, q, y = (d[c].to_numpy(dtype=float) for c in (KALSHI, q_col, "home_win"))
    point = statistics(p, q, y, with_calibration)
    boot = bootstrap(d, q_col, with_calibration, n_boot=n_boot, seed=seed)
    summary = stats_tools.percentile_summary(boot, point, d["game_date"].nunique())
    ci = summary.set_index("statistic")

    table = encompassing_table(fit, n_clusters)
    key = table["term"].replace({"kalshi_b_against_0": "kalshi_b"})
    table["boot_lo"] = [ci.loc[t, "boot_lo"] for t in key]
    table["boot_hi"] = [ci.loc[t, "boot_hi"] for t in key]

    brier = brier_table(d, q_col, q_name)
    diff = pd.DataFrame([{
        "difference": f"Kalshi minus {q_name}", "n": len(d),
        "brier_kalshi": point["brier_kalshi"], "brier_second": point["brier_second"],
        "brier_diff": point["brier_diff"], "boot_lo": ci.loc["brier_diff", "boot_lo"],
        "boot_hi": ci.loc["brier_diff", "boot_hi"],
        "p_bootstrap": bootstrap_p_value(boot["brier_diff"])}])
    out = {"encompassing": table, "single_fits": single_fits(d, q_col, q_name),
           "brier": brier, "brier_diff": diff, "bootstrap": summary, "boot": boot,
           "logit_correlation": float(np.corrcoef(logit(p), logit(q))[0, 1])}

    rows = _encompassing_rows(table, part, prefix, q_name)
    rows.append(all_tests.bootstrap_row(
        part, f"{prefix}_brier_diff", f"Brier score of Kalshi minus {q_name}, same games",
        "the two Brier scores are equal", len(d), point["brier_diff"], boot["brier_diff"],
        unit="games"))
    if with_calibration:
        logistic, lr = calibration_table(d, q_col)
        logistic["boot_lo"] = [ci.loc[f"calibration_{t[-1]}", "boot_lo"] for t in logistic["term"]]
        logistic["boot_hi"] = [ci.loc[f"calibration_{t[-1]}", "boot_hi"] for t in logistic["term"]]
        out["calibration"] = logistic
        out["calibration_lr"] = pd.DataFrame([lr])
        rows += _calibration_rows(logistic, lr, part, prefix, q_name)
    out["tests"] = all_tests.table(rows)
    return out


def _encompassing_rows(table: pd.DataFrame, part: str, prefix: str, q_name: str) -> list[dict]:
    text = {"intercept_a": ("a", "a = 0", "a"),
            "kalshi_b": ("b", "b = 1", "b, the coefficient on the Kalshi price"),
            "second_k": ("k", "k = 0", f"k, the coefficient on {q_name}"),
            "kalshi_b_against_0": ("b_against_0", "b = 0",
                                   f"reverse reading, the Kalshi price adds nothing to {q_name}")}
    rows = []
    for r in table.itertuples(index=False):
        short, null_text, what = text[r.term]
        rows.append(all_tests.wald_row(
            part, f"{prefix}_{short}", f"encompassing model, Kalshi and {q_name}: {what}",
            null_text, r.n, r.estimate, r.se_cluster, r.p_value, null_value=r.null_value,
            boot=(r.boot_lo, r.boot_hi)))
    return rows


def _calibration_rows(logistic: pd.DataFrame, lr: dict, part: str, prefix: str,
                      q_name: str) -> list[dict]:
    n = int(logistic["n"].iloc[0])
    rows = [all_tests.joint_row(
        part, f"{prefix}_calibration_lr", f"calibration of {q_name}: LR test of a = 0 and b = 1",
        "a = 0 and b = 1", n, lr["lr_stat"], 2, lr["p_value"], "LR", "LR chi2")]
    for r in logistic.itertuples(index=False):
        short = "a" if r.term == "intercept_a" else "b"
        rows.append(all_tests.wald_row(
            part, f"{prefix}_calibration_{short}", f"calibration of {q_name}: {short}",
            f"{short} = {r.null_value:g}", r.n, r.estimate, r.se_cluster, r.p_value,
            null_value=r.null_value, boot=(r.boot_lo, r.boot_hi)))
    return rows
