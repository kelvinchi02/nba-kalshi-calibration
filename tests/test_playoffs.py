"""Stage 11 part B: the season phase of the pipeline and the playoff sample (synthetic
data, no real results)."""
import argparse
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

import match_games
import nba_schedule
import playoffs
import seasons


# ---------------------------------------------------------------- the phase parameter

def test_regular_phase_is_the_default_and_changes_no_file_name():
    assert seasons.get_season() is seasons.SEASONS["2025-26"]
    assert seasons.get_season("2025-26", "regular") is seasons.SEASONS["2025-26"]
    s = seasons.get_season()
    assert s.regular and s.game_id_prefixes == ("002",)
    assert s.kalshi_first_date == date(2025, 10, 1)
    assert s.phase_text == "regular season"


def test_postseason_files_are_a_separate_dataset():
    s = seasons.get_season("2025-26", "postseason")
    assert not s.regular and s.game_id_prefixes == ("004", "005")
    assert s.nba_games_path.name == "nba_games_2025_26_postseason.csv"
    assert s.game_map_path.name == "game_map_2025_26_postseason.csv"
    assert s.snapshots_path.name == "snapshots_2025_26_postseason.csv"
    assert s.match_report_path.name == "match_report_2025_26_postseason.md"
    # the raw schedule and the Kalshi market list hold both phases
    regular = seasons.get_season()
    assert s.nba_raw_path == regular.nba_raw_path
    assert s.markets_cache_path == regular.markets_cache_path
    assert s.kalshi_first_date == date(2026, 4, 13)          # the day after the regular season
    assert (s.source, s.expiration_offset_days) == (regular.source, regular.expiration_offset_days)


def test_postseason_needs_a_complete_season_and_a_known_phase():
    with pytest.raises(SystemExit, match="complete season"):
        seasons.get_season("2026-27", "postseason")
    with pytest.raises(SystemExit, match="Unknown season phase"):
        seasons.get_season("2025-26", "finals")


def test_the_scripts_take_the_phase_from_the_command_line():
    parser = argparse.ArgumentParser()
    seasons.add_season_argument(parser)
    assert seasons.season_from_args(parser.parse_args([])) is seasons.SEASONS["2025-26"]
    s = seasons.season_from_args(parser.parse_args(["--season-phase", "postseason"]))
    assert s.phase == "postseason" and s.label == "2025-26"


def schedule() -> pd.DataFrame:
    """A raw schedule with one game of each type the filter must tell apart."""
    rows = [("0022500001", "2025-10-21", "Final", 110, 100),
            ("0052500101", "2026-04-14", "Final", 101, 99),
            ("0042500101", "2026-04-18", "Final/OT", 120, 118),
            ("0042500107", "2026-05-03", "", 0, 0),           # "if necessary", never played
            ("0062500001", "2025-12-16", "Final", 100, 90)]
    return pd.DataFrame([{
        "gameId": g, "gameDateEst": d + "T00:00:00Z", "gameDateTimeUTC": d + "T23:30:00Z",
        "awayTeam_teamTricode": "AAA", "homeTeam_teamTricode": "BBB", "awayTeam_score": a,
        "homeTeam_score": h, "gameStatusText": s, "gameLabel": "", "gameSubtype": "",
        "arenaCity": "X"} for g, d, s, h, a in rows])


def test_build_games_selects_by_prefix_and_played_drops_games_never_played():
    regular = nba_schedule.build_regular_season(schedule())
    assert regular["game_id"].tolist() == ["0022500001"]
    post = nba_schedule.build_games(schedule(), ("004", "005"))
    assert post["game_id"].tolist() == ["0052500101", "0042500101", "0042500107"]
    final, not_final = nba_schedule.played(post)
    assert final["game_id"].tolist() == ["0052500101", "0042500101"]
    assert not_final["game_id"].tolist() == ["0042500107"]
    assert final["home_win"].tolist() == [1, 1]
    # the postseason check does not ask for 30 teams
    assert nba_schedule.check(final, None, all_teams=False) == []
    assert nba_schedule.check(final, None) == ["2 teams have played, expected 30"]


def test_postseason_match_report_lists_unplayed_events_instead_of_regular_season_text():
    nba = nba_schedule.played(nba_schedule.build_games(schedule(), ("004", "005")))[0]
    nba["game_date"] = pd.to_datetime(nba["game_date"]).dt.date

    def market(event, team, result):
        return {"ticker": f"{event}-{team}", "event_ticker": event, "yes_sub_title": team,
                "result": result, "latest_expiration_time": "2026-05-02T23:30:00Z",
                "open_time": "2026-04-10T00:00:00Z", "volume_fp": "10.00"}

    markets = []
    for event, home_result in (("KXNBAGAME-26APR18BOSNYK", "yes"), ("KXNBAGAME-26MAY03BOSNYK", "")):
        markets += [market(event, "NYK", home_result), market(event, "BOS", "")]
    s = seasons.get_season("2025-26", "postseason")
    ev = match_games.kalshi_events(markets, s.kalshi_first_date, s.kalshi_end)
    nba = nba.assign(away_team="BOS", home_team="NYK").iloc[[1]]      # the April 18 game
    game_map, ev = match_games.match(nba, ev)
    assert game_map["matched"].tolist() == [True]
    assert ev.set_index("event_ticker")["status"].to_dict() == {
        "KXNBAGAME-26APR18BOSNYK": "matched", "KXNBAGAME-26MAY03BOSNYK": "unmatched"}


# ---------------------------------------------------------------- the sample

def test_series_cluster_and_stage():
    assert playoffs.stage_of("0052500101") == "play-in"
    assert playoffs.stage_of("0042500101") == "playoff"
    with pytest.raises(ValueError):
        playoffs.stage_of("0022500001")
    # a series is the pair of teams, whichever is at home
    a = playoffs.series_cluster("0042500101", "BOS", "NYK")
    b = playoffs.series_cluster("0042500103", "NYK", "BOS")
    assert a == b == "series BOS-NYK"
    # each play-in game is its own cluster, even with the same teams
    c = playoffs.series_cluster("0052500101", "BOS", "NYK")
    d = playoffs.series_cluster("0052500111", "BOS", "NYK")
    assert c != d and c == "play-in 0052500101"
    assert playoffs.series_code("0042500231") == "23"


def snapshots(n_series: int = 6, games_per_series: int = 5, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for k in range(4):                                    # play-in games
        rows.append((f"00525001{k:02d}", date(2026, 4, 14) + timedelta(days=k // 2), "P0", f"Q{k}"))
    for s in range(n_series):
        for g in range(1, games_per_series + 1):
            home, away = (f"A{s}", f"B{s}") if g % 2 else (f"B{s}", f"A{s}")
            round_no, series_no = 1 + s // 8, s % 8          # 004YY00RSG
            rows.append((f"0042500{round_no}{series_no}{g}",
                         date(2026, 4, 18) + timedelta(days=2 * g), home, away))
    out = []
    for gid, day, home, away in rows:
        p = float(np.clip(rng.normal(0.6, 0.15), 0.05, 0.95))
        for h in (24, 0):
            out.append({"game_id": gid, "game_date": day,
                        "tipoff_utc": pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=23),
                        "home_team": home, "away_team": away, "horizon_h": h,
                        "main_sample": True, "p_home": p, "home_win": int(rng.uniform() < p),
                        "price_source": "mid", "max_spread": 0.01, "tipoff_moved": False})
    return pd.DataFrame(out)


def test_build_sample_one_row_per_game_with_series_clusters_and_bins():
    sn = snapshots()
    sn.loc[(sn["game_id"] == sn["game_id"].iloc[0]) & (sn["horizon_h"] == 0), "p_home"] = np.nan
    d, n_missing = playoffs.build_sample(sn)
    assert n_missing == 1 and len(d) == 4 + 30 - 1
    assert d["game_id"].is_unique
    assert d["cluster"].nunique() == 6 + 3                       # six series, three play-in games
    assert (d[d["stage"] == "playoff"].groupby("cluster").size() == 5).all()
    assert d["p_home"].is_monotonic_increasing
    assert sorted(d["bin"].unique()) == [0, 1, 2, 3, 4]
    playoffs.check_clusters(d)
    wrong = d.copy()
    wrong.loc[wrong["stage"] == "playoff", "cluster"] = "series X-Y"   # two series, one label
    with pytest.raises(ValueError, match="do not agree"):
        playoffs.check_clusters(wrong)


def test_calibration_tables_cluster_by_series_and_tests_layout():
    d, _ = playoffs.build_sample(snapshots(n_series=12, games_per_series=6))
    cal = playoffs.calibration_tables(d, n_boot=30)
    from stats_tools import fit_logit
    ref = fit_logit(d["p_home"], d["home_win"], groups=d["cluster"])
    assert cal["logistic"]["se_cluster"].tolist() == pytest.approx(list(ref.bse))
    assert (cal["logistic"]["n_clusters"] == d["cluster"].nunique()).all()
    by_home = fit_logit(d["p_home"], d["home_win"], groups=d["home_team"])
    assert list(ref.bse) != pytest.approx(list(by_home.bse))    # the clustering matters
    assert len(cal["bins"]) == 5 and cal["bins"]["n"].sum() == len(d)
    tests = playoffs.tests_table(cal)
    assert tests["test_id"].tolist() == ["playoff_lr", "playoff_a", "playoff_b",
                                         "playoff_brier_diff"]
    assert tests["role"].tolist() == ["primary", "secondary", "secondary", "secondary"]


def test_sample_counts_split_play_in_and_playoff():
    sn = snapshots()
    d, n_missing = playoffs.build_sample(sn)
    ids = sn["game_id"].drop_duplicates().tolist() + ["0042500117"]
    game_map = pd.DataFrame({"game_id": ids, "matched": [True] * 34 + [False],
                             "main_sample": [True] * 34 + [False],
                             "postponed_window": [False] * 35})
    c = playoffs.sample_counts(game_map, d, n_missing).set_index("group")["count"]
    assert c["NBA play-in games"] == 4 and c["NBA playoff games"] == 31
    assert c["games with no Kalshi event (not in the sample)"] == 1
    assert c["games in the analysis"] == 34
    assert c["of those, play-in games"] == 4 and c["of those, playoff games"] == 30
    assert c["clusters (playoff series, and each play-in game)"] == 10
