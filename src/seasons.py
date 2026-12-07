"""Season settings and file names for the data pipeline.

The pipeline scripts (nba_schedule.py, match_games.py, pull_kalshi.py, build_snapshots.py,
quality_report.py) take --season. Everything that differs between seasons is here, so no
script is copied per season.

2025-26 is the default and keeps the file names it had before a second season existed
(game_map.csv, snapshots.csv, ...). Other seasons carry the season in the file name
(game_map_2026_27.csv, snapshots_2026_27.csv, ...).

A season has two phases (plan section 11.5). "regular" is the regular season and the
default. "postseason" is the play-in and the playoffs: the scripts take --season-phase
postseason, and its files are a separate dataset whose names end in the season and
"_postseason" (game_map_2025_26_postseason.csv, ...). The raw NBA schedule and the Kalshi
market list hold both phases and are shared.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROCESSED = REPO_ROOT / "data" / "processed"
RAW = REPO_ROOT / "data" / "raw"
SERIES = "KXNBAGAME"
DEFAULT_SEASON = "2025-26"
DEFAULT_PHASE = "regular"
# phase -> NBA game ID prefixes (002 regular season, 004 playoffs, 005 play-in)
PHASES = {"regular": ("002",), "postseason": ("004", "005")}


@dataclass(frozen=True)
class Season:
    label: str                       # NBA season label, e.g. "2025-26"
    kalshi_start: date               # Kalshi events dated from here on belong to the season
    kalshi_end: date | None          # last Kalshi event date; None = last game date in the
                                     # NBA games file (a season still being played)
    regular_start: date | None       # first and last regular-season date and first playoff
    regular_end: date | None         # date, for the labels in the match report; None = taken
    playoffs_start: date | None      # from the NBA games file
    expected_games: int | None       # 1230 for a complete season, None while in progress
    source: str                      # Kalshi endpoints holding the data: "historical" or "live"
    legacy_names: bool = False       # True: file names without the season
    expiration_offset_days: int = 14  # Kalshi sets a market's latest expiration this many
                                      # days after the listed tipoff (14 in 2025-26)
    phase: str = DEFAULT_PHASE        # "regular" or "postseason" (play-in and playoffs)

    @property
    def suffix(self) -> str:
        return self.label.replace("-", "_")

    @property
    def regular(self) -> bool:
        return self.phase == DEFAULT_PHASE

    @property
    def game_id_prefixes(self) -> tuple[str, ...]:
        return PHASES[self.phase]

    @property
    def phase_text(self) -> str:
        """The phase as the reports name it."""
        return "regular season" if self.regular else "play-in and playoffs"

    @property
    def kalshi_first_date(self) -> date:
        """First Kalshi event date of the phase: the season's start, or for the postseason
        the day after the regular season ends."""
        return self.kalshi_start if self.regular else self.regular_end + timedelta(days=1)

    @property
    def complete(self) -> bool:
        return self.expected_games is not None

    def _processed(self, stem: str, ext: str) -> Path:
        if not self.regular:
            return PROCESSED / f"{stem}_{self.suffix}_{self.phase}.{ext}"
        name = f"{stem}.{ext}" if self.legacy_names else f"{stem}_{self.suffix}.{ext}"
        return PROCESSED / name

    @property
    def nba_games_path(self) -> Path:
        tail = "" if self.regular else f"_{self.phase}"
        return PROCESSED / f"nba_games_{self.suffix}{tail}.csv"

    @property
    def nba_raw_path(self) -> Path:
        return RAW / f"nba_schedule_{self.suffix}.json"

    @property
    def game_map_path(self) -> Path:
        return self._processed("game_map", "csv")

    @property
    def snapshots_path(self) -> Path:
        return self._processed("snapshots", "csv")

    @property
    def match_report_path(self) -> Path:
        return self._processed("match_report", "md")

    @property
    def quality_report_path(self) -> Path:
        return self._processed("quality_report", "md")

    @property
    def markets_cache_path(self) -> Path:
        stem = f"kalshi_markets_{SERIES}"
        return RAW / (f"{stem}.json" if self.legacy_names else f"{stem}_{self.suffix}.json")


SEASONS = {
    "2025-26": Season(
        label="2025-26", kalshi_start=date(2025, 10, 1), kalshi_end=date(2026, 6, 30),
        regular_start=date(2025, 10, 21), regular_end=date(2026, 4, 12),
        playoffs_start=date(2026, 4, 18), expected_games=1230, source="historical",
        legacy_names=True),
    # In progress when it was added (plan section 10.6). The games file holds the final
    # games up to the cutoff date given to nba_schedule.py, and that date ends the season
    # for every later step.
    "2026-27": Season(
        label="2026-27", kalshi_start=date(2026, 10, 1), kalshi_end=None,
        regular_start=None, regular_end=None, playoffs_start=None, expected_games=None,
        source="live", expiration_offset_days=2),
}


def get_season(label: str = DEFAULT_SEASON, phase: str = DEFAULT_PHASE) -> Season:
    if label not in SEASONS:
        raise SystemExit(f"Unknown season {label!r}. Known: {', '.join(SEASONS)}")
    if phase not in PHASES:
        raise SystemExit(f"Unknown season phase {phase!r}. Known: {', '.join(PHASES)}")
    season = SEASONS[label]
    if phase == DEFAULT_PHASE:
        return season
    if not season.complete:
        raise SystemExit(f"The {phase} of {label} needs a complete season.")
    return replace(season, phase=phase)


def add_season_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--season", default=DEFAULT_SEASON, choices=sorted(SEASONS),
                        help=f"NBA season (default {DEFAULT_SEASON})")
    parser.add_argument("--season-phase", default=DEFAULT_PHASE, choices=sorted(PHASES),
                        help="regular season (default), or postseason: play-in and playoffs")


def season_from_args(args: argparse.Namespace) -> Season:
    return get_season(args.season, args.season_phase)
