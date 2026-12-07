"""Stage 11 part A machinery on hand-made and synthetic schedules (no real results)."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

import model_benchmark as mb

D0 = date(2025, 10, 21)


def tiny() -> pd.DataFrame:
    """Four games on three dates. AAA wins by 10, then loses by 4 on the same day BBB plays
    again, so same-day results must not enter that day's features."""
    rows = [("g1", 0, "AAA", "BBB", 110, 100),      # AAA +10, BBB -10
            ("g2", 1, "CCC", "AAA", 104, 100),      # CCC +4,  AAA -4
            ("g3", 1, "BBB", "DDD", 90, 99),        # BBB -9,  DDD +9
            ("g4", 2, "AAA", "BBB", 101, 100)]
    return pd.DataFrame([{"game_id": g, "game_date": D0 + timedelta(days=k), "home_team": h,
                          "away_team": a, "home_score": hs, "away_score": as_,
                          "home_win": int(hs > as_)} for g, k, h, a, hs, as_ in rows])


def test_feature_uses_only_games_of_earlier_dates():
    f = mb.add_feature(tiny()).set_index("game_id")
    # day 0: nobody has played
    assert f.loc["g1", ["home_games_before", "away_games_before"]].tolist() == [0, 0]
    assert np.isnan(f.loc["g1", "x"])
    # day 1: AAA and BBB have one game each; CCC and DDD none, so x does not exist
    assert f.loc["g2", "away_avg_diff"] == 10.0 and np.isnan(f.loc["g2", "home_avg_diff"])
    assert f.loc["g3", "home_avg_diff"] == -10.0 and np.isnan(f.loc["g3", "x"])
    # day 2: AAA (+10 - 4) / 2 = 3, BBB (-10 - 9) / 2 = -9.5
    assert f.loc["g4", ["home_games_before", "away_games_before"]].tolist() == [2, 2]
    assert f.loc["g4", "home_avg_diff"] == pytest.approx(3.0)
    assert f.loc["g4", "away_avg_diff"] == pytest.approx(-9.5)
    assert f.loc["g4", "x"] == pytest.approx(12.5)


def test_same_day_games_do_not_count_whatever_the_row_order():
    g = tiny()
    a = mb.add_feature(g).set_index("game_id")["x"]
    b = mb.add_feature(g.iloc[::-1]).set_index("game_id")["x"]
    pd.testing.assert_series_equal(a.sort_index(), b.sort_index())


def season(n_teams: int = 8, n_days: int = 60, seed: int = 2) -> pd.DataFrame:
    """A synthetic season: each day the teams are paired at random, and the stronger team
    tends to win by more."""
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(n_teams)]
    strength = dict(zip(teams, rng.normal(0, 5, n_teams)))
    rows, k = [], 0
    for day in range(n_days):
        order = rng.permutation(teams)
        for j in range(0, n_teams, 2):
            home, away = order[j], order[j + 1]
            margin = int(round(strength[home] - strength[away] + 3 + rng.normal(0, 10)))
            margin = margin if margin != 0 else 1
            rows.append({"game_id": f"{k:010d}", "game_date": D0 + timedelta(days=day),
                         "home_team": home, "away_team": away, "home_score": 100 + margin,
                         "away_score": 100, "home_win": int(margin > 0)})
            k += 1
    return pd.DataFrame(rows)


def test_forecasts_exist_exactly_for_games_where_both_teams_have_ten_earlier_games():
    f = mb.expanding_forecasts(mb.add_feature(season()))
    eligible = (f["home_games_before"] >= 10) & (f["away_games_before"] >= 10)
    assert eligible.sum() > 0
    assert f.loc[eligible, "p_model"].notna().all() and f.loc[~eligible, "p_model"].isna().all()
    assert f.loc[eligible, "p_model"].between(0, 1, inclusive="neither").all()
    # one team plays once a day, so the first forecasts are on day 10
    assert f.loc[eligible, "game_date"].min() == D0 + timedelta(days=10)
    # every game of one date shares one model, fitted on all earlier games with a feature
    day = f[f["game_date"] == D0 + timedelta(days=30)]
    assert day["alpha"].nunique() == 1 and day["beta"].nunique() == 1
    earlier = f[(f["game_date"] < D0 + timedelta(days=30)) & f["x"].notna()]
    assert (day["n_train"] == len(earlier)).all()
    fit = mb.fit_model(earlier["x"], earlier["home_win"])
    assert day["alpha"].iloc[0] == pytest.approx(fit.params[0])
    assert day["beta"].iloc[0] == pytest.approx(fit.params[1])
    want = 1 / (1 + np.exp(-(fit.params[0] + fit.params[1] * day["x"])))
    assert day["p_model"].tolist() == pytest.approx(want.tolist())


def test_a_forecast_does_not_change_when_later_or_same_day_results_change():
    g = season()
    base = mb.expanding_forecasts(mb.add_feature(g)).set_index("game_id")
    cut = D0 + timedelta(days=40)
    changed = g.copy()
    later = changed["game_date"] >= cut                # flip every result from the cut on
    changed.loc[later, ["home_score", "away_score"]] = changed.loc[
        later, ["away_score", "home_score"]].to_numpy()
    changed.loc[later, "home_win"] = 1 - changed.loc[later, "home_win"]
    new = mb.expanding_forecasts(mb.add_feature(changed)).set_index("game_id")
    upto = base.index[base["game_date"] <= cut]        # includes the games of the cut date
    pd.testing.assert_series_equal(base.loc[upto, "p_model"], new.loc[upto, "p_model"])
    after = base.index[base["game_date"] > cut + timedelta(days=3)]
    assert not np.allclose(base.loc[after, "p_model"], new.loc[after, "p_model"])


def test_build_sample_keeps_eligible_main_sample_games_and_counts_each_step():
    games = mb.expanding_forecasts(mb.add_feature(season()))
    at0 = pd.DataFrame({"game_id": games["game_id"].iloc[1:], "p_home": 0.6})   # one game out
    out = mb.build_sample(games, at0)
    c = out["counts"].set_index("group")["count"]
    assert c["regular-season games in the NBA file"] == len(games)
    assert c["main-sample games"] == len(games) - 1
    eligible = games["p_model"].notna() & games["game_id"].isin(at0["game_id"])
    assert c["eligible games (evaluated)"] == eligible.sum() == len(out["sample"])
    assert c["main-sample games in which a team has fewer than 10 earlier games "
             "(not eligible)"] == len(games) - 1 - eligible.sum()
    assert c["training games behind the first forecast"] == out["sample"]["n_train"].min()
    assert out["sample"]["p_home"].eq(0.6).all()
    assert out["last_fit"]["n_train"] == out["sample"]["n_train"].max()
    assert len(out["fits"]) == out["sample"]["game_date"].nunique()
