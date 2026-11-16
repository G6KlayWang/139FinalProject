# NBA Back-to-Back and Age Project Data

This folder contains the Python collector, three normalized source tables, and
one merged player-game analysis table for the 2024-25 and 2025-26 NBA regular
seasons. Source downloads are retained without changing their contents in
source_cache/; the large historical CSV is compressed losslessly with gzip.

## Running the collector

Python 3.10 or later is required. From this folder:

```bash
python3 -m pip install -r requirements.txt
python3 scripts/collect_nba.py
```

To reproduce the tables from the included sources without network requests:

```bash
python3 scripts/collect_nba.py --offline
```

To run the targeted tests:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

The default destination is this data folder (the parent of scripts/), regardless
of the current working directory. Optional flags: --output-dir PATH,
--age-center NUMBER (default 28), and --quiet. --output-dir sets the data root;
outputs are grouped into csv/ and reports/ beneath it, with source_cache/
alongside them. Verbose logging is on by default; reports/collection.log
records each run. A successful rerun replaces the four generated CSVs and the
manifest/report. It reuses checksum-verified original downloads.

Files are pinned to specific public snapshots for reproducibility. Running the
script does not update the source date automatically. No API key is required.
The first uncached run downloads about 408 MB, mostly historical box scores;
the large file is compressed on disk and parsed in chunks to limit memory use.

## Folder layout

```text
csv/           Generated CSV tables.
reports/       JSON manifests/reports and collection.log.
scripts/       Python collector and tests.
source_cache/  Original downloads (ignored by Git).
requirements.txt and README.md remain in this data folder.
```

Python __pycache__/ folders are also ignored by Git at any depth.
Manifest output names refer to files in csv/; source filenames refer to
source_cache/. Cached sources are local and are not included in a Git clone.

## Files and row definitions

### `csv/players.csv`

One row per unique player appearing in the final player_games table.
Key: player_id.

### `csv/team_games.csv`

One row per team in each regular-season game. Two rows represent each game.
Key: game_id + team_id. Expected: 4,920 rows over the two seasons.

### `csv/player_games.csv`

One row per recorded player appearance. Includes short appearances recovered
from detailed box scores, even when there are no shooting attempts.
Key: game_id + player_id. DNP/DND records are not zero-efficiency observations.

### `csv/analysis.csv`

One row per player_games row, with biography, schedule and calculated fields.
Same key and row count as player_games.csv. Includes zero-attempt appearances;
filter analysis_eligible == 1 for the proposed shooting-efficiency regression.

### `reports/collection_manifest.json`

Every download URL, original retrieval time, byte count and SHA-256 checksum;
source versions; output schemas, row counts and checksums.

### `reports/quality_report.json`

Season coverage, age/B2B counts, shooting eligibility, schedule reconciliation,
supplemental appearances, source disagreements, and score-total audit results.

### `scripts/test_collect_nba.py`

Tests team-based exposure when a player skips the prior game, season openers,
zero-attempt/FT-only games, TS above 100%, age calculation and duplicate joins.

## Sources and selection

1. Player game logs, a public export of stats.nba.com data collected using nba_api:

   [Source snapshot](https://github.com/xtheredshirtx/fanduel-player-data/tree/957c6eaea978d666f30f515ddb5e7c68ce313a10/NBA)

   Files: NBA_players_game_log_2024-25_as_of_2026-11-15.csv and
          NBA_players_game_log_2025-26_as_of_2026-11-15.csv
   Commit: 957c6eaea978d666f30f515ddb5e7c68ce313a10

2. Eoin Moore's historical NBA data archive, sourced from NBA.com:

   [Source snapshot](https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores/versions/549)

   Files: Players.csv, Games.csv, LeagueSchedule24_25.csv,
          LeagueSchedule25_26.csv, and PlayerStatistics.csv.
   Dataset version: 549. The manifest records the exact file download URLs.

The direct NBA Stats service timed out in the collection environment, so this
collector uses public archived NBA data. It does not claim to perform a live
NBA API extraction. Source snapshots are independent archives with some gaps.

The player game-log export omits some very short appearances. The collector
compares it with the detailed historical box scores and supplements missing
positive-playing-time rows. It excludes blank-minute nonparticipants and
zero-minute archive rows, whose participation can be ambiguous. Those excluded
rows are counted and checked to have no field-goal or free-throw attempts.
All excluded original source records remain in the compressed source cache.

When the two archives disagree on shooting counts, the selected game-log values
were checked against the NBA's official final scorer reports:

- [20241221_MIAORL.pdf](https://statsdmz.nba.com/pdfs/20241221/20241221_MIAORL.pdf)
- [20260211_SASGSW_book.pdf](https://statsdmz.nba.com/pdfs/20260211/20260211_SASGSW_book.pdf)
- [20260221_MEMMIA_book.pdf](https://statsdmz.nba.com/pdfs/20260221/20260221_MEMMIA_book.pdf)
- [20260226_SASBKN_book.pdf](https://statsdmz.nba.com/pdfs/20260226/20260226_SASBKN_book.pdf)

The collector records each conflicting value and its resolving source in the
quality report. It does not silently average contradictory statistics.

## Season and schedule rules

Regular-season windows are 2024-10-22 through 2025-04-13, and 2025-10-21 through
2026-04-12. NBA game IDs beginning 00224 and 00225 identify the requested regular
seasons. Playoffs, play-in, preseason, All-Star games and the NBA Cup championship
are excluded. Cup games that count toward the regular season remain included.

The schedule release archive retains some dates before postponement. Actual
played-game records take priority. Four 2024-25 games are missing from Games.csv;
their IDs and home/away assignments come from the schedule, and their actual dates
are recovered only when exactly one unmatched player-log matchup identifies the
game. An ambiguous match causes an error. The original scheduled date, actual
date, method and source are retained. No rest variable uses an unreconciled
original date. The report lists all 18 corrected 2024-25 dates.

Game dates use the source's NBA Eastern calendar-date convention. The schedule's
gameDateTimeEst field sometimes contains a misleading +00:00 suffix: the recorded
calendar date is used, not converted to another timezone. Complete season and
player-log matching checks guard this convention. Home is the designated home
team, including neutral venues; it does not guarantee the usual home arena.

## Data dictionary

### Common columns

| Column | Description |
| --- | --- |
| `season` | Text, 2024-25 or 2025-26. |
| `season_type` | Regular Season (team_games). |
| `game_id` | Ten-character NBA game ID; preserve leading zeros. |
| `player_id` | NBA person ID. Treat all IDs as strings when importing. |
| `team_id`, `opponent_id` | NBA franchise IDs for that particular game; trades are handled by using the game-specific team, not current team. |
| `player_name` | Readable source label; join by ID, not spelling. |
| `team_abbreviation`, `opponent_abbreviation` | Standard NBA team abbreviations. |
| `game_date` | Actual NBA game date, YYYY-MM-DD. |
| `source`, `retrieved_at` | Exact URL and original retrieval time (UTC). |

### Additional players columns

| Column | Description |
| --- | --- |
| `birth_date` | Date of birth, YYYY-MM-DD. |
| `guard_raw`, `forward_raw`, `center_raw` | Original binary position flags from the biography archive. |
| `position_raw` | Combination of those flags, e.g. Guard-Forward. The archive has flags rather than an ordered position string. |
| `position_source_format` | Explicitly labels that constructed combination of flags. |

### Additional team_games columns

| Column | Description |
| --- | --- |
| `home` | 1 designated home, 0 designated away. |
| `scheduled_game_date` | Date retained in the archived schedule release. |
| `game_date_method` | played_games_archive or unique_unmatched_player_log_date. |
| `game_date_source`, `game_date_retrieved_at` | Provenance for the actual date (may differ from source). |

### Additional player_games columns

| Column | Description |
| --- | --- |
| `position_game_log_raw` | Source position label. Game-log rows use labels such as PG/SG; archive supplements contain startingPosition, often blank. Not used to assign the regression position. |
| `minutes` | Playing time in minutes. Most rows have whole-minute precision; supplements are converted from MM.SS notation. |
| `minutes_source_raw` | Unchanged playing-time value from the selected source. |
| `minutes_precision` | whole_minute_source or seconds_from_MM.SS_source. |
| `record_origin` | player_game_log_snapshot or historical_box_score_supplement. |
| `pts` | Points scored. |
| `fga`, `fgm` | Field goals attempted and made (includes three-pointers). |
| `fg3a`, `fg3m` | Three-point attempts and makes. |
| `fta`, `ftm` | Free-throw attempts and makes. |

### Additional analysis columns

All player_games fields, joined biography fields and home/date-method fields. Source fields are renamed player_game_source/player_game_retrieved_at and player_bio_source/player_bio_retrieved_at to distinguish provenance.

| Column | Description |
| --- | --- |
| `previous_team_game_date` | Previous regular-season date for that team in that season. |
| `days_since_team_game` | Calendar days since that game; undefined for season opener. |
| `rest_days` | days_since_team_game - 1; undefined for season opener. |
| `season_opener` | 1 for first regular-season game of the team's season. |
| `back_to_back` | 1 if days_since_team_game == 1, otherwise 0. A verified opener is 0 even though its rest interval is undefined. |
| `age_years` | (game_date - birth_date).days / 365.2425; fractional years. |
| `age_centered` | age_years - 28 by default; adjustable with --age-center. |
| `position_group` | G/F/C from biography flags. For hybrids use explicit precedence G, then F, then C. This is an analysis convention, not a claim about a player's primary role. |
| `position_hybrid` | 1 when multiple biography position flags are present. |
| `shooting_opportunities` | fga + 0.44 * fta. |
| `valid_ts` | 1 when shooting_opportunities > 0, otherwise 0. |
| `ts_pct` | pts / (2 * shooting_opportunities). Proportion, not a 0-100 number: 0.60 means 60%. Blank if denominator is 0. Legitimate values above 1 are not clipped or deleted. |
| `age_x_b2b` | age_centered * back_to_back. |
| `analysis_eligible` | Same as valid_ts; no minimum-minute or attempt cutoff. |

The three saved source tables contain normalized source records. Calculated
exposure, age and efficiency variables are only in analysis.csv. Original
downloads provide the truly untouched raw data. CSV blanks mean unavailable or
undefined values, never automatically zero. Counts are integers; numeric derived
values are exported with 10 significant digits.

## Validation and use

The collector checks 30 teams with 82 games each, 1,230 games per season, paired
team/opponent records, unique keys, date coverage, player biography coverage,
row-preserving joins, scoring identities and nonnegative shooting counts. Player
points must sum to each available positive team score in the Games archive.
The report separately lists games with absent or placeholder scores; these are
not falsely reported as independently score-verified.

Back-to-back exposure is computed on the full team calendar before excluding
any zero-attempt player rows. A player can have back_to_back=1 without having
played the preceding game. Current position flags are snapshots, not necessarily
historical roles. This is an appearances dataset, not a complete availability or
injury dataset, and it cannot eliminate selection caused by player rest.

Example pandas import (preserve IDs):

```python
import pandas as pd
df = pd.read_csv("csv/analysis.csv", dtype={
    "game_id": str, "player_id": str, "team_id": str, "opponent_id": str
})
model_data = df.loc[df["analysis_eligible"].eq(1)].copy()
```

For the proposed model, retain player_id and game_id for dependence-aware
inference, and include season as a categorical control. No model is fitted here.
