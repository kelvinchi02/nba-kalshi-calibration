"""Stage 11 part F: the Kalshi price against the Polymarket price (ANALYSIS_PLAN.md 11.8).

Library for src/pull_polymarket.py (which builds the data) and notebooks/15_polymarket.ipynb.
This module holds everything that does not touch the network:

  team names        Polymarket's outcome names (team nicknames) to NBA tricodes
  market list       the game-winner (moneyline) market of each listed NBA event
  matching          markets to NBA games by US Eastern date and both teams
  prices            every trade in terms of the home team outcome; the last trade strictly
                    before the official tipoff, its age, and the 10-minute VWAP
  gap               the summary of p_kalshi - p_poly
"""
from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from csv_io import read_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
PROCESSED = REPO_ROOT / "data" / "processed"
PRICES_PATH = PROCESSED / "polymarket_prices_2025_26.csv"
UNMATCHED_PATH = PROCESSED / "polymarket_unmatched_markets_2025_26.csv"
SNAP_PATH = PROCESSED / "snapshots.csv"
RESULTS_DIR = REPO_ROOT / "results"
PART = "polymarket"
STAGE = "stage11"
PREFIX = "poly"
EASTERN = ZoneInfo("America/New_York")
MONEYLINE = "moneyline"            # Gamma's sportsMarketType of the game-winner market
MAX_AGE_S = 60 * 60                # plan 11.8: the last trade is at most 60 minutes old
VWAP_WINDOW_S = 10 * 60            # the backup price uses [tipoff - 10 min, tipoff)
MIN_COVERAGE = 0.5                 # below this share of the main sample, F stops
GAP_CUTS = (0.02, 0.05)
# why a listed market is not used
TWO_MARKETS = "two markets for one regular-season game"
NO_GAME = "no regular-season game on that date for the two teams"
UNNAMED = "an outcome is not an NBA team"
NO_START = "the market has no game start time"

# Polymarket outcome name -> NBA tricode. Explicit, and checked against every market read.
POLY_TEAMS = {
    "Hawks": "ATL", "Nets": "BKN", "Celtics": "BOS", "Hornets": "CHA", "Bulls": "CHI",
    "Cavaliers": "CLE", "Mavericks": "DAL", "Nuggets": "DEN", "Pistons": "DET",
    "Warriors": "GSW", "Rockets": "HOU", "Pacers": "IND", "Clippers": "LAC", "Lakers": "LAL",
    "Grizzlies": "MEM", "Heat": "MIA", "Bucks": "MIL", "Timberwolves": "MIN",
    "Pelicans": "NOP", "Knicks": "NYK", "Thunder": "OKC", "Magic": "ORL", "76ers": "PHI",
    "Suns": "PHX", "Trail Blazers": "POR", "Kings": "SAC", "Spurs": "SAS", "Raptors": "TOR",
    "Jazz": "UTA", "Wizards": "WAS",
}
MARKET_COLUMNS = ["poly_event_id", "poly_slug", "poly_title", "condition_id", "outcome_0",
                  "outcome_1", "team_0", "team_1", "poly_start_utc", "poly_date",
                  "poly_volume", "poly_closed"]


# ---------------------------------------------------------------- market list

def _as_list(value) -> list:
    """Gamma sends `outcomes` as a JSON string; accept a list too."""
    if isinstance(value, str):
        return json.loads(value)
    return list(value or [])


def event_markets(event: dict) -> list[dict]:
    """The game-winner markets of one Gamma event, one record each (normally exactly one).

    poly_date is the US Eastern date of the market's game start time. team_0 and team_1 are
    the NBA tricodes of the two outcomes, or None for a name that is not an NBA team.
    """
    rows = []
    for m in event.get("markets") or []:
        if m.get("sportsMarketType") != MONEYLINE:
            continue
        outcomes = _as_list(m.get("outcomes"))
        if len(outcomes) != 2:
            continue
        start = pd.to_datetime(m.get("gameStartTime"), utc=True, errors="coerce")
        rows.append({
            "poly_event_id": str(event.get("id")), "poly_slug": event.get("slug"),
            "poly_title": event.get("title"), "condition_id": m.get("conditionId"),
            "outcome_0": outcomes[0], "outcome_1": outcomes[1],
            "team_0": POLY_TEAMS.get(outcomes[0]), "team_1": POLY_TEAMS.get(outcomes[1]),
            "poly_start_utc": start,
            "poly_date": None if pd.isna(start) else start.tz_convert(EASTERN).strftime("%Y-%m-%d"),
            "poly_volume": pd.to_numeric(m.get("volume"), errors="coerce"),
            "poly_closed": bool(m.get("closed")),
        })
    return rows


def markets_table(events: list[dict]) -> pd.DataFrame:
    rows = [row for event in events for row in event_markets(event)]
    out = pd.DataFrame(rows, columns=MARKET_COLUMNS)
    out["poly_start_utc"] = pd.to_datetime(out["poly_start_utc"], utc=True)
    return out


# ---------------------------------------------------------------- matching

def _pair(a, b) -> str:
    return "|".join(sorted([str(a), str(b)]))


def match_markets(games: pd.DataFrame, markets: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(games with their Polymarket market where exactly one matches, markets left over).

    The key is the US Eastern date and the two teams. The order of the two outcomes is not
    part of the key: which outcome is the home team comes from the NBA game. `home_index`
    is the position (0 or 1) of the home team among the market's outcomes.

    A game with more than one market on its key gets none of them: nothing in the listing
    says which one is the game's market, so none is chosen. `poly_markets` counts the
    markets on the game's key. The markets left over carry a `reason`.
    """
    mk = markets.copy()
    named = mk["team_0"].notna() & mk["team_1"].notna() & mk["poly_date"].notna()
    mk["key"] = [f"{d}|{_pair(a, b)}" if ok else None
                 for d, a, b, ok in zip(mk["poly_date"], mk["team_0"], mk["team_1"], named)]
    per_key = mk.loc[named, "key"].value_counts()
    single = mk[named & mk["key"].map(per_key).eq(1)]
    g = games.copy()
    g["key"] = [f"{d}|{_pair(a, h)}" for d, a, h in zip(g["game_date"], g["away_team"], g["home_team"])]
    out = g.merge(single[["key"] + MARKET_COLUMNS], on="key", how="left", validate="one_to_one")
    out["poly_markets"] = out["key"].map(per_key).fillna(0).astype(int)
    out["home_index"] = np.where(out["team_0"] == out["home_team"], 0.0,
                                 np.where(out["team_1"] == out["home_team"], 1.0, np.nan))
    out["home_outcome"] = np.where(out["home_index"] == 0, out["outcome_0"],
                                   np.where(out["home_index"] == 1, out["outcome_1"], None))
    left = mk[~mk["condition_id"].isin(out["condition_id"].dropna())].copy()
    game_keys = set(g["key"])
    is_team = left["team_0"].notna() & left["team_1"].notna()
    left["reason"] = np.where(~is_team, UNNAMED,
                              np.where(left["poly_date"].isna(), NO_START,
                                       np.where(left["key"].isin(game_keys), TWO_MARKETS, NO_GAME)))
    return out.drop(columns="key"), left.drop(columns="key").reset_index(drop=True)


# ---------------------------------------------------------------- prices

def home_prices(trades: pd.DataFrame, home_index: int) -> pd.Series:
    """Each trade's price in terms of the home team outcome: a trade of the away outcome at
    price x counts as a home price of 1 - x."""
    price = trades["price"].astype(float)
    return price.where(trades["outcome_index"].astype(int) == int(home_index), 1 - price)


def pregame_prices(trades: pd.DataFrame, home_index: int, tipoff_s: int) -> dict:
    """The Polymarket prices of one game from its trades.

    trades     timestamp (epoch seconds), outcome_index, price, size; in the order the
               endpoint returns them, newest first. Trades at or after tipoff are ignored.
    Returns    p_poly_last          home price of the last trade strictly before tipoff
               last_trade_ts        its time, last_trade_age_min its age at tipoff
               usable               the last trade is at most 60 minutes before tipoff
               n_trades_60m         trades in [tipoff - 60 min, tipoff)
               n_trades_10m, size_10m, p_poly_vwap_10m
                                    count, size and size-weighted home price of the trades
                                    in [tipoff - 10 min, tipoff)
    Two trades in the same second keep the endpoint's order: the first listed is the later.
    """
    out = {"p_poly_last": np.nan, "last_trade_ts": np.nan, "last_trade_age_min": np.nan,
           "usable": False, "n_trades_60m": 0, "n_trades_10m": 0, "size_10m": 0.0,
           "p_poly_vwap_10m": np.nan}
    if trades is None or len(trades) == 0:
        return out
    t = trades.reset_index(drop=True)
    ts = t["timestamp"].astype("int64")
    before = t[ts < tipoff_s]
    if before.empty:
        return out
    ts = before["timestamp"].astype("int64")
    price = home_prices(before, home_index)
    # newest first in the feed: idxmax takes the first listed of the trades in the last second
    last = ts.idxmax()
    age_s = int(tipoff_s - ts.loc[last])
    out |= {"p_poly_last": float(price.loc[last]), "last_trade_ts": int(ts.loc[last]),
            "last_trade_age_min": age_s / 60, "usable": age_s <= MAX_AGE_S,
            "n_trades_60m": int((ts >= tipoff_s - MAX_AGE_S).sum())}
    window = ts >= tipoff_s - VWAP_WINDOW_S
    size = before.loc[window, "size"].astype(float)
    if window.any() and size.sum() > 0:
        out |= {"n_trades_10m": int(window.sum()), "size_10m": float(size.sum()),
                "p_poly_vwap_10m": float((price[window] * size).sum() / size.sum())}
    return out


# ---------------------------------------------------------------- sample

def load() -> dict:
    """Everything notebook 15 needs: the main-sample games at tipoff joined to the
    Polymarket prices, with the coverage tables."""
    sn = read_csv(SNAP_PATH)
    at0 = sn.loc[(sn["horizon_h"] == 0) & sn["main_sample"],
                 ["game_id", "game_date", "home_team", "away_team", "home_win", "p_home",
                  "p_home_last"]]
    prices = read_csv(PRICES_PATH)
    unmatched = read_csv(UNMATCHED_PATH) if UNMATCHED_PATH.exists() else pd.DataFrame()
    return build_sample(at0, prices, unmatched)


def build_sample(at0: pd.DataFrame, prices: pd.DataFrame, unmatched: pd.DataFrame) -> dict:
    """p_poly is the last trade's home price where that trade is usable, else missing.
    p_poly_vwap is the backup price."""
    keep = ["game_id", "poly_event_id", "poly_slug", "condition_id", "home_outcome",
            "p_poly_last", "last_trade_age_min", "usable", "n_trades_60m", "n_trades_10m",
            "p_poly_vwap_10m"]
    d = at0.merge(prices[keep], on="game_id", how="left", validate="one_to_one")
    d["home_win"] = d["home_win"].astype(int)
    d["usable"] = d["usable"].astype("boolean").fillna(False).astype(bool)
    d["p_poly"] = d["p_poly_last"].where(d["usable"])
    d["p_poly_vwap"] = d["p_poly_vwap_10m"]
    d = d.sort_values("game_id", ignore_index=True)
    has_market, has_trade = d["condition_id"].notna(), d["p_poly_last"].notna()
    coverage = pd.DataFrame(
        [("regular-season games", len(prices)),
         ("of those, matched to a Polymarket game-winner market", int(prices["condition_id"].notna().sum())),
         ("of those, with two Polymarket markets, none used", int((prices["poly_markets"] > 1).sum())),
         ("listed Polymarket game-winner markets not used", len(unmatched)),
         ("main-sample games", len(d)),
         ("matched to a Polymarket game-winner market", int(has_market.sum())),
         ("with a trade before the official tipoff", int(has_trade.sum())),
         ("with a usable p_poly (last trade at most 60 minutes before tipoff)", int(d["usable"].sum())),
         ("with the backup price (a trade in the 10 minutes before tipoff)", int(d["p_poly_vwap"].notna().sum()))],
        columns=["group", "count"])
    coverage["share_of_main_sample"] = np.where(
        coverage.index >= 4, coverage["count"] / len(d), np.nan)
    month = pd.to_datetime(d["game_date"]).dt.strftime("%Y-%m")
    by_month = (pd.DataFrame({"month": month, "market": has_market, "usable": d["usable"]})
                .groupby("month").agg(games=("market", "size"), with_market=("market", "sum"),
                                      with_usable_price=("usable", "sum")).reset_index())
    by_month["share_usable"] = by_month["with_usable_price"] / by_month["games"]
    return {"sample": d, "coverage": coverage, "coverage_by_month": by_month,
            "age": age_table(d.loc[has_trade, "last_trade_age_min"]),
            "unmatched": unmatched, "enough": bool(d["usable"].mean() >= MIN_COVERAGE)}


def age_table(age_min: pd.Series) -> pd.DataFrame:
    """Distribution of the age of the last trade before tipoff, in minutes."""
    a = pd.Series(age_min, dtype=float).dropna()
    row = {"n": len(a), "mean_min": a.mean(), "median_min": a.median(),
           "p90_min": a.quantile(0.90), "p99_min": a.quantile(0.99), "max_min": a.max(),
           "share_within_1_min": (a <= 1).mean(), "share_within_10_min": (a <= 10).mean(),
           "share_within_60_min": (a <= MAX_AGE_S / 60).mean()}
    return pd.DataFrame([row])


# ---------------------------------------------------------------- gap

def gap_table(d: pd.DataFrame, pairs: dict[str, tuple[str, str]]) -> pd.DataFrame:
    """Summary of a price gap, one row per entry of `pairs`: label -> (kalshi column,
    polymarket column). The gap is the Kalshi price minus the Polymarket price, on the games
    where both exist."""
    rows = []
    for label, (k_col, p_col) in pairs.items():
        gap = (d[k_col] - d[p_col]).dropna()
        row = {"gap": label, "n": len(gap), "mean": gap.mean(), "sd": gap.std(ddof=1),
               "mean_abs": gap.abs().mean(), "p05": gap.quantile(0.05), "q1": gap.quantile(0.25),
               "median": gap.median(), "q3": gap.quantile(0.75), "p95": gap.quantile(0.95),
               "min": gap.min(), "max": gap.max(),
               "correlation": d[k_col].corr(d[p_col])}
        for cut in GAP_CUTS:
            row[f"share_abs_above_{cut:.2f}"] = (gap.abs() > cut).mean()
        rows.append(row)
    return pd.DataFrame(rows)


def gap_figure(d: pd.DataFrame, k_col: str, p_col: str, path: Path, title: str):
    """Histogram of the Kalshi price minus the Polymarket price, in probability points."""
    import matplotlib.pyplot as plt

    from plot_style import COLORS, apply_style

    apply_style()
    gap = 100 * (d[k_col] - d[p_col]).dropna()
    lim = max(5.0, float(np.ceil(gap.abs().quantile(0.995))))
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.hist(gap.clip(-lim, lim), bins=np.arange(-lim, lim + 0.5, 0.5), color=COLORS["series1"],
            edgecolor=COLORS["surface"], linewidth=0.5, zorder=2)
    ax.axvline(0, color=COLORS["reference"], lw=1.2, zorder=3, label="No gap")
    ax.axvline(gap.mean(), color=COLORS["series2"], lw=1.8, ls=(0, (4, 3)), zorder=4,
               label=f"Mean gap {gap.mean():+.2f} points")
    ax.set_xlabel("Kalshi price minus Polymarket price of the home team, probability points")
    ax.set_ylabel("Games")
    ax.set_title(title, loc="left")
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    outside = int((gap.abs() > lim).sum())
    note = f"{len(gap):,} games, bins of 0.5 points"
    if outside:
        note += f"\n{outside} games beyond ±{lim:.0f} points are drawn in the end bins"
    ax.text(0.98, 0.95, note, transform=ax.transAxes, ha="right", va="top", fontsize=9,
            color=COLORS["text_secondary"])
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    return fig
