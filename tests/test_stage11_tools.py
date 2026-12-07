"""Stage 11 shared tools on synthetic data (no real results): the Stage 11 Holm family,
the encompassing model, the alternative price tables and the fitted probabilities."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

import all_tests
import encompassing as enc
import robustness as rob
import subgroups
from stats_tools import fit_logit, holm, logit

TEAMS = [f"T{i:02d}" for i in range(30)]


def games(n: int = 600, seed: int = 11, signal_in_q: float = 0.0) -> pd.DataFrame:
    """Synthetic games. The outcome follows the Kalshi price, plus `signal_in_q` times a
    piece of information that only the second forecast q has."""
    rng = np.random.default_rng(seed)
    base = rng.normal(0.2, 0.9, n)
    extra = rng.normal(0, 0.6, n)
    truth = base + signal_in_q * extra
    start = date(2025, 10, 21)
    return pd.DataFrame({
        "game_id": [f"{i:010d}" for i in range(n)],
        "game_date": [start + timedelta(days=i // 6) for i in range(n)],
        "home_team": [TEAMS[i % 30] for i in range(n)],
        "away_team": [TEAMS[(i * 7 + 3) % 30] for i in range(n)],
        "home_win": (rng.uniform(size=n) < 1 / (1 + np.exp(-truth))).astype(int),
        "p_home": 1 / (1 + np.exp(-base)),
        "q": 1 / (1 + np.exp(-(base + extra))),
    })


# ---------------------------------------------------------------- the Stage 11 family

def test_stage11_family_and_roles():
    assert all_tests.STAGE11_PRIMARY == ("last_price_lr", "model_k", "playoff_lr", "book_k",
                                         "poly_k")
    assert all_tests.stage11_family() == all_tests.STAGE11_PRIMARY
    assert all_tests.stage11_family(("polymarket",)) == ("last_price_lr", "model_k",
                                                         "playoff_lr", "book_k")
    assert all_tests.stage11_family(("sportsbook", "polymarket")) == (
        "last_price_lr", "model_k", "playoff_lr")
    with pytest.raises(ValueError, match="cannot be stopped"):
        all_tests.stage11_family(("playoffs",))
    assert all_tests.part_path("playoffs", "stage11").name == "stage11_tests_playoffs.csv"
    assert all_tests.part_path("replication").name == "stage10_tests_replication.csv"
    row = all_tests.wald_row("model_benchmark", "model_k", "d", "k = 0", 100, 0.2, 0.1, 0.04)
    assert row["role"] == "primary"
    assert all_tests.wald_row("x", "model_a", "d", "a = 0", 100, 0.2, 0.1, 0.04)[
        "role"] == "secondary"
    # no Stage 10 test changed its role
    assert not set(all_tests.PRIMARY) & set(all_tests.STAGE11_PRIMARY)


def test_stage11_combine_adjusts_over_the_tests_that_ran():
    p = dict(zip(all_tests.STAGE11_PRIMARY, [0.03, 0.2, 0.004, 0.5, 0.011]))
    rows = [all_tests.wald_row("x", t, t, "null", 100, 0.5, 0.1, p[t])
            for t in all_tests.STAGE11_PRIMARY]
    rows.append(all_tests.wald_row("x", "model_a", "d", "null", 100, 0.5, 0.1, 0.0001))
    extra = all_tests.mark_exploratory(all_tests.table(
        [all_tests.wald_row("injury_drift", "drift", "d", "null", 50, 0.1, 0.1, 0.3)]))
    full = all_tests.combine([all_tests.table(rows), extra], family=all_tests.stage11_family())
    primary = full[full["role"] == "primary"].set_index("test_id")
    assert primary["p_holm"].to_dict() == pytest.approx(
        dict(zip(all_tests.STAGE11_PRIMARY, holm(list(p.values())))))
    assert (primary["holm_family_size"] == 5).all()
    assert full.loc[full["role"] != "primary", "p_holm"].isna().all()
    # F stopped: the family is the other four, and a table that still has poly_k is refused
    four = all_tests.stage11_family(("polymarket",))
    kept = all_tests.table([r for r in rows if r["test_id"] != "poly_k"])
    shrunk = all_tests.combine([kept], family=four)
    assert (shrunk.loc[shrunk["role"] == "primary", "holm_family_size"] == 4).all()
    assert shrunk.set_index("test_id").loc["playoff_lr", "p_holm"] == pytest.approx(4 * 0.004)
    with pytest.raises(ValueError, match="unexpected"):
        all_tests.combine([all_tests.table(rows)], family=four)


# ---------------------------------------------------------------- encompassing

def test_both_prices_drops_and_counts_unusable_prices():
    d = games(12)
    d.loc[0, "q"] = np.nan
    d.loc[1, "q"] = 1.0
    d.loc[2, "p_home"] = 0.0
    d.loc[3, "p_home"] = np.nan
    kept, counts = enc.both_prices(d, "q")
    assert len(kept) == 8
    assert counts["count"].tolist() == [12, 2, 2, 8, kept["game_date"].nunique()]


def test_encompassing_fit_matches_statsmodels_and_the_reverse_row_tests_b_against_0():
    d = games()
    fit = enc.fit_encompassing(d, "q")
    X = np.column_stack([np.ones(len(d)), logit(d["p_home"]), logit(d["q"])])
    ref = sm.Logit(d["home_win"].to_numpy(float), X).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(d["home_team"])[0]})
    assert fit.params == pytest.approx(ref.params)
    assert fit.bse == pytest.approx(ref.bse)
    t = enc.encompassing_table(fit, 30).set_index("term")
    assert t.loc["second_k", "z"] == pytest.approx(ref.params[2] / ref.bse[2])
    assert t.loc["kalshi_b", "z"] == pytest.approx((ref.params[1] - 1) / ref.bse[1])
    assert t.loc["kalshi_b_against_0", "z"] == pytest.approx(ref.params[1] / ref.bse[1])
    assert t.loc["kalshi_b_against_0", "estimate"] == t.loc["kalshi_b", "estimate"]


def test_encompassing_finds_information_only_when_it_is_there():
    none = enc.analyze(games(1500, signal_in_q=0.0), "q", "second", "x", "model", n_boot=40)
    some = enc.analyze(games(1500, signal_in_q=1.0), "q", "second", "x", "model", n_boot=40)
    k_none = none["encompassing"].set_index("term").loc["second_k"]
    k_some = some["encompassing"].set_index("term").loc["second_k"]
    assert abs(k_none["z"]) < 2.5
    assert k_some["z"] > 5 and k_some["estimate"] == pytest.approx(1.0, abs=0.25)
    # q holds the full signal there, so the Kalshi price adds nothing to it
    assert abs(some["encompassing"].set_index("term").loc["kalshi_b_against_0", "z"]) < 2.5
    assert some["brier_diff"]["brier_diff"].iloc[0] > 0          # Kalshi is the worse forecast


def test_analyze_tables_and_tests_layout():
    d = games(400)
    out = enc.analyze(d, "q", "the book", "sportsbook", "book", with_calibration=True, n_boot=30)
    tests = out["tests"]
    assert list(tests.columns) == all_tests.COLUMNS
    assert tests["test_id"].tolist() == [
        "book_a", "book_b", "book_k", "book_b_against_0", "book_brier_diff",
        "book_calibration_lr", "book_calibration_a", "book_calibration_b"]
    assert tests.set_index("test_id")["role"].to_dict()["book_k"] == "primary"
    assert (tests["role"] == "primary").sum() == 1
    # Brier rows: both forecasts on the same games, and the difference is Kalshi minus q
    b = out["brier"].set_index("forecast")
    diff = out["brier_diff"].iloc[0]
    assert diff["brier_diff"] == pytest.approx(b.loc["Kalshi", "brier"] - b.loc["the book", "brier"])
    assert b.loc["Kalshi", "brier"] == pytest.approx(np.mean((d["p_home"] - d["home_win"]) ** 2))
    assert b.loc["constant", "brier"] == pytest.approx(d["home_win"].mean()
                                                       * (1 - d["home_win"].mean()))
    # single fits: the fit with both can only raise the log-likelihood
    s = out["single_fits"].set_index("model")
    assert (s["loglik_gain_to_both"] >= -1e-9).all()
    assert s.loc["both", "loglik_gain_to_both"] == 0
    assert np.isnan(s.loc["Kalshi only", "second_k"]) and np.isnan(s.loc["the book only", "kalshi_b"])
    # calibration of q is the plain recalibration fit of q
    ref = fit_logit(d["q"], d["home_win"], groups=d["home_team"])
    assert out["calibration"]["estimate"].tolist() == pytest.approx(list(ref.params))


def test_bootstrap_is_paired_and_reproducible():
    d = games(300)
    one = enc.bootstrap(d, "q", n_boot=25, seed=4981)
    two = enc.bootstrap(d, "q", n_boot=25, seed=4981)
    pd.testing.assert_frame_equal(one, two)
    assert (one["brier_diff"] == one["brier_kalshi"] - one["brier_second"]).all()
    same = enc.bootstrap(d.assign(q=d["p_home"] * 0.999), "q", n_boot=10)
    assert same["brier_diff"].abs().max() < 1e-3


# ---------------------------------------------------------------- part C

def price_frame(n: int = 300) -> pd.DataFrame:
    d = games(n)
    rng = np.random.default_rng(3)
    d["p_home_mid"] = d["p_home"]
    d["p_home_last"] = (d["p_home"] + rng.normal(0, 0.01, n)).clip(0.02, 0.98)
    d["p_home_vwap_10m"] = (d["p_home"] + rng.normal(0, 0.01, n)).clip(0.02, 0.98)
    d.loc[:9, "p_home_vwap_10m"] = np.nan
    return d


def test_price_counts_and_differences():
    d = price_frame()
    counts = rob.price_counts(d).set_index("price")
    assert counts["games_used"].to_dict() == {"midpoint": 300, "last trade": 300,
                                              "10-minute VWAP": 290}
    assert counts.loc["10-minute VWAP", "missing"] == 10
    diff = rob.price_differences(d).set_index("price")
    assert diff.loc["10-minute VWAP", "n"] == 290
    want = (d["p_home_last"] - d["p_home_mid"]).abs()
    assert diff.loc["last trade", "mean_abs_diff"] == pytest.approx(want.mean())
    assert diff.loc["last trade", "max_abs_diff"] == pytest.approx(want.max())


def test_calibrate_matches_the_stage8_functions_for_any_column():
    d = price_frame()
    run = rob.calibrate(d, "p_home_last", n_boot=20)
    fit = fit_logit(d["p_home_last"], d["home_win"], groups=d["home_team"])
    assert run["logistic"]["estimate"].tolist() == pytest.approx(list(fit.params))
    assert run["logistic"]["se_cluster"].tolist() == pytest.approx(list(fit.bse))
    assert run["brier"]["brier"] == pytest.approx(np.mean((d["p_home_last"] - d["home_win"]) ** 2))
    assert run["n"] == 300 and len(run["boot"]) == 20
    assert rob.calibrate(d, "p_home_vwap_10m", n_boot=5)["n"] == 290


def test_alternative_price_tables_add_the_midpoint_on_the_same_games_only_when_games_drop():
    tables = rob.alternative_price_tables(price_frame(), n_boot=20)
    rows = list(zip(tables["brier"]["price"], tables["brier"]["sample"], tables["brier"]["n"]))
    assert rows == [("midpoint", "main sample (Stage 8)", 300),
                    ("last trade", "games with a last trade price", 300),
                    ("10-minute VWAP", "games with a 10-minute VWAP price", 290),
                    ("midpoint", "games with a 10-minute VWAP price", 290)]
    tests = tables["tests"].set_index("test_id")
    assert tests.loc["last_price_lr", "role"] == "primary"
    assert tests.loc["vwap_price_lr", "role"] == "secondary"
    assert (tests["role"] == "primary").sum() == 1
    assert tests.loc["vwap_price_lr", "n"] == 290


# ---------------------------------------------------------------- part D

def season_frame(n: int = 900) -> pd.DataFrame:
    d = games(n, seed=5)
    d["game_date"] = [date(2025, 10, 21) + timedelta(days=i // 5) for i in range(n)]
    d["season_half"] = subgroups.season_half_group(d["game_date"])
    return d


def test_fitted_probability_is_the_price_when_calibrated():
    assert rob.fitted_probability(0.0, 1.0, [0.6, 0.7]) == pytest.approx([0.6, 0.7])
    # a slope above 1 pushes a favorite's fitted probability above its price
    assert rob.fitted_probability(0.0, 1.3, 0.7) > 0.7
    assert rob.fitted_probability(0.0, 0.7, 0.7) < 0.7


def test_group_coefficients_equal_separate_fits_per_group():
    d = season_frame()
    coef = rob.group_coefficients(d)
    for g in ("early", "late"):
        x = d[d["season_half"] == g]
        a, b = fit_logit(x["p_home"], x["home_win"]).params
        row = coef[(coef["grouping"] == "season_half") & (coef["group"] == g)].iloc[0]
        assert (row["a"], row["b"]) == pytest.approx((a, b), abs=1e-6)
        assert row["n"] == len(x)
    months = coef[coef["grouping"] == "month"]
    assert months["n"].sum() == len(d)
    assert months["group"].tolist() == sorted(set(subgroups.month_group(d["game_date"])))


def test_fitted_table_rows_intervals_and_the_half_difference():
    d = season_frame()
    coef = rob.group_coefficients(d)
    boot = rob.bootstrap_coefficients(d, n_boot=40)
    table = rob.fitted_table(coef, boot)
    assert len(table) == 3 * len(coef) + 3
    rows = table[table["group"] != "late minus early"]
    assert ((rows["boot_lo"] <= rows["fitted_probability"] + 0.05)
            & (rows["fitted_probability"] - 0.05 <= rows["boot_hi"])).all()
    assert rows["fitted_minus_price"].tolist() == pytest.approx(
        (rows["fitted_probability"] - rows["price"]).tolist())
    halves = table[table["grouping"] == "season_half"].set_index(["group", "price"])
    for price in rob.PRICES:
        assert halves.loc[("late minus early", price), "fitted_probability"] == pytest.approx(
            halves.loc[("late", price), "fitted_probability"]
            - halves.loc[("early", price), "fitted_probability"])
    assert (table["B"] <= 40).all() and (table["B"] > 30).all()
    curve = rob.curve_table(coef, boot)
    assert set(curve["group"]) == {"early", "late"}
    assert curve["price"].min() == pytest.approx(0.05) and curve["price"].max() == pytest.approx(0.95)
