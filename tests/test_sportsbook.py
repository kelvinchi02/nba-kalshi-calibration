"""Stage 11 part G machinery on hand-made ESPN records (no real data, no network)."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

import pull_espn_odds as espn
import sportsbook as sb


def entry(home_close="-230", away_close="+190", home_open="-180", away_open="+150",
          home_field=-230, away_field=190, provider=("100", "DraftKings")) -> dict:
    """A pickcenter entry shaped like ESPN's."""
    ml = {"home": {}, "away": {}}
    for side, close, opened in (("home", home_close, home_open), ("away", away_close, away_open)):
        if close is not None:
            ml[side]["close"] = {"odds": close}
        if opened is not None:
            ml[side]["open"] = {"odds": opened}
    return {"provider": {"id": provider[0], "name": provider[1]}, "moneyline": ml,
            "homeTeamOdds": {"moneyLine": home_field}, "awayTeamOdds": {"moneyLine": away_field}}


def test_team_table_covers_the_30_nba_teams_once():
    assert len(sb.ESPN_TEAMS) == 30 and len(set(sb.ESPN_TEAMS.values())) == 30
    assert (sb.ESPN_TEAMS["GS"], sb.ESPN_TEAMS["UTAH"], sb.ESPN_TEAMS["WSH"]) == ("GSW", "UTA", "WAS")


@pytest.mark.parametrize("value, want", [("-230", -230.0), ("+190", 190.0), (190, 190.0),
                                         ("EVEN", 100.0), (" even ", 100.0), ("-100", -100.0)])
def test_parse_american(value, want):
    assert sb.parse_american(value) == want


@pytest.mark.parametrize("value", [None, "OFF", "", "N/A", 0, 50, "-99", float("nan")])
def test_parse_american_rejects_what_is_not_a_line(value):
    assert np.isnan(sb.parse_american(value))


def test_implied_probability_and_margin_by_hand():
    assert sb.implied_probability([190, -230, 100, -100]) == pytest.approx(
        [100 / 290, 230 / 330, 0.5, 0.5])
    d = sb.add_prices(pd.DataFrame({"home_ml": [-230.0, -110.0], "away_ml": [190.0, -110.0]}))
    home, away = 230 / 330, 100 / 290
    assert d.loc[0, "margin"] == pytest.approx(home + away - 1)
    assert d.loc[0, "p_book"] == pytest.approx(home / (home + away))
    # a line of -110 on both sides: each side implies 0.5238, the margin is 4.76%
    assert d.loc[1, "p_book"] == pytest.approx(0.5)
    assert d.loc[1, "margin"] == pytest.approx(2 * 110 / 210 - 1)
    missing = sb.add_prices(pd.DataFrame({"home_ml": [np.nan], "away_ml": [150.0]}))
    assert np.isnan(missing.loc[0, "p_book"])


def test_read_line_prefers_close_then_current_then_the_unlabeled_field():
    line = sb.read_line(entry())
    assert (line["home_ml"], line["away_ml"], line["label"]) == (-230.0, 190.0, "close")
    assert (line["home_ml_open"], line["away_ml_open"]) == (-180.0, 150.0)
    # no close: a current line is used if both sides have one
    e = entry(home_close=None, away_close=None)
    e["moneyline"]["home"]["current"] = {"odds": "-200"}
    e["moneyline"]["away"]["current"] = {"odds": "+170"}
    line = sb.read_line(e)
    assert (line["home_ml"], line["away_ml"], line["label"]) == (-200.0, 170.0, "current")
    # only one side closed: the close is not two-sided, so the unlabeled line is used
    line = sb.read_line(entry(away_close=None))
    assert (line["home_ml"], line["away_ml"], line["label"]) == (-230.0, 190.0, "unlabeled")


def test_read_line_never_uses_the_opener():
    e = entry(home_close=None, away_close=None, home_field=None, away_field=None)
    line = sb.read_line(e)
    assert np.isnan(line["home_ml"]) and np.isnan(line["away_ml"]) and line["label"] == ""
    assert line["home_ml_open"] == -180.0                     # recorded all the same
    assert sb.provider_lines(None) == [] and sb.provider_lines([]) == []
    rows = sb.provider_lines([entry(), entry(provider=("58", "ESPN BET"))])
    assert [r["provider_name"] for r in rows] == ["DraftKings", "ESPN BET"]


def test_provider_with_the_most_games_is_chosen_and_ties_go_to_the_lower_id():
    lines = pd.DataFrame({
        "game_id": ["g1", "g2", "g3", "g1", "g2", "g3"],
        "provider_id": ["100", "100", "100", "58", "58", "58"],
        "provider_name": ["DK"] * 3 + ["EB"] * 3,
        "home_ml": [-150.0, np.nan, -120.0, -140.0, -130.0, -110.0],
        "away_ml": [130.0, 110.0, 100.0, 120.0, 110.0, -110.0]})
    cov = sb.provider_coverage(lines, 4)
    assert cov["provider_id"].tolist() == ["58", "100"]
    assert cov["games_with_line"].tolist() == [3, 2]
    assert cov["share_of_main_sample"].tolist() == [0.75, 0.5]
    assert sb.choose_provider(cov) == "58"
    tie = sb.provider_coverage(lines[lines["game_id"] != "g2"], 4)
    assert sb.choose_provider(tie) == "100"
    with pytest.raises(ValueError):
        sb.choose_provider(sb.provider_coverage(lines.iloc[:0], 4))


def test_scoreboard_events_and_matching_by_date_and_teams():
    payload = {"events": [
        {"id": "1", "date": "2026-01-16T03:00Z", "season": {"type": 2}, "competitions": [{
            "competitors": [{"homeAway": "home", "team": {"abbreviation": "GS"}},
                            {"homeAway": "away", "team": {"abbreviation": "NY"}}],
            "status": {"type": {"name": "STATUS_FINAL"}}}]},
        {"id": "2", "date": "2026-01-16T00:30Z", "season": {"type": 2}, "competitions": [{
            "competitors": [{"homeAway": "home", "team": {"abbreviation": "MIA"}},
                            {"homeAway": "away", "team": {"abbreviation": "BOS"}}]}]},
        {"id": "3", "date": "2026-01-16T01:00Z", "season": {"type": 2}, "competitions": [{
            "competitors": [{"homeAway": "home", "team": {"abbreviation": "EAST"}},
                            {"homeAway": "away", "team": {"abbreviation": "WEST"}}]}]}]}
    ev = pd.DataFrame(espn.scoreboard_events(payload))
    assert ev["espn_event_id"].tolist() == ["1", "2", "3"]
    assert (ev.loc[0, "espn_home"], ev.loc[0, "espn_away"]) == ("GS", "NY")
    ev["game_date"] = date(2026, 1, 15)
    games = pd.DataFrame({"game_id": ["a", "b", "c"], "game_date": [date(2026, 1, 15)] * 3,
                          "away_team": ["NYK", "MIA", "LAL"], "home_team": ["GSW", "BOS", "CHA"]})
    matched, left = espn.match_events(games, ev)
    # a: matched. b: the teams are the other way round, so no match. c: no ESPN event.
    assert matched["espn_event_id"].tolist()[0] == "1"
    assert matched["espn_event_id"].isna().tolist() == [False, True, True]
    assert sorted(left["espn_event_id"]) == ["2", "3"]


def test_build_sample_counts_coverage_and_the_stopping_rule():
    at0 = pd.DataFrame({"game_id": ["g1", "g2", "g3", "g4"],
                        "game_date": [date(2025, 11, 1), date(2025, 11, 2), date(2025, 12, 1),
                                      date(2025, 12, 2)],
                        "home_team": ["A", "B", "C", "D"], "away_team": ["B", "C", "D", "A"],
                        "home_win": [1, 0, 1, 1], "p_home": [0.6, 0.4, 0.7, 0.55]})
    lines = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "espn_event_id": ["1", "2", "3"],
                          "provider_name": ["DK"] * 3, "label": ["close", "close", ""],
                          "home_ml": [-150.0, 120.0, np.nan], "away_ml": [130.0, -140.0, np.nan],
                          "home_ml_open": [-140.0, 110.0, np.nan],
                          "away_ml_open": [120.0, -130.0, np.nan]})
    out = sb.build_sample(at0, lines, pd.DataFrame())
    c = out["coverage"].set_index("group")["count"]
    assert c["main-sample games"] == 4 and c["matched to an ESPN event"] == 3
    assert c["with a usable two-sided moneyline from the chosen provider"] == 2
    assert c["of those, line labeled close"] == 2
    assert out["enough"] is True                                # 2 of 4 is exactly half
    assert out["margin"].loc[0, "n"] == 2
    assert out["coverage_by_month"]["with_line"].tolist() == [2, 0]
    d = out["sample"].set_index("game_id")
    assert d.loc["g1", "p_book"] == pytest.approx((150 / 250) / (150 / 250 + 100 / 230))
    assert np.isnan(d.loc["g4", "p_book"])
    fewer = sb.build_sample(at0, lines.iloc[:1], pd.DataFrame())
    assert fewer["enough"] is False
