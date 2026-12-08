# nba-kalshi-calibration

Data pipeline for the STSCI 4981/5981 final project. The research question: are Kalshi NBA game prices before tipoff well calibrated, and are popular teams overpriced?

Stages 2 to 7 collect and clean the data, as scripts. The data used for analysis is frozen at git tag `data-v1`. The analysis runs in the notebooks in [notebooks/](notebooks/) and follows [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md), which is committed before any result is computed. Stage 8 covers the EDA and calibration at tipoff (horizon 0). Stage 9 covers the popularity bias test, the comparison of horizons and a trading strategy backtest. Two exploratory checks were added after the Stage 9 results were seen. They are labeled as exploratory in the plan and in the notebooks. Stage 10 adds four extensions: line movement, information arrival (with an injury report event study), subgroups, and a replication on the start of the 2026-27 season. The 2026-27 data is frozen at git tag `data-v2`. Two more exploratory checks were added after the Stage 10 results were seen (injury events by the player's previous status, and the calibration slope by month). Stage 11 was also added after the Stage 10 results were seen, with its plan committed before it was run. It holds benchmarks (a public statistics model, a sportsbook line, Polymarket), an out of sample check on the 2025-26 play-in and playoffs, and robustness checks. The postseason data is frozen at git tag `data-v3`.

## For a grader: where to start

**Start with the submission notebook, [NBA_Kalshi_Analysis.ipynb](NBA_Kalshi_Analysis.ipynb).** It is the code submitted with the final report, and it can be read from top to bottom without opening anything else. It holds:

- the data sources and how to obtain them, the data pipeline stage by stage with its cleaning decisions, and a data dictionary;
- the methods, as formulas with a short reason for each;
- every table and figure of the report, in the order of the report and under the report's own names ("Table 3", "Figure 2", "Appendix Figure B1");
- all the code of the analysis, copied from `src/` into its own cells, so it imports nothing from this repo.

[NBA_Kalshi_Analysis.html](NBA_Kalshi_Analysis.html) is the same notebook after a full run, as one HTML file. Download it and open it in a browser to read everything without Python.

The submission notebook reads the cleaned data in `data/processed/` and runs in about one minute with no network access. A flag at its top, `RUN_PIPELINE`, makes it download and rebuild the data first (about two hours). It is standalone: its first cell installs the packages it uses, the code of `src/` and of notebook 17 is copied into its cells, and it only needs the folders `data/processed/` and `results/` next to it. To run it and to make the HTML file again:

```bash
python scripts/run_notebooks.py NBA_Kalshi_Analysis
python -m jupyter nbconvert --to html NBA_Kalshi_Analysis.ipynb
```

The numbered notebooks below hold the same analysis in more detail, one question per notebook, in the order the work was done.

Nothing needs to be installed to read the work. Every notebook is committed with its tables and figures, and GitHub shows them.

### Reading the numbered notebooks in order

Open them in this order. Each one starts with its question and the plan section it follows, and each result is followed by a short explanation in plain words.

1. [notebooks/01_eda.ipynb](notebooks/01_eda.ipynb): what the data looks like. No outcomes are used.
2. [notebooks/02_calibration.ipynb](notebooks/02_calibration.ipynb): are prices at tipoff well calibrated? (Stage 8)
3. [notebooks/03_popularity.ipynb](notebooks/03_popularity.ipynb): are popular teams overpriced? (Stage 9)
4. [notebooks/04_horizons.ipynb](notebooks/04_horizons.ipynb): prices 24h, 6h and 1h before tipoff against the tipoff price. (Stage 9)
5. [notebooks/05_strategy.ipynb](notebooks/05_strategy.ipynb): a trading rule after fees. (Stage 9)
6. [notebooks/06_line_movement.ipynb](notebooks/06_line_movement.ipynb): does the price move before tipoff hold information the tipoff price missed? (Stage 10)
7. [notebooks/07_information_arrival.ipynb](notebooks/07_information_arrival.ipynb): when prices move, and the injury report event study. (Stage 10)
8. [notebooks/08_subgroups.ipynb](notebooks/08_subgroups.ipynb): calibration by trading volume, season half and rest. (Stage 10)
9. [notebooks/09_replication.ipynb](notebooks/09_replication.ipynb): the same checks on the start of the 2026-27 season. (Stage 10)
10. [notebooks/10_all_tests.ipynb](notebooks/10_all_tests.ipynb): every Stage 10 test in one table, with Holm adjusted p values. Start here for the Stage 10 summary.
11. [notebooks/11_robustness.ipynb](notebooks/11_robustness.ipynb): calibration with the last trade price and the 10-minute VWAP in place of the midpoint, and the seasonal effect in probability terms. (Stage 11)
12. [notebooks/12_model_benchmark.ipynb](notebooks/12_model_benchmark.ipynb): the Kalshi price against a forecast from public team statistics. (Stage 11)
13. [notebooks/13_playoffs.ipynb](notebooks/13_playoffs.ipynb): calibration in the 2025-26 play-in and playoffs. (Stage 11)
14. [notebooks/14_sportsbook.ipynb](notebooks/14_sportsbook.ipynb): the Kalshi price against a sportsbook closing line. (Stage 11)
15. [notebooks/15_polymarket.ipynb](notebooks/15_polymarket.ipynb): the Kalshi price against the Polymarket price. (Stage 11)
16. [notebooks/16_stage11_all_tests.ipynb](notebooks/16_stage11_all_tests.ipynb): every Stage 11 test in one table, with Holm adjusted p values. Start here for the Stage 11 summary.
17. [notebooks/17_report_figures.ipynb](notebooks/17_report_figures.ipynb): the eight figures of the final report, redrawn from the saved tables. No new analysis.

[ANALYSIS_PLAN.md](ANALYSIS_PLAN.md) is the plan the notebooks follow. Each stage's section was committed before its results were computed. Changes are listed at the end under "Deviations", and work added after results were seen is under the two "Exploratory" headings, under "Stage 11, added after Stage 10 results", and in clearly labeled sections at the end of notebooks 03, 05, 07 and 08.

### Running the notebooks yourself

The notebooks need only the files in `data/processed/`, which are in the repo. They need no network access, no API key and no raw data.

```bash
uv sync                                   # or: python -m venv .venv, then pip install -r requirements.txt
export PYTHONUTF8=1                       # PowerShell: $env:PYTHONUTF8 = "1"
python scripts/run_notebooks.py           # runs 01 to 17 in order, then the submission notebook, about three minutes
python -m pytest -q                       # the tests
```

Use the Python of the project's `.venv` for both commands. `run_notebooks.py` runs every notebook top to bottom in a fresh kernel, stops with an error if any cell fails, and saves each notebook with its outputs. The submission notebook at the repo root runs last, because it shows the figures of notebook 17. On unchanged data it reproduces the committed notebooks and the files in `results/` byte for byte.

To run one by hand instead, open it in Jupyter or VS Code, choose the project's `.venv` as the kernel, and run all cells from the top. Run them in number order: notebook 10 reads the test tables that notebooks 06 to 09 save, notebook 16 reads those of notebooks 07 and 11 to 15, and the other notebooks do not depend on each other.

### Where each figure in `results/` comes from

Every figure is written by one notebook cell and shown right below it. The table of that figure is saved next to it as a CSV with a matching name.

| Figure in `results/` | Notebook | Section in the notebook | What it shows |
|---|---|---|---|
| `eda_team_pregame_volume.png` | 01 | 1. Average pregame volume by team | Each team's average contracts traded before tipoff, ranked |
| `eda_price_path.png` | 01 | 2. Example price path | One game's two markets over the 30 hours before tipoff |
| `eda_price_distribution.png` | 01 | 3. Distribution of the tipoff price | Games per 0.05-wide bin of the home-win price |
| `calibration_plot.png` | 02 | Calibration plot | Observed home-win rate against price in 10 bins, 1,229 games |
| `popularity_scatter.png` | 03 | 2. How the two measures relate across teams | Team trading volume against metro population, 30 teams |
| `horizons_brier.png` | 04 | 3. Is the tipoff price more accurate? Paired bootstrap | Brier score at 24h, 6h, 1h and tipoff with bootstrap intervals |
| `horizons_calibration.png` | 04 | 4. Calibration curves | The four calibration curves on one plot |
| `line_movement_distribution.png` | 06 | 2. How large are the moves | Histogram of the price move from 24h before tipoff to tipoff |
| `line_movement_bins.png` | 06 | 6. Win rate against the tipoff price, by size of the move | Home-win rate minus tipoff price in 10 bins of the move |
| `arrival_by_minutes.png` | 07 | 1. Price changes per 5-minute step | Mean 5-minute price change by hours to tipoff |
| `arrival_by_clock.png` | 07 | 2. By clock time on the game day | Mean 5-minute price change by US Eastern clock time |
| `injury_event_path.png` | 07 | 6. The average price path around the release | A team's price around the report that rules a key player Out, 302 events |
| `subgroups_calibration_liquidity.png` | 08 | 3. Liquidity | Calibration by low, middle and high trading volume |
| `subgroups_calibration_season_half.png` | 08 | 4. Season half | Calibration in the early and the late half of the season |
| `subgroups_calibration_rest.png` | 08 | 5. Rest | Calibration with and without a team on a back to back |
| `exploratory_slope_by_month.png` | 08 | Exploratory: calibration slope by month | The calibration slope b by month (exploratory) |
| `replication_calibration_plot.png` | 09 | 2. Calibration at tipoff | Observed home-win rate against price in 5 bins, 248 games of 2026-27 |
| `seasonal_fitted_probability.png` | 11 | 4. Part D: the seasonal effect in probability terms | Fitted home-win probability against price, early and late half of 2025-26 |
| `playoffs_calibration_plot.png` | 13 | 2. Calibration at tipoff | Observed home-win rate against price in 5 bins, 87 postseason games |
| `polymarket_gap.png` | 15 | 4. The gap between the two prices | Histogram of the Kalshi price minus the Polymarket price at tipoff |

Notebooks 05, 10, 12, 14 and 16 produce tables only. The figure code is in `src/` (for example `src/calibration.py` and `src/subgroups.py`), and the notebooks call it. [Output files](#output-files) below lists every table.

### Versions

- `data-v1`: the 2025-26 data, frozen before any analysis.
- `data-v2`: the 2026-27 data, pulled once on November 23, 2026.
- `data-v3`: the 2025-26 play-in and playoff data, pulled once on December 7, 2026.
- `results-v1`: the commit with the final results of Stages 8 to 10. Stage 11 was added after it: its plan, data and results are in the commits that follow.

## Setup

With [uv](https://docs.astral.sh/uv/), which installs the exact versions in `uv.lock` (Python 3.12):

```bash
uv sync        # creates .venv from pyproject.toml and uv.lock
```

Without uv, with any Python 3.12 or later:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows path; .venv/bin/python elsewhere
```

`requirements.txt` lists the same packages as `pyproject.toml`, without pinned versions. A test checks that the two lists match. To add a package, run `uv add <name>` and add the same name to `requirements.txt`.

Set `PYTHONUTF8=1` in every shell that runs the pipeline. It makes Python use UTF-8 for console output and for any library that opens files without naming an encoding. Without it, Windows falls back to the system code page (for example GBK), which cannot encode characters such as "¢". The code already passes `encoding="utf-8"` on every file read and write.

```bash
export PYTHONUTF8=1          # bash / Git Bash
$env:PYTHONUTF8 = "1"        # PowerShell
```

### Secrets (optional)

```bash
cp .env.example .env
python scripts/check_secrets.py   # reports what is set, never prints values
```

An API key is not required. Every Kalshi endpoint used here is public: series, events, markets, `/historical/markets`, `/historical/trades` and `/historical/markets/{ticker}/candlesticks`, and for the 2026-27 season the live versions `/markets`, `/markets/trades` and `/series/{series}/markets/{ticker}/candlesticks`.

If you add a key, put the key ID in `.env` and the private key at `secrets/kalshi_private_key.pem`. Both are gitignored. `src/kalshi_client.py` signs requests only when both are present.

## Run order

Run each command from the repo root with the venv's Python and `PYTHONUTF8=1`. Stage 5 runs before Stage 4, because the pull windows are built from the official NBA tipoff, and that tipoff comes from the match.

| Order | Stage | Command | What it does |
|---|---|---|---|
| (optional) | 2 | `python scripts/probe_kalshi.py` | Feasibility probe: event counts, volume and 30h coverage for sample games. Writes `data/interim/probe_summary.json`. Not needed to rebuild. |
| 1 | 3 | `python src/nba_schedule.py` | Official 2025-26 schedule and results from stats.nba.com via `nba_api`. `--cached` rebuilds from the saved raw response without a request. |
| 2 | 5 | `python src/match_games.py` | Maps Kalshi events to NBA game IDs. Downloads the Kalshi market list once (`--refresh` re-downloads it). |
| 3 | 4 | `python src/pull_kalshi.py` | Two resumable phases per market: `window` (trades + 1-minute candles, tipoff minus 30h to tipoff) and `pregame` (trades from market open to the window start). Cached markets are skipped. `--phase window\|pregame` runs one phase. |
| 4 | 6 | `python src/build_snapshots.py` | Snapshot table at 24h, 6h, 1h and 0h before tipoff. |
| 5 | 7 | `python src/quality_report.py` | Data quality report. |
| 6 | 8 | `python src/export_price_path.py` | Saves one example game's 30-hour price path (quotes and volume per minute) to `data/processed/example_price_path.csv`. This is the last step that needs the raw cache. `--event <ticker>` exports a different game. |
| 7 | 9 | `python src/metro_population.py` | Metro area population per team, from the US Census Bureau (Vintage 2025) and Statistics Canada (Toronto). Writes `data/processed/team_metro_population.csv`. The two source files are downloaded once to `data/raw/population/`. `--refresh` downloads them again. |
| 8 | 10 | `python src/build_price_paths.py` | Every game's price path on a 5-minute grid over the 30 hours before tipoff. Writes `data/processed/price_paths.csv.gz`. Needs the raw cache. |
| 9 | 10 | `uv run --project envs/injuries python envs/injuries/fetch_injury_reports.py` | Downloads and parses every official NBA injury report snapshot of 2025-26. Runs in its own environment (see [The injury report environment](#the-injury-report-environment)). Needs Java. |
| 10 | 10 | `python src/player_minutes.py` | Minutes per player per game, from stats.nba.com via `nba_api`. `--cached` rebuilds without a request. |
| 11 | 10 | `python src/injury_events.py` | Turns the parsed injury reports into one row per status change. Writes `data/processed/injury_status_changes_2025_26.csv`. |
| 12 | 10 | the 2026-27 season (below) | Steps 1 to 5 again with `--season 2026-27`. |
| 13 | 11 | the 2025-26 postseason (below) | Steps 1 to 4 again with `--season-phase postseason`. |
| 14 | 11 | `python src/pull_espn_odds.py` | Sportsbook moneylines of the 2025-26 regular season from ESPN's public endpoints. Writes `data/processed/espn_moneylines_2025_26.csv`. `--cached` rebuilds from the raw cache. |
| 15 | 11 | `python src/pull_polymarket.py` | Polymarket's game-winner markets of the 2025-26 regular season and their trades before tipoff, from Polymarket's public endpoints. Writes `data/processed/polymarket_prices_2025_26.csv`. `--cached` rebuilds from the raw cache. |
| 16 | 8, 9, 10, 11 | `python scripts/run_notebooks.py` | Runs every notebook in `notebooks/` top to bottom, in name order, and saves each with its outputs. Writes `results/`. Then runs the submission notebook `NBA_Kalshi_Analysis.ipynb`, which writes no file. See [Notebooks](#notebooks). |
| 17 | tests | `python -m pytest -q` | Tests for: no-leakage time windows, VWAP, spread, normalization, pregame de-duplication, CSV round trip, CSV-vs-parquet equality, the statistics in `stats_tools.py` (Wilson, Brier, clustered logit, LR test, block bootstrap, bootstrap p value, joint Wald test, Holm) on synthetic data, the EDA and calibration tables, the Stage 9 code (popularity gaps and model, horizon comparison, strategy rule and fees) the Stage 10 code (season settings, price paths, line movement, subgroups, replication, injury events, event study, the common tests table) and the Stage 11 code (alternative prices, fitted probabilities, the encompassing model, the statistics model, the season phase and the playoff sample, the drift after injury reports, moneylines and margins, Polymarket matching and prices) on hand-made data, the notebook runner, the loader of the report figures, and that `requirements.txt` matches `pyproject.toml`. |

With the raw cache present, rebuilding from Stage 3 makes no network calls apart from the Kalshi cutoff check in Stage 4:

```bash
python src/nba_schedule.py --cached && python src/match_games.py && python src/pull_kalshi.py \
  && python src/build_snapshots.py && python src/quality_report.py \
  && python src/export_price_path.py && python src/metro_population.py \
  && python scripts/run_notebooks.py && python -m pytest -q
```

The notebooks and the tests need only the committed CSVs in `data/processed/`. On a clone without the raw cache, skip to `python scripts/run_notebooks.py`.

### The 2026-27 season

The pipeline scripts take `--season`. Everything that differs between seasons is in `src/seasons.py`: file names, the date range, and which Kalshi endpoints hold the data. 2025-26 is the default and keeps its file names. Another season carries the season in its file names (`game_map_2026_27.csv`, `snapshots_2026_27.csv`, ...).

```bash
python src/nba_schedule.py --season 2026-27 --through 2026-11-22   # final games up to that date
python src/match_games.py --season 2026-27 --refresh
python src/pull_kalshi.py --season 2026-27
python src/build_snapshots.py --season 2026-27
python src/quality_report.py --season 2026-27
```

A season still being played needs `--through`. The games table then holds the final games up to that US Eastern date, and that date ends the season for every later step. The committed 2026-27 files were pulled once, on November 23, 2026, with the cutoff November 22 (248 games). They are frozen at tag `data-v2` and are not extended.

### The 2025-26 postseason

The same scripts take `--season-phase postseason` for the play-in and the playoffs (NBA game ID prefixes 005 and 004). The postseason is a separate dataset: its file names end in the season and `_postseason` (`game_map_2025_26_postseason.csv`, ...), and the regular-season files are not touched. `pull_kalshi.py` already has a `--phase` option for its two pull phases, which is why this one is called `--season-phase`.

```bash
python src/nba_schedule.py --season-phase postseason
python src/match_games.py --season-phase postseason
python src/pull_kalshi.py --season-phase postseason
python src/build_snapshots.py --season-phase postseason
```

The committed postseason files were pulled once, on December 7, 2026, and are frozen at tag `data-v3`.

### The injury report environment

`nbainjuries`, the package that reads the NBA's injury report files, needs pandas below 3.0, and this project uses pandas 3. So the fetch runs in its own small uv project in `envs/injuries/` (its own `pyproject.toml`, `uv.lock` and `.venv`). It only writes files. It needs a Java runtime on the PATH, because the PDF tables are read with tabula.

```bash
uv run --project envs/injuries python envs/injuries/fetch_injury_reports.py              # download, parse, combine
uv run --project envs/injuries python envs/injuries/fetch_injury_reports.py --step parse # one step
```

The download is slow on purpose (two workers with a pause): the NBA's delivery network answers a burst of requests with temporary 403 blocks. The script tells those from a file that does not exist and never records a blocked file as missing. The PDFs (about 1 GB) and the parsed rows stay in `data/raw/injury_reports/`, which is not in git.

Whole-season runtimes on a home connection:
- Stage 3: a few seconds.
- Stage 4 from scratch: about 20 minutes for the window phase and 5 minutes for the pregame phase (2,460 markets at 10 requests/s).
- Stage 6: under a minute.
- Price paths: about 3 minutes.
- Injury reports: about 25 minutes to download and 15 minutes to parse.
- 2026-27 pull: about 15 minutes for 496 markets (the live trade endpoint is rate-limited more tightly).
- ESPN moneylines: about 6 minutes (1,230 game summaries at 4 requests/s).
- Polymarket: about 8 minutes (1,227 markets, 5 to 10 pages of trades each).
- Notebooks: about three minutes in total (two for the numbered notebooks, one for the submission notebook), most of it the bootstrap replicates.

## Notebooks

The analysis lives in `notebooks/`. Read and run them in this order:

| Notebook | Question | Plan section |
|---|---|---|
| `01_eda.ipynb` | What does the data look like? Pregame volume by team, one example price path, and the distribution of the tipoff price. No outcomes are used. | 4 and 6 |
| `02_calibration.ipynb` | Are prices at tipoff well calibrated? Calibration bins, Brier score, logistic recalibration, LR test and date-block bootstrap. | 1 to 3 |
| `03_popularity.ipynb` | Are popular teams overpriced? Two popularity measures (trading volume and metro population), a logistic model with the popularity gap, and a date-block bootstrap. | 9.1 |
| `04_horizons.ipynb` | How do the 24h, 6h and 1h prices compare with tipoff? Brier score and calibration at each horizon, paired bootstrap of the Brier differences, and a tight-spread check. | 9.2 |
| `05_strategy.ipynb` | Does buying the less popular team at tipoff make money after fees? One fixed rule, a benchmark without the filter, and the same rule with metro population. | 9.3 |
| `06_line_movement.ipynb` | Does the price move from 24h before tipoff to tipoff hold information the tipoff price missed? | 10.3 |
| `07_information_arrival.ipynb` | When do prices move in the 24 hours before tipoff? How does a team's price move when the injury report rules a key player Out? | 10.4 |
| `08_subgroups.ipynb` | Is the tipoff price differently calibrated by trading volume, season half, or back to back games? | 10.5 |
| `09_replication.ipynb` | Do calibration, the popularity effect and the opposite trading rule hold on the start of 2026-27? | 10.6 |
| `10_all_tests.ipynb` | Every Stage 10 test in one table, with Holm adjusted p values across the 8 primary tests. Fits no model. | 10.1, 10.7 |
| `11_robustness.ipynb` | Does calibration at tipoff hold with the last trade price or the 10-minute VWAP in place of the midpoint? What does the early and late season difference mean for a team priced at 0.6, 0.7 or 0.8? | 11.2, 11.3 |
| `12_model_benchmark.ipynb` | Does a forecast from public team statistics contain anything the Kalshi price does not? | 11.4 |
| `13_playoffs.ipynb` | Are the tipoff prices calibrated in the 2025-26 play-in and playoffs? | 11.5 |
| `14_sportsbook.ipynb` | Does a sportsbook closing line contain anything the Kalshi price does not? | 11.7 |
| `15_polymarket.ipynb` | Does the Polymarket price contain anything the Kalshi price does not, and how far apart are the two? | 11.8 |
| `16_stage11_all_tests.ipynb` | Every Stage 11 test in one table, with Holm adjusted p values across the 5 primary tests. Fits no model. | 11.1, 11.9 |
| `17_report_figures.ipynb` | The eight figures of the final report as simple matplotlib charts, drawn from the CSV files in `data/processed/` and `results/`. Fits no model and runs no test. | none |

`NBA_Kalshi_Analysis.ipynb` at the repo root is the submission notebook (see [For a grader](#for-a-grader-where-to-start)). It repeats the analysis of notebooks 02 to 16 in the order of the report with the same functions as `src/`, copied into its own cells, and draws the figures with the code of notebook 17, also copied in. It writes no file.

Notebooks 03 and 05 each end with a section headed "Exploratory (not in the Stage 9 plan)". Those sections follow the plan's "Exploratory, added after Stage 9 results" heading and were added after the planned results were seen. Notebooks 07 and 08 each end with a section headed "Exploratory (not in the Stage 10 plan)", which follows the plan's "Exploratory, added after Stage 10 results" heading. Notebook 07 also ends with the section "Exploratory (Stage 11, part E): drift after the report" (plan 11.6). Notebooks 11 to 16 are Stage 11, which was added after the Stage 10 results were seen.

To run all of them from the repo root:

```bash
python scripts/run_notebooks.py                   # every notebook, in name order, then the submission notebook
python scripts/run_notebooks.py 02_calibration    # only the named ones
python scripts/run_notebooks.py NBA_Kalshi_Analysis
```

The script executes each notebook in a fresh kernel with nbconvert and saves it in place with its outputs. If any cell raises an error, it prints the error and exits with code 1. You can also open a notebook in Jupyter or VS Code and run it yourself. Use the project's `.venv` as the kernel.

How the notebooks are organized:
- They read only the CSVs in `data/processed/`, so they run on a fresh clone without the raw cache. The example price path in notebook 01 comes from `data/processed/example_price_path.csv`. Notebook 10 reads the test tables that notebooks 06 to 09 save in `results/`, so it runs after them. Notebook 16 does the same with notebooks 07 and 11 to 15.
- The statistics are imported from `src/` and are not written out in the notebooks. `src/stats_tools.py` holds the shared ones: Wilson interval, Brier score, logistic regression with clustered standard errors, likelihood ratio test and block bootstrap by date.
- Each notebook opens with its question and the plan section it follows. Each result is followed by a short explanation.
- Random steps use seed 4981, as in the plan.
- Every figure is saved as PNG and every table as CSV in `results/`.
- Notebooks are committed with their outputs, so the figures show on GitHub. Rerunning a notebook on unchanged data gives the same file.

## Repo layout

```
nba-kalshi-calibration/
  NBA_Kalshi_Analysis.ipynb   the submission notebook: data, methods, every table and figure of the report
  NBA_Kalshi_Analysis.html    the same notebook after a full run, readable without Python
  src/
    nba_schedule.py      Stage 3: NBA schedule and results
    match_games.py       Stage 5: Kalshi event -> NBA game mapping
    pull_kalshi.py       Stage 4: Kalshi trades and candles (window + pregame)
    build_snapshots.py   Stage 6: 24h/6h/1h/0h snapshots
    quality_report.py    Stage 7: data quality report
    export_price_path.py Stage 8: example game price path, raw cache -> CSV
    metro_population.py  Stage 9: metro area population per team (Census, Statistics Canada)
    stats_tools.py       shared statistics: Wilson, Brier, clustered logit, LR test, block bootstrap,
                         bootstrap p value, joint Wald test, Holm
    calibration.py       calibration tables and plot, used by notebook 02
    eda.py               EDA tables and figures, used by notebook 01
    popularity.py        popularity gaps, model and tables, used by notebook 03
    horizons.py          horizon comparison, used by notebook 04
    strategy.py          trading rule, fees and backtest, used by notebook 05
    seasons.py           Stage 10: what differs between seasons (file names, dates, Kalshi endpoints)
    build_price_paths.py Stage 10: 5-minute price paths, raw cache -> CSV
    player_minutes.py    Stage 10: minutes per player per game (stats.nba.com)
    injury_events.py     Stage 10: injury report status changes and events, used by notebook 07
    all_tests.py         Stage 10: the common tests table and the Holm adjustment, used by notebooks 06 to 10
    line_movement.py     Stage 10: move model and tables, used by notebook 06
    information_arrival.py  Stage 10: when prices move, and the event study, used by notebook 07
    subgroups.py         Stage 10: splits and interaction models, used by notebook 08
    replication.py       Stage 10: the 2026-27 checks, used by notebook 09
    robustness.py        Stage 11: alternative prices and fitted probabilities, used by notebook 11
    encompassing.py      Stage 11: the Kalshi price against a second forecast, used by notebooks 12, 14, 15
    model_benchmark.py   Stage 11: the public statistics model, used by notebook 12
    playoffs.py          Stage 11: the postseason sample and its calibration, used by notebook 13
    pull_espn_odds.py    Stage 11: sportsbook moneylines from ESPN
    sportsbook.py        Stage 11: moneylines, margin and the book's price, used by notebook 14
    pull_polymarket.py   Stage 11: Polymarket markets and trades before tipoff
    polymarket.py        Stage 11: Polymarket matching, prices and the price gap, used by notebook 15
    report_figures.py    runs the figure code of notebook 17 for the submission notebook, writes no file
    kalshi_client.py     shared: Kalshi client (rate limit, retries, pagination, optional signing)
    csv_io.py            shared: CSV read/write conventions for data/processed and results
    plot_style.py        shared: figure colors and matplotlib style
  envs/
    injuries/            separate uv project for the injury reports (pandas below 3.0)
      fetch_injury_reports.py  download and parse the NBA injury report snapshots
      pyproject.toml, uv.lock
  scripts/
    check_secrets.py     reports which .env values are set, never prints them
    probe_kalshi.py      Stage 2 feasibility probe
    run_notebooks.py     runs every notebook with nbconvert (the submission notebook last), fails if a cell errors
  notebooks/
    01_eda.ipynb         volume by team, example price path, tipoff price distribution
    02_calibration.ipynb calibration at tipoff
    03_popularity.ipynb  popularity bias test
    04_horizons.ipynb    24h, 6h and 1h compared with tipoff
    05_strategy.ipynb    trading strategy backtest after fees
    06_line_movement.ipynb        price move before tipoff
    07_information_arrival.ipynb  when prices move, injury report event study
    08_subgroups.ipynb            calibration by volume, season half and rest
    09_replication.ipynb          2026-27 replication
    10_all_tests.ipynb            all Stage 10 tests with Holm adjusted p values
    11_robustness.ipynb           other prices at tipoff, the seasonal effect in probability terms
    12_model_benchmark.ipynb      Kalshi against a public statistics model
    13_playoffs.ipynb             calibration in the play-in and playoffs
    14_sportsbook.ipynb           Kalshi against a sportsbook line
    15_polymarket.ipynb           Kalshi against Polymarket
    16_stage11_all_tests.ipynb    all Stage 11 tests with Holm adjusted p values
    17_report_figures.ipynb       the figures of the final report
  tests/
    conftest.py          puts src/ and tests/ on the import path
    fingerprint.py       type-aware DataFrame fingerprint helper
    test_snapshots.py    time windows, VWAP, spread, normalization, pregame volume
    test_csv_outputs.py  CSV round trip and equality with the replaced parquet files
    test_calibration.py  Stage 8 statistics on known values and synthetic data
    test_stats_tools.py  every function in stats_tools.py
    test_eda.py          EDA tables and the calibration helpers the notebooks call
    test_run_notebooks.py  the notebook runner: outputs saved, failing cell stops the run
    test_popularity.py   popularity gaps, gap model, metro population table
    test_horizons.py     horizon sample, metrics, paired bootstrap, spread filter
    test_strategy.py     fee, order size, expanding mean and threshold, trades, summary
    test_stage10_tools.py  bootstrap p value, joint Wald test, Holm, the common tests table
    test_seasons.py      season file names, endpoints by source, the season in progress
    test_price_paths.py  5-minute grid, strictly-before rule, carried quotes, gzip output
    test_line_movement.py  move, sample, model, bins
    test_subgroups.py    group definitions, interaction model, joint test, bootstrap
    test_replication.py  2025-26 measure and threshold, opposite rule, benchmark
    test_injury_events.py  status changes, release time, name matching, key players, events
    test_information_arrival.py  step changes, window shares, event windows, placebo, paths, drift
    test_stage11_tools.py  alternative prices, fitted probabilities, encompassing model, Stage 11 family
    test_model_benchmark.py  point differential feature, expanding window, eligible games
    test_playoffs.py     season phase of the pipeline, series clusters, the playoff sample
    test_sportsbook.py   moneyline parsing, timing label, provider, margin, ESPN matching
    test_polymarket.py   market list, matching, last trade and VWAP before tipoff, the trades walk
    test_report_figures.py  the figure loader: figures, printouts and values kept, no file written
    test_dependencies.py requirements.txt and pyproject.toml list the same packages
    fixtures/processed_fingerprint.json
  results/               committed analysis tables (CSV) and figures (PNG)
  data/
    processed/           committed outputs (below)
    raw/                 gitignored raw cache (below)
    interim/             gitignored, probe output only
  logs/                  gitignored pull logs
  secrets/               gitignored, only if you add a Kalshi key
  .env.example
  .gitignore
  ANALYSIS_PLAN.md       pre-registered analysis plan
  pyproject.toml         dependencies for uv
  uv.lock                exact versions for uv
  .python-version        Python version for uv (3.12)
  requirements.txt       the same packages for pip
  README.md
```

## Output files

### CSV conventions (`data/processed/*.csv`)

- Timestamps are ISO 8601 in UTC with a Z suffix, for example `2026-01-25T22:30:00Z`. Dates are `YYYY-MM-DD`.
- Booleans are `1` or `0`. Missing values are empty cells.
- Files are UTF-8, with no index column.
- Read them with `csv_io.read_csv`, which restores the column types: zero-padded `game_id` as text, timestamps as UTC, and booleans as bool. It also reads the gzipped `price_paths.csv.gz`.
- Plain `pandas.read_csv` also works, but you need `dtype={"game_id": str}` and you must parse the timestamps yourself.

### `data/processed/` (committed)

**`nba_games_2025_26.csv`**: 1,230 regular-season games.
- Identifiers and time: `game_id`, `game_date` (US Eastern) and `tipoff_utc`, the official scheduled tipoff.
- Teams and result: `away_team`, `home_team` (NBA tricodes), final scores, `home_win` (1/0) and `status` (Final, Final/OT, ...).
- Context: `game_label` (NBA Cup, Global Games, ...), `game_subtype` and `arena_city`.
- Postponed games appear only at their replay date.

**`team_code_map.csv`**: Kalshi team code to NBA tricode, with the names Kalshi uses for each team.

**`game_map.csv`**: one row per NBA game, with its Kalshi event and the two market tickers (`home_market`, `away_market`). It also holds:
- `match_type`: `exact`, or `date_shift_1d` for a match within one day.
- `kalshi_tipoff_estimate`: Kalshi's listed time, the market's expiration time minus 14 days (minus 2 days in 2026-27, when Kalshi changed the rule). The market list now calls the field `latest_expiration_time`. Kept for reference only.
- `tipoff_shift_hours`: official tipoff minus that estimate.
- `market_open_time` and `hours_open_before_tipoff`: when the market opened, and how long before tipoff that was.
- `kalshi_volume`: lifetime contracts for both markets, including in-game trading.
- `kalshi_home_win`: Kalshi's settlement, a sanity check against the NBA result.
- Flags:
  - `postponed_window`: the game moved to a different day after the market opened (GSW@MIN, Jan 24 to Jan 25). Excluded from the main sample.
  - `tipoff_moved`: the official tipoff is 1 to 12 hours from Kalshi's listed time (5 games). Kept in the main sample; check these separately.
  - `main_sample`: matched and not `postponed_window`.

**`match_report.md`**: matching results.
- Matched counts.
- Unmatched games and events on both sides.
- The 3 dropped postponed original events (settled scalar): Jan 8 MIA@CHI, Jan 25 DAL@MIL and Jan 25 DEN@MEM. Their replays are matched.
- Preseason, play-in and playoff events, which are outside the sample.

**`snapshots.csv`**: one row per game per horizon (`horizon_h` in 24, 6, 1, 0), with `snapshot_utc = tipoff_utc - horizon_h`. Each row carries the game's teams, `home_win` and flags. Per team market (columns prefixed `home_` / `away_`):
- `mid`: the main price. The bid/ask midpoint from the last 1-minute candle that ends strictly before the snapshot.
  - `bid`, `ask`: that candle's closing quote.
  - `spread`: ask minus bid of that candle, in dollars (0.01 = 1¢). Kept even for one-sided books.
  - `quote_age_min`: minutes since that candle ended.
  - `mid_carried_forward`: 1 when the quote is older than 1 minute. Kalshi only returns candles for minutes with activity, and the quote did not change in the minutes it skips.
  - `one_sided`: 1 when the bid is 0 or the ask is 1.00. The midpoint is left missing.
- `last`, `last_trade_age_min`: the last trade strictly before the snapshot (backup 1).
- `vwap_10m`: the volume-weighted average price over the 10 minutes before the snapshot (backup 2).
- `n_trades_10m`, `contracts_10m`: activity in that 10-minute window.
- `cum_contracts`: contracts traded from the start of the pulled window (tipoff minus 30h) up to the snapshot.
- `pregame_contracts`: contracts traded from market open to the official tipoff, strictly before tipoff. This is the full pregame volume, the same value at every horizon. The window and pregame pulls are combined and de-duplicated by `trade_id`.

Per row, `max_spread` is the wider of the two sides' spreads. A wide spread makes the midpoint less reliable; filter on it, for example `max_spread > 0.05`.

Normalized, per price type:
- `p_home_<type>` = home / (home + away), where `<type>` is `mid`, `last` or `vwap_10m`.
- `sum_<type>` is the raw home + away sum, before normalization.
- `p_home` is the main estimate: the midpoint pair, else last trade, else VWAP. `price_source` says which, and both sides always use the same source.

Row-level flags:
- `market_open_before_snapshot` is 0 for the 24h snapshot of the 7 games Kalshi listed less than 24h before tipoff. Those values stay missing.
- `cache_missing` is 1 if any raw cache file for the game was absent.

**`example_price_path.csv`**: one example game, minute by minute, over the 30 hours before the official tipoff. One row per team market per minute (3,600 rows). Written by `src/export_price_path.py`, read by notebook 01.
- `event_ticker`, `game_id`, `tipoff_utc`, `side` (home or away), `team` and `market_ticker` identify the row. `minute_end_utc` is the end of the minute.
- `bid`, `ask`: the minute's closing quote. A minute with no candle keeps the previous quote.
- `mid`: the bid/ask midpoint, missing when the book is one-sided.
- `contracts`: contracts traded in the minute, from `minute_end_utc` minus 60 seconds up to but not including `minute_end_utc`.

**`team_metro_population.csv`**: one row per team, written by `src/metro_population.py`. The second popularity measure of Stage 9.
- `team`, `metro_area`, `area_type` (MSA, or CMA for Toronto) and `area_code` (CBSA code, or the Statistics Canada DGUID).
- `population`: the official estimate for `reference_date` (July 1, 2025).
- `source`, `source_url` and `retrieved` (the date the source files were downloaded).
- Each team gets the metropolitan area that contains its arena. LAL and LAC share a value, and so do NYK and BKN.

**`quality_report.md`**: contents:
- match and cache coverage;
- missing snapshots per horizon;
- quote age;
- bid/ask spread distribution by horizon, with the count of rows above 5¢;
- low-volume games (30h window);
- full pregame volume, with consistency checks;
- pre-normalization sums.

**`price_paths.csv.gz`** (Stage 10): one row per matched 2025-26 game per 5-minute step from 30 hours before tipoff to tipoff (361 steps per game). Written by `src/build_price_paths.py`. The step at `minutes_to_tipoff` uses only data strictly before that time, with the same rules as the snapshots, and equals the snapshot table at 24h, 6h, 1h and 0h.
- `home_mid`, `away_mid`, `p_home_mid`, `max_spread`: as in `snapshots.csv`.
- `home_mid_carried_forward`, `away_mid_carried_forward`: 1 when the quote is older than one minute.
- `contracts`: contracts traded in both markets in the 5 minutes before the step.
- `market_open`: 1 when the market had opened before the step. Steps before that are empty. The quote columns are also empty before the first candle of the pulled 30h window.

**2026-27 files** (Stage 10, tag `data-v2`): `nba_games_2026_27.csv`, `game_map_2026_27.csv`, `snapshots_2026_27.csv`, `match_report_2026_27.md` and `quality_report_2026_27.md`. Same columns and rules as the 2025-26 files, for the 248 final games up to November 22, 2026.

**2025-26 postseason files** (Stage 11, tag `data-v3`): `nba_games_2025_26_postseason.csv`, `game_map_2025_26_postseason.csv`, `snapshots_2025_26_postseason.csv` and `match_report_2025_26_postseason.md`. Same columns and rules as the regular-season files, for the 91 play-in and playoff games. 87 have a Kalshi event. Four of the five Game 7s have none.

**`espn_moneylines_2025_26.csv`** (Stage 11): one row per regular-season game with ESPN's event and the sportsbook line from its `pickcenter` field. Written by `src/pull_espn_odds.py`.
- `espn_event_id`, `espn_event_utc`: ESPN's event and its start time.
- `provider_id`, `provider_name`: the sportsbook (DraftKings in every game with a line).
- `home_ml`, `away_ml`, `label`: the American moneylines used and their timing label (`close`). ESPN gives no time for the line.
- `home_ml_open`, `away_ml_open`: the opening line, recorded and not used. `home_ml_unlabeled`, `away_ml_unlabeled`: the moneyline fields without a label.
- `retrieved_date`: the date the line was read.
- The line columns are empty for the games before November 24, 2025, for which ESPN returns no line.
- `espn_moneyline_providers_2025_26.csv` counts the main-sample games with a two-sided line per provider.

**`polymarket_prices_2025_26.csv`** (Stage 11): one row per regular-season game with its Polymarket game-winner market and the prices before tipoff. Written by `src/pull_polymarket.py`.
- `poly_markets`: Polymarket game-winner markets found for the game's date and teams. A game with two gets neither.
- `poly_event_id`, `poly_slug`, `condition_id`, `home_outcome`: the market and the name of its home team outcome.
- `poly_start_utc`, `poly_tipoff_shift_min`: Polymarket's game start time and its difference from the official tipoff. The official tipoff is the one used.
- `p_poly_last`, `last_trade_utc`, `last_trade_age_min`: the home price of the last trade strictly before the official tipoff, its time and its age at tipoff. A trade of the away outcome at price x counts as 1 − x.
- `usable`: 1 when that trade is at most 60 minutes before tipoff.
- `n_trades_60m`: trades in the hour before tipoff. `n_trades_10m`, `size_10m`, `p_poly_vwap_10m`: count, size and size-weighted home price of the trades in the 10 minutes before tipoff.
- `n_trades_after_tipoff`, `pages_read`, `read_complete`: how far the trade list was read. `retrieved_date`: the date it was read.
- `polymarket_unmatched_markets_2025_26.csv` lists the game-winner markets in the listing that are not used, each with a `reason`.

**Injury report files** (Stage 10):
- `injury_report_snapshots_2025_26.csv`: one row per snapshot file of the official NBA injury report. `scheduled_time_et` is the report time in the file name, `posted_utc` the time the file was posted on the server, `on_server` and `parsed` say whether it exists and was read.
- `injury_status_changes_2025_26.csv`: one row each time a player's status for a game differs between two consecutive parsed snapshots. `prev_status` and `status` are empty when the player is not listed. `team_submitted_prev` says whether his team had already submitted its report in the earlier snapshot, and `first_out` marks the first snapshot in which he is Out for that game.
- `injury_report_games_2025_26.csv`: every game and team that appears in a parsed snapshot, for the coverage check.
- `player_minutes_2025_26.csv`: minutes per player per game played, from `src/player_minutes.py`.

### `results/` (committed, written by the notebooks)

From notebook 02. All of these use the main sample at horizon 0: 1,229 games, price `p_home`, outcome `home_win`. Section numbers refer to `ANALYSIS_PLAN.md`.

- `calibration_bins.csv`: the 10 equal-count bins (section 2.1). Columns: n, p range, mean p, home wins, win rate, 95% Wilson interval, and the bootstrap interval with bin edges fixed (`boot_lo`, `boot_hi`).
- `calibration_plot.png`: observed win rate against mean price per bin, with the 45° line.
- `brier.csv`: Brier score, constant baseline, difference and skill score (section 2.2).
- `logistic.csv`: intercept `a` and slope `b` of home_win on logit(p_home), with SEs clustered by home team and Wald tests of a = 0 and b = 1 (section 2.3).
- `lr_test.csv`: likelihood ratio test of a = 0 and b = 1 jointly (section 2.4).
- `bootstrap_summary.csv`: date-block bootstrap with B = 2,000 and seed 4981. Gives percentile intervals for every statistic above (section 3).

From notebook 01. EDA files are descriptive and use no outcomes:
- `eda_price_path.png`: one example game. It shows both markets' bid/ask midpoint and band over the 30 hours before tipoff, the four snapshot times, and contracts traded per 30 minutes.
  - The default game is chosen by rule: among games with above-median pregame volume, the one whose `p_home` moved most from 24h to tipoff.
- `eda_team_pregame_volume.csv` / `.png`: each team's average `pregame_contracts` on its own market per game, ranked. This is the popularity measure from section 4.
- `eda_price_summary.csv`: count, mean, standard deviation and quantiles of `p_home` at tipoff, and the share of games priced above 0.5.
- `eda_price_distribution.csv` / `.png`: games per 0.05-wide bin of `p_home` at tipoff.

From notebook 03 (plan section 9.1). Main sample at horizon 0, 1,229 games:
- `popularity_team_measures.csv`: per team, season-average pregame volume and metro population, with ranks.
- `popularity_correlation.csv` and `popularity_scatter.png`: how the two measures relate across the 30 teams.
- `popularity_logistic.csv`: a, b and c of logit P(home win) = a + b · logit(p) + c · gap, once per measure (`volume`, `metro`), with clustered SEs, Wald tests and bootstrap intervals.
- `popularity_effects.csv`: the standard deviation of the gap, c per standard deviation, and the average effect on win probability, with bootstrap intervals.
- `popularity_bootstrap.csv`: the full date-block bootstrap summary.

From notebook 04 (plan section 9.2). Games with a price at all four horizons, 1,222 games. Tables with a `sample` column hold two versions: all those games, and the games whose `max_spread` is at most 0.05 at every horizon.
- `horizons_sample_counts.csv`, `horizons_price_source.csv`: games per horizon and the price source used.
- `horizons_metrics.csv`: per horizon, the Brier score with baseline, a and b with clustered tests, and the LR test.
- `horizons_brier_diff.csv`: Brier score of 24h, 6h and 1h minus tipoff, with paired bootstrap intervals.
- `horizons_bootstrap.csv`: bootstrap intervals for the Brier score at each horizon and for each difference.
- `horizons_calibration_bins.csv`: 10 equal-count bins per horizon with Wilson intervals.
- `horizons_brier.png`, `horizons_calibration.png`: Brier score by horizon, and the four calibration curves.

From notebook 05 (plan section 9.3). The 1,024 tradable games:
- `strategy_sample_counts.csv`: main sample, eligible, threshold-only and tradable games.
- `strategy_results.csv`: one row per strategy (`volume_rule`, `volume_benchmark`, `metro_rule`): trades, win rate, average ask, cost, fees (rounded and unrounded), profit, return per dollar staked, and bootstrap intervals.
- `strategy_trades.csv`: one row per order, for all three strategies.

Exploratory, added after the Stage 9 results (plan heading "Exploratory, added after Stage 9 results"):
- `exploratory_volume_expanding_logistic.csv`, `exploratory_volume_expanding_effects.csv`, `exploratory_volume_expanding_bootstrap.csv`: the 9.1 volume model refitted with the past-games-only volume measure on the 1,074 eligible games of 9.3 (check E1, notebook 03).
- `exploratory_strategy_before_fees.csv`: profit and return of the three strategies before fees (check E2, notebook 05).

Stage 10 (plan sections 10.3 to 10.7):
- `stage10_all_tests.csv`: every Stage 10 test with its estimate, interval, raw p value and, for the 8 primary tests, the Holm adjusted p value (notebook 10). The column `role` says whether a test is `primary`, `secondary` or `exploratory`. `stage10_tests_<part>.csv` are the same rows per notebook, before the adjustment.
- Notebook 06, 1,222 games: `line_movement_sample_counts.csv`, `line_movement_summary.csv` and `line_movement_distribution.png` (the moves), `line_movement_logistic.csv`, `line_movement_effects.csv` and `line_movement_bootstrap.csv` (a, b and d of the four models), `line_movement_bins.csv` and `line_movement_bins.png` (win rate minus tipoff price by size of the move).
- Notebook 07: `arrival_by_minutes.csv` / `.png`, `arrival_by_clock.csv` / `.png` and `arrival_window_shares.csv` (when prices move); `injury_reliability.csv`, `injury_event_counts.csv`, `injury_events.csv` (one row per event, with its release time and price changes), `injury_event_test.csv`, `injury_event_path.csv` and `injury_event_path.png` (the event study).
- Notebook 08, 1,229 games: `subgroups_groups.csv` (the groups), `subgroups_metrics.csv` (Brier, a and b per group), `subgroups_interaction.csv` (the interaction models), `subgroups_brier_diff.csv`, `subgroups_bootstrap.csv`, `subgroups_calibration_bins.csv` and one calibration figure per split.
- Notebook 09, 248 games of 2026-27: `replication_sample_counts.csv`, `replication_brier.csv`, `replication_logistic.csv`, `replication_lr_test.csv`, `replication_bootstrap.csv`, `replication_calibration_bins.csv` and `replication_calibration_plot.png` (calibration); `replication_popularity_*.csv` (the popularity model); `replication_opposite_rule.csv` and `replication_opposite_trades.csv` (the opposite rule and its benchmark); `replication_slope_width.csv`.

Exploratory, added after the Stage 10 results (plan heading "Exploratory, added after Stage 10 results"):
- `exploratory_injury_by_status.csv`: the injury events split by the player's previous status (Questionable, Doubtful, not listed), with the mean change in the main and the anticipation window (check X1, notebook 07).
- `exploratory_slope_by_month.csv` and `exploratory_slope_by_month.png`: the calibration slope b by calendar month of 2025-26, with clustered intervals (check X2, notebook 08).
- `stage10_tests_exploratory_information_arrival.csv`, `stage10_tests_exploratory_subgroups.csv`: the tests of the two checks in the common layout. They are in `stage10_all_tests.csv` with the role `exploratory` and no Holm adjustment.

Stage 11 (plan section "Stage 11, added after Stage 10 results"):
- `stage11_all_tests.csv`: every Stage 11 test with its estimate, interval, raw p value and, for the 5 primary tests, the Holm adjusted p value (notebook 16). Same columns as `stage10_all_tests.csv`. `stage11_tests_<part>.csv` are the same rows per part, before the adjustment.
- Notebook 11, part C, 1,229 games: `robustness_price_counts.csv`, `robustness_price_difference.csv` (each price against the midpoint), `robustness_price_brier.csv`, `robustness_price_logistic.csv`, `robustness_price_lr_test.csv` and `robustness_price_bootstrap.csv` (calibration with the midpoint, the last trade and the 10-minute VWAP).
- Notebook 11, part D: `seasonal_fitted_probability.csv` (fitted home-win probability at prices 0.6, 0.7 and 0.8 for each season half and month, with bootstrap intervals), `seasonal_fitted_curve.csv` and `seasonal_fitted_probability.png`.
- Notebook 12, 1,074 games: `model_benchmark_counts.csv`, `model_benchmark_forecasts.csv` (one row per eligible game with the model's forecast), `model_benchmark_brier.csv`, `model_benchmark_brier_diff.csv`, `model_benchmark_encompassing.csv` (a, b and k) and `model_benchmark_single_fits.csv` (each forecast alone and both, with log-likelihoods).
- Notebook 13, 87 postseason games: `playoffs_sample_counts.csv`, `playoffs_brier.csv`, `playoffs_logistic.csv`, `playoffs_lr_test.csv`, `playoffs_bootstrap.csv`, `playoffs_calibration_bins.csv`, `playoffs_calibration_plot.png` and `playoffs_slope_width.csv`.
- Notebook 07, new section: `exploratory_injury_drift.csv` and `exploratory_injury_drift_counts.csv` (the drift 30 to 120 minutes after an injury report).
- Notebook 14, 972 games: `sportsbook_coverage.csv`, `sportsbook_coverage_by_month.csv`, `sportsbook_margin.csv`, `sportsbook_brier.csv`, `sportsbook_brier_diff.csv`, `sportsbook_calibration.csv`, `sportsbook_calibration_lr.csv`, `sportsbook_encompassing.csv` and `sportsbook_single_fits.csv`.
- Notebook 15: `polymarket_coverage.csv`, `polymarket_coverage_by_month.csv`, `polymarket_trade_age.csv` (age of the last trade before tipoff), `polymarket_brier.csv`, `polymarket_brier_diff.csv`, `polymarket_gap.csv` and `polymarket_gap.png` (Kalshi minus Polymarket), `polymarket_calibration.csv`, `polymarket_calibration_lr.csv`, `polymarket_encompassing.csv`, `polymarket_encompassing_vwap.csv` (the same model with the 10-minute VWAP) and `polymarket_single_fits.csv`.

Figures of the final report (notebook 17), in `results/report_figures/`. They are redrawn from the tables above and from `data/processed/`, with no new analysis:
- `fig1_calibration.png`, `fig2_injury_event.png`, `fig3_seasonal_fitted.png`, `fig4_slope_by_month.png`: the four figures of the main text.
- `figB1_price_moves.png`, `figB2_polymarket_gap.png`, `figB3_horizons_brier.png`, `figB4_popularity_scatter.png`: the four figures of the appendix.

### `data/raw/` (gitignored, needed to rebuild without re-pulling)

- `kalshi_markets_KXNBAGAME.json`: the Kalshi market list.
- `kalshi/markets/<ticker>.json.gz`: one gzipped file per market for the window phase, holding the raw trades and candlesticks returned for its window, plus market metadata.
- `kalshi/pregame/<ticker>.json.gz`: one gzipped file per market for the pregame phase, holding the raw trades from market open to the window start.
- `nba_schedule_2025_26.json`: the raw stats.nba.com response, used by `--cached`.
- `kalshi_markets_KXNBAGAME_2026_27.json`, `nba_schedule_2026_27.json`: the same for 2026-27. The 2026-27 market files share the two `kalshi/` folders.
- `player_gamelog_2025_26.json`: the raw player game log response.
- `espn/scoreboard/<YYYYMMDD>.json.gz`, `espn/summary/<event_id>.json.gz`: ESPN's events per date and the `pickcenter` and `odds` fields of each game summary.
- `polymarket/events.json.gz`, `polymarket/trades/<conditionId>.json.gz`: the listed Polymarket events with their game-winner markets, and each market's trades before tipoff as far back as they were read.
- `injury_reports/`: the downloaded report PDFs, the download and parse logs, and every parsed row (`injury_report_rows_2025_26.csv.gz`).

### `logs/` (gitignored)

- `pull_kalshi.log`: pull progress.
- `pull_kalshi_failures.csv`: markets that failed in the last run, by phase.

## Rules this pipeline follows

- Snapshot times always use the official NBA tipoff, never Kalshi's expiration-based estimate.
- Only data strictly before the snapshot time is used. Missing values stay missing, and carried-forward quotes are flagged.
- Every file read and write passes `encoding="utf-8"`.
- Secrets, keys and raw data are never committed.
