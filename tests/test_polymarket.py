"""Stage 11 part F machinery on hand-made Polymarket records (no real data, no network)."""
import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

import polymarket as pm
import pull_polymarket as pull


def event(event_id, slug, outcomes, start, market_type="moneyline", extra_markets=()) -> dict:
    """A Gamma event shaped like Polymarket's, with one game-winner market."""
    market = {"conditionId": f"0x{event_id}", "sportsMarketType": market_type,
              "outcomes": json.dumps(list(outcomes)), "gameStartTime": start,
              "volume": "1000.5", "closed": True}
    return {"id": event_id, "slug": slug, "title": " vs. ".join(outcomes),
            "markets": [market, *extra_markets]}


def games_frame(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["game_id", "game_date", "away_team", "home_team"])


def trades_frame(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["timestamp", "outcome_index", "price", "size"])


TIP = 1_000_000


# ---------------------------------------------------------------- names and market list

def test_team_table_covers_the_30_nba_teams_once():
    assert len(pm.POLY_TEAMS) == 30 and len(set(pm.POLY_TEAMS.values())) == 30
    assert (pm.POLY_TEAMS["76ers"], pm.POLY_TEAMS["Trail Blazers"]) == ("PHI", "POR")


def test_event_markets_keeps_only_the_game_winner_market():
    spread = {"conditionId": "0xspread", "sportsMarketType": "spreads",
              "outcomes": '["Suns", "Pistons"]', "gameStartTime": "2026-01-16 00:00:00+00"}
    e = event("7", "nba-phx-det-2026-01-15", ("Suns", "Pistons"), "2026-01-16 00:00:00+00",
              extra_markets=[spread])
    rows = pm.event_markets(e)
    assert len(rows) == 1
    assert rows[0]["condition_id"] == "0x7"
    assert (rows[0]["team_0"], rows[0]["team_1"]) == ("PHX", "DET")


def test_the_market_date_is_the_eastern_date_of_the_game_start():
    # 00:00 UTC on January 16 is 7 pm Eastern on January 15
    e = event("7", "nba-phx-det-2026-01-16", ("Suns", "Pistons"), "2026-01-16 00:00:00+00")
    assert pm.event_markets(e)[0]["poly_date"] == "2026-01-15"


def test_an_outcome_that_is_not_an_nba_team_has_no_tricode():
    e = event("9", "nba-world-stars", ("Team World", "Team USA Stars"), "2026-02-15 22:00:00+00")
    row = pm.event_markets(e)[0]
    assert row["team_0"] is None and row["team_1"] is None


def test_outcomes_are_read_from_a_json_string_or_a_list():
    e = event("7", "s", ("Suns", "Pistons"), "2026-01-16 00:00:00+00")
    e["markets"][0]["outcomes"] = ["Suns", "Pistons"]
    assert pm.event_markets(e)[0]["outcome_1"] == "Pistons"


# ---------------------------------------------------------------- matching

def test_match_by_date_and_teams_whatever_the_order_of_the_outcomes():
    games = games_frame([("001", date(2026, 1, 15), "PHX", "DET"),
                         ("002", date(2026, 1, 15), "MEM", "ORL")])
    markets = pm.markets_table([
        event("7", "a", ("Suns", "Pistons"), "2026-01-16 00:00:00+00"),
        event("8", "b", ("Magic", "Grizzlies"), "2026-01-15 19:00:00+00")])    # home listed first
    out, left = pm.match_markets(games, markets)
    out = out.set_index("game_id")
    assert out.loc["001", "condition_id"] == "0x7" and out.loc["001", "home_index"] == 1
    assert out.loc["001", "home_outcome"] == "Pistons"
    assert out.loc["002", "condition_id"] == "0x8" and out.loc["002", "home_index"] == 0
    assert out.loc["002", "home_outcome"] == "Magic"
    assert left.empty


def test_a_market_on_another_date_does_not_match():
    games = games_frame([("001", date(2026, 1, 15), "PHX", "DET")])
    markets = pm.markets_table([event("7", "a", ("Suns", "Pistons"), "2026-01-17 00:00:00+00")])
    out, left = pm.match_markets(games, markets)
    assert out["condition_id"].isna().all() and out["poly_markets"].tolist() == [0]
    assert left["reason"].tolist() == [pm.NO_GAME]


def test_a_game_with_two_markets_gets_neither():
    games = games_frame([("001", date(2026, 1, 15), "PHX", "DET"),
                         ("002", date(2026, 1, 15), "MEM", "ORL")])
    markets = pm.markets_table([
        event("7", "a", ("Suns", "Pistons"), "2026-01-16 00:00:00+00"),
        event("8", "a2", ("Suns", "Pistons"), "2026-01-16 00:00:00+00"),
        event("9", "b", ("Grizzlies", "Magic"), "2026-01-15 19:00:00+00")])
    out, left = pm.match_markets(games, markets)
    out = out.set_index("game_id")
    assert pd.isna(out.loc["001", "condition_id"]) and out.loc["001", "poly_markets"] == 2
    assert out.loc["002", "condition_id"] == "0x9" and out.loc["002", "poly_markets"] == 1
    assert sorted(left["condition_id"]) == ["0x7", "0x8"]
    assert set(left["reason"]) == {pm.TWO_MARKETS}


def test_markets_that_are_not_nba_teams_are_left_over_with_a_reason():
    games = games_frame([("001", date(2026, 1, 15), "PHX", "DET")])
    markets = pm.markets_table([
        event("7", "a", ("Suns", "Pistons"), "2026-01-16 00:00:00+00"),
        event("9", "allstar", ("Team World", "Team USA Stars"), "2026-01-16 00:00:00+00")])
    out, left = pm.match_markets(games, markets)
    assert out["condition_id"].tolist() == ["0x7"]
    assert left["reason"].tolist() == [pm.UNNAMED]


def test_a_market_without_a_start_time_is_left_over_with_its_own_reason():
    games = games_frame([("001", date(2026, 1, 15), "PHX", "DET")])
    markets = pm.markets_table([event("7", "a", ("Suns", "Pistons"), None)])
    out, left = pm.match_markets(games, markets)
    assert out["condition_id"].isna().all()
    assert left["reason"].tolist() == [pm.NO_START]


# ---------------------------------------------------------------- prices

def test_a_trade_of_the_away_outcome_counts_as_one_minus_its_price():
    t = trades_frame([(TIP - 5, 0, 0.30, 10), (TIP - 6, 1, 0.66, 10)])
    assert pm.home_prices(t, 1).tolist() == pytest.approx([0.70, 0.66])
    assert pm.home_prices(t, 0).tolist() == pytest.approx([0.30, 0.34])


def test_the_last_trade_is_strictly_before_tipoff():
    t = trades_frame([(TIP + 30, 1, 0.90, 5), (TIP, 1, 0.80, 5), (TIP - 1, 1, 0.66, 5),
                      (TIP - 90, 1, 0.60, 5)])
    out = pm.pregame_prices(t, 1, TIP)
    assert out["p_poly_last"] == pytest.approx(0.66)
    assert out["last_trade_ts"] == TIP - 1
    assert out["last_trade_age_min"] == pytest.approx(1 / 60)
    assert out["usable"] is True


def test_two_trades_in_the_last_second_keep_the_feed_order():
    # newest first: the first listed of the two is the later one
    t = trades_frame([(TIP - 1, 0, 0.30, 5), (TIP - 1, 1, 0.66, 5), (TIP - 2, 1, 0.50, 5)])
    assert pm.pregame_prices(t, 1, TIP)["p_poly_last"] == pytest.approx(0.70)


def test_a_last_trade_older_than_60_minutes_is_not_usable():
    exactly = pm.pregame_prices(trades_frame([(TIP - 3600, 1, 0.6, 5)]), 1, TIP)
    older = pm.pregame_prices(trades_frame([(TIP - 3601, 1, 0.6, 5)]), 1, TIP)
    assert exactly["usable"] is True and exactly["n_trades_60m"] == 1
    assert older["usable"] is False and older["n_trades_60m"] == 0
    assert older["p_poly_last"] == pytest.approx(0.6)          # recorded, with its age
    assert older["last_trade_age_min"] == pytest.approx(3601 / 60)


def test_vwap_is_size_weighted_over_the_ten_minutes_before_tipoff():
    t = trades_frame([(TIP - 10, 1, 0.70, 30),          # in
                      (TIP - 600, 0, 0.40, 10),         # in: the window's first second; home 0.60
                      (TIP - 601, 1, 0.10, 1000),       # out
                      (TIP, 1, 0.99, 1000)])            # out: not before tipoff
    out = pm.pregame_prices(t, 1, TIP)
    assert out["n_trades_10m"] == 2 and out["size_10m"] == pytest.approx(40)
    assert out["p_poly_vwap_10m"] == pytest.approx((0.70 * 30 + 0.60 * 10) / 40)


def test_no_trade_before_tipoff_gives_no_price():
    for t in (trades_frame([]), trades_frame([(TIP, 1, 0.5, 5), (TIP + 9, 1, 0.5, 5)]), None):
        out = pm.pregame_prices(t, 1, TIP)
        assert np.isnan(out["p_poly_last"]) and out["usable"] is False
        assert np.isnan(out["p_poly_vwap_10m"]) and out["n_trades_10m"] == 0


def test_a_last_trade_without_a_vwap_window():
    out = pm.pregame_prices(trades_frame([(TIP - 1200, 1, 0.6, 5)]), 1, TIP)
    assert out["usable"] is True and np.isnan(out["p_poly_vwap_10m"])


# ---------------------------------------------------------------- sample and gap

def sample_inputs():
    at0 = pd.DataFrame({
        "game_id": ["001", "002", "003", "004"],
        "game_date": [date(2026, 1, 15)] * 2 + [date(2026, 2, 3)] * 2,
        "home_team": ["DET", "ORL", "BOS", "LAL"], "away_team": ["PHX", "MEM", "NYK", "UTA"],
        "home_win": [1, 0, 1, 1], "p_home": [0.62, 0.40, 0.55, 0.80],
        "p_home_last": [0.63, 0.41, 0.55, 0.79]})
    prices = pd.DataFrame({
        "game_id": ["001", "002", "003", "004", "005"],
        "poly_markets": [1, 1, 2, 1, 1],
        "poly_event_id": ["7", "8", None, "10", "11"], "poly_slug": ["a", "b", None, "d", "e"],
        "condition_id": ["0x7", "0x8", None, "0x10", "0x11"],
        "home_outcome": ["Pistons", "Magic", None, "Lakers", "Heat"],
        "p_poly_last": [0.60, 0.43, np.nan, 0.75, 0.5],
        "last_trade_age_min": [0.1, 2.0, np.nan, 75.0, 1.0],
        "usable": pd.array([1, 1, pd.NA, 0, 1], dtype="Int64"),
        "n_trades_60m": [50, 40, np.nan, 0, 9], "n_trades_10m": [5, 0, np.nan, 0, 3],
        "p_poly_vwap_10m": [0.61, np.nan, np.nan, np.nan, 0.5]})
    unmatched = pd.DataFrame({"poly_slug": ["x", "y"], "reason": [pm.TWO_MARKETS] * 2})
    return at0, prices, unmatched


def test_build_sample_uses_the_last_trade_only_where_it_is_usable():
    out = pm.build_sample(*sample_inputs())
    d = out["sample"].set_index("game_id")
    assert d["p_poly"].round(2).tolist()[:2] == [0.60, 0.43]
    assert np.isnan(d.loc["003", "p_poly"]) and np.isnan(d.loc["004", "p_poly"])
    assert d["usable"].tolist() == [True, True, False, False]
    assert d.loc["001", "p_poly_vwap"] == pytest.approx(0.61)


def test_build_sample_coverage_counts_and_stop_rule():
    out = pm.build_sample(*sample_inputs())
    c = out["coverage"].set_index("group")["count"]
    assert c["regular-season games"] == 5
    assert c["of those, matched to a Polymarket game-winner market"] == 4
    assert c["of those, with two Polymarket markets, none used"] == 1
    assert c["listed Polymarket game-winner markets not used"] == 2
    assert c["main-sample games"] == 4
    assert c["matched to a Polymarket game-winner market"] == 3
    assert c["with a trade before the official tipoff"] == 3
    assert c["with a usable p_poly (last trade at most 60 minutes before tipoff)"] == 2
    assert c["with the backup price (a trade in the 10 minutes before tipoff)"] == 1
    assert out["enough"] is True                               # 2 of 4 is one half
    months = out["coverage_by_month"].set_index("month")
    assert months.loc["2026-01", "with_usable_price"] == 2
    assert months.loc["2026-02", "with_usable_price"] == 0


def test_build_sample_stops_below_one_half():
    at0, prices, unmatched = sample_inputs()
    prices.loc[prices["game_id"] == "002", "usable"] = 0
    assert pm.build_sample(at0, prices, unmatched)["enough"] is False


def test_age_table():
    out = pm.age_table(pd.Series([0.5, 1.0, 5.0, 61.0, np.nan])).iloc[0]
    assert out["n"] == 4
    assert out["share_within_1_min"] == pytest.approx(0.5)
    assert out["share_within_10_min"] == pytest.approx(0.75)
    assert out["share_within_60_min"] == pytest.approx(0.75)
    assert out["max_min"] == 61.0


def test_gap_table():
    d = pd.DataFrame({"k": [0.50, 0.60, 0.70, 0.80, np.nan],
                      "p": [0.50, 0.57, 0.76, 0.79, 0.5]})
    out = pm.gap_table(d, {"midpoint": ("k", "p")}).iloc[0]
    gap = np.array([0.0, 0.03, -0.06, 0.01])
    assert out["n"] == 4
    assert out["mean"] == pytest.approx(gap.mean())
    assert out["sd"] == pytest.approx(gap.std(ddof=1))
    assert out["mean_abs"] == pytest.approx(np.abs(gap).mean())
    assert out["median"] == pytest.approx(np.median(gap))
    assert out["share_abs_above_0.02"] == pytest.approx(0.5)
    assert out["share_abs_above_0.05"] == pytest.approx(0.25)


# ---------------------------------------------------------------- the walk through the trades

class FakeClient:
    """Serves pages of trades, newest first, like the v2 trades endpoint."""

    def __init__(self, timestamps, page=3):
        self.rows = [{"timestamp": t, "side": "BUY", "outcome": "Pistons", "outcome_index": 1,
                      "price": 0.6, "size": 1.0, "transaction_hash": f"0x{i}"}
                     for i, t in enumerate(timestamps)]
        self.page, self.calls = page, []

    def get(self, url, params):
        self.calls.append(dict(params))
        start = int(params.get("cursor") or 0)
        rows = self.rows[start:start + self.page]
        more = start + self.page < len(self.rows)
        return {"data": rows, "pagination": {"has_more": more,
                                             "next_cursor": str(start + self.page) if more else None}}


def test_walk_stops_at_the_page_that_reaches_one_hour_before_tipoff():
    stamps = [TIP + 50, TIP + 10, TIP,                 # page 1: all at or after tipoff
              TIP - 1, TIP - 100, TIP - 3000,          # page 2: inside the hour
              TIP - 3500, TIP - 3700, TIP - 9000,      # page 3: reaches past the hour
              TIP - 9500, TIP - 9600, TIP - 9700]      # page 4: never asked for
    client = FakeClient(stamps)
    rec = pull.walk_trades(client, "0xabc", TIP)
    assert rec["pages"] == 3 and len(client.calls) == 3 and rec["complete"] is True
    assert rec["trades_at_or_after_tipoff"] == 3
    assert [t["timestamp"] for t in rec["trades"]] == stamps[3:9]
    assert client.calls[0] == {"condition": "0xabc", "limit": pull.PAGE}
    assert client.calls[1]["cursor"] == "3"


def test_walk_ends_when_the_market_has_no_older_trades():
    client = FakeClient([TIP + 5, TIP - 10, TIP - 20, TIP - 30])
    rec = pull.walk_trades(client, "0xabc", TIP)
    assert rec["pages"] == 2 and rec["complete"] is True
    assert [t["timestamp"] for t in rec["trades"]] == [TIP - 10, TIP - 20, TIP - 30]


def test_walk_of_a_market_without_trades():
    rec = pull.walk_trades(FakeClient([]), "0xabc", TIP)
    assert rec["trades"] == [] and rec["complete"] is True and rec["oldest_ts_read"] is None


def test_trim_event_keeps_the_game_winner_market_only():
    e = event("7", "a", ("Suns", "Pistons"), "2026-01-16 00:00:00+00",
              extra_markets=[{"conditionId": "0xs", "sportsMarketType": "spreads"}])
    out = pull.trim_event(e)
    assert out["n_markets"] == 2 and [m["conditionId"] for m in out["markets"]] == ["0x7"]
    assert pm.event_markets(out)[0]["condition_id"] == "0x7"
