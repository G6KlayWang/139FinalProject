#!/usr/bin/env python3
"""Collect two complete NBA regular seasons and build Option B CSV tables.

Run from the data folder: python3 scripts/collect_nba.py
Dependencies: python3 -m pip install -r requirements.txt

Downloads pinned public snapshots of NBA data, not synthetic/example records.
The direct NBA Stats service was inaccessible when this collector was prepared.
Original downloads and their provenance are retained in source_cache/.
See data/README.md in the project for definitions, limitations, and schemas.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import logging
import math
from pathlib import Path
import time

import pandas as pd
import requests


LOG = logging.getLogger("nba_collection")
SEASONS = {
    "2024-25": ("2024-10-22", "2025-04-13", "24_25"),
    "2025-26": ("2025-10-21", "2026-04-12", "25_26"),
}
MIRROR_COMMIT = "957c6eaea978d666f30f515ddb5e7c68ce313a10"
MIRROR_DATE = "2026-11-15"
MIRROR_BASE = (
    "https://raw.githubusercontent.com/xtheredshirtx/fanduel-player-data/"
    f"{MIRROR_COMMIT}/NBA/csv"
)
KAGGLE_VERSION = 549
KAGGLE_BASE = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "eoinamoore/historical-nba-data-and-player-box-scores"
)
# NBA franchise IDs; the ordering is the NBA's official 1610612737..2766 range.
ABBREVIATIONS = (
    "ATL BOS CLE NOP CHI DAL DEN GSW HOU LAC LAL MIA MIL MIN BKN NYK "
    "ORL IND PHI PHX POR SAC SAS OKC TOR UTA MEM WAS DET CHA"
).split()
TEAM_TO_ID = {abbr: str(1610612737 + i) for i, abbr in enumerate(ABBREVIATIONS)}
ID_TO_TEAM = {value: key for key, value in TEAM_TO_ID.items()}
COUNTS = ["pts", "fga", "fta", "fgm", "fg3m", "fg3a", "ftm"]
VERIFIED_MIRROR_GAMES = {
    "0022400377": "https://statsdmz.nba.com/pdfs/20241221/20241221_MIAORL.pdf",
    "0022500788": "https://statsdmz.nba.com/pdfs/20260211/20260211_SASGSW_book.pdf",
    "0022500813": "https://statsdmz.nba.com/pdfs/20260221/20260221_MEMMIA_book.pdf",
    "0022500851": "https://statsdmz.nba.com/pdfs/20260226/20260226_SASBKN_book.pdf",
}


def require(condition: bool, message: str) -> None:
    """Assertions that remain active even with python -O."""
    if not condition:
        raise ValueError(message)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data: dict) -> None:
    temporary = path.with_name(path.name + ".part")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


class Downloads:
    """Cache exact source bytes, URL, retrieval time and checksum; support offline rebuilds."""

    def __init__(self, directory: Path, offline: bool = False):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.sources: dict[str, dict] = {}
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "NBA-course-project-data-collector/1.0"

    def csv(self, filename: str, url: str) -> tuple[pd.DataFrame, dict]:
        path = self.directory / filename
        metadata_path = self.directory / (filename + ".metadata.json")
        if path.exists() and metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            data = path.read_bytes()
            require(metadata["url"] == url, f"Source URL changed for cached {filename}")
            require(digest(data) == metadata["sha256"], f"Cache checksum failed: {filename}")
            LOG.info("Using verified cache: %s (%s bytes)", filename, len(data))
        else:
            require(not self.offline, f"Offline mode: missing cached source {filename}")
            for attempt in range(1, 4):
                try:
                    LOG.info("Downloading %s (attempt %s/3)", filename, attempt)
                    response = self.session.get(url, timeout=(15, 60))
                    response.raise_for_status()
                    data = response.content
                    require(bool(data), f"Empty response for {filename}")
                    require(not data.lstrip().startswith(b"<"), f"HTML instead of CSV: {filename}")
                    # Parse before saving, so failed responses do not poison the cache.
                    pd.read_csv(io.BytesIO(data), nrows=2)
                    metadata = {
                        "filename": filename, "url": url, "retrieved_at": utc_now(),
                        "sha256": digest(data), "bytes": len(data),
                    }
                    temporary = path.with_name(path.name + ".part")
                    temporary.write_bytes(data)
                    temporary.replace(path)
                    write_json(metadata_path, metadata)
                    break
                except (requests.RequestException, ValueError, pd.errors.ParserError) as exc:
                    LOG.warning("Download failed for %s: %s", filename, exc)
                    if attempt == 3:
                        raise
                    time.sleep(2 ** attempt)
        frame = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
        self.sources[filename] = metadata
        LOG.debug("Loaded %s: %s rows, columns=%s", filename, len(frame), frame.columns.tolist())
        return frame, metadata

    def kaggle(self, filename: str) -> tuple[pd.DataFrame, dict]:
        return self.csv(filename, f"{KAGGLE_BASE}/{filename}?datasetVersionNumber={KAGGLE_VERSION}")

    def player_statistics(self) -> tuple[pd.DataFrame, dict]:
        """Stream the historical archive to gzip and parse in bounded-size chunks.

        Gzip preserves the original response losslessly. Both the original and
        stored byte streams are checksummed. No assumptions about row order.
        """
        filename = "PlayerStatistics.csv.gz"
        path = self.directory / filename
        metadata_path = self.directory / (filename + ".metadata.json")
        url = f"{KAGGLE_BASE}/PlayerStatistics.csv?datasetVersionNumber={KAGGLE_VERSION}"
        if path.exists() and metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            require(metadata["url"] == url, "Historical box-score cache URL changed")
            require(digest(path.read_bytes()) == metadata["stored_sha256"], "Compressed cache checksum failed")
            LOG.info("Using verified compressed historical box-score cache")
        else:
            require(not self.offline, "Offline mode: missing PlayerStatistics.csv.gz")
            for attempt in range(1, 4):
                hasher = hashlib.sha256()
                byte_count = 0
                temporary = path.with_name(filename + ".part")
                try:
                    LOG.info("Downloading historical box scores (about 391 MB before lossless compression), attempt %s/3", attempt)
                    with self.session.get(url, stream=True, timeout=(15, 60)) as response:
                        response.raise_for_status()
                        with gzip.open(temporary, "wb", compresslevel=1) as output:
                            for block in response.iter_content(1024 * 1024):
                                if byte_count == 0:
                                    require(block.startswith(b"firstName,"), "Unexpected historical box-score format")
                                hasher.update(block)
                                byte_count += len(block)
                                output.write(block)
                    metadata = {"filename": filename, "url": url, "retrieved_at": utc_now(),
                                "sha256": hasher.hexdigest(), "bytes": byte_count,
                                "storage": "gzip_of_original_response", "stored_sha256": digest(temporary.read_bytes())}
                    temporary.replace(path)
                    write_json(metadata_path, metadata)
                    break
                except (requests.RequestException, ValueError, OSError) as exc:
                    LOG.warning("Historical download failed: %s", exc)
                    temporary.unlink(missing_ok=True)
                    if attempt == 3:
                        raise
                    time.sleep(2 ** attempt)
        hasher = hashlib.sha256()
        with gzip.open(path, "rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                hasher.update(block)
        require(hasher.hexdigest() == metadata["sha256"], "Original historical CSV checksum failed")
        frames = []
        for chunk in pd.read_csv(path, dtype=str, keep_default_na=False, chunksize=100000):
            ids = chunk.gameId.str.zfill(10)
            selected = chunk[ids.str[:5].isin(["00224", "00225"])].copy()
            if len(selected):
                selected["gameId"] = selected.gameId.str.zfill(10)
                frames.append(selected)
        require(bool(frames), "No requested seasons in historical box scores")
        frame = pd.concat(frames, ignore_index=True)
        unique(frame, ["gameId", "personId"], "Historical box scores")
        self.sources[filename] = metadata
        LOG.info("Loaded %s historical roster/box-score records for requested seasons", len(frame))
        return frame, metadata


def check_columns(frame: pd.DataFrame, columns: list[str], label: str) -> None:
    require(set(columns).issubset(frame.columns), f"{label}: missing columns {set(columns) - set(frame.columns)}")


def unique(frame: pd.DataFrame, keys: list[str], label: str) -> None:
    require(not frame[keys].isna().any().any(), f"{label}: null key")
    require(not frame[keys].eq("").any().any(), f"{label}: empty key")
    require(not frame.duplicated(keys).any(), f"{label}: duplicated key {keys}")


def normalize_player_log(raw: pd.DataFrame, season: str, source: dict) -> tuple[pd.DataFrame, int]:
    rename = {
        "Date": "game_date", "Player": "player_name", "ID": "player_id",
        "Team": "team_abbreviation", "Opp": "opponent_abbreviation", "Pos": "position_game_log_raw",
        "Minutes": "minutes", "Points": "pts", "FGA": "fga", "FTA": "fta",
        "FGM": "fgm", "3PM": "fg3m", "3PA": "fg3a", "FTM": "ftm",
    }
    check_columns(raw, list(rename) + ["Season"], "Player log")
    require(raw.Season.eq(season).all(), f"Player log includes wrong season: {season}")
    start, end, _ = SEASONS[season]
    dates = pd.to_datetime(raw.Date, format="%Y-%m-%d", errors="raise")
    selected = dates.between(start, end)
    frame = raw.loc[selected, list(rename)].rename(columns=rename).copy()
    # The regular-season game-ID join later also excludes any NBA Cup championship.
    frame["season"] = season
    for col in COUNTS:
        values = pd.to_numeric(frame[col], errors="raise")
        require((values.ge(0) & values.mod(1).eq(0)).all(), f"Invalid shooting count: {col}")
        frame[col] = values.astype("int64")
    frame["minutes"] = pd.to_numeric(frame.minutes, errors="raise")
    frame["minutes_source_raw"] = raw.loc[selected, "Minutes"].values
    frame["minutes_precision"] = "whole_minute_source"
    frame["record_origin"] = "player_game_log_snapshot"
    require(frame.minutes.ge(0).all(), "Negative playing time")
    for col in ["team_abbreviation", "opponent_abbreviation"]:
        require(frame[col].isin(TEAM_TO_ID).all(), f"Unknown team in {col}")
    frame["team_id"] = frame.team_abbreviation.map(TEAM_TO_ID)
    frame["opponent_id"] = frame.opponent_abbreviation.map(TEAM_TO_ID)
    frame["source"] = source["url"]
    frame["retrieved_at"] = source["retrieved_at"]
    unique(frame, ["player_id", "game_date"], f"{season} player log")
    require(frame.pts.eq(2 * frame.fgm + frame.fg3m + frame.ftm).all(), "Points do not reconcile")
    require(frame.fgm.le(frame.fga).all() and frame.ftm.le(frame.fta).all(), "Makes exceed attempts")
    require(frame.fg3m.le(frame.fg3a).all() and frame.fg3a.le(frame.fga).all(), "Invalid three-point totals")
    require(frame.fg3m.le(frame.fgm).all(), "Three-point makes exceed total field-goal makes")
    require((frame.fgm - frame.fg3m).le(frame.fga - frame.fg3a).all(), "Two-point makes exceed attempts")
    return frame, int((~selected).sum())


def reconcile_schedule(
    games: pd.DataFrame, schedule: pd.DataFrame, appearances: pd.DataFrame,
    season: str, games_source: dict, schedule_source: dict,
) -> tuple[pd.DataFrame, list[dict]]:
    """Use played-game dates; recover a missing record only from a unique unmatched pair.

    An archived release schedule can retain dates of postponements. Never infer a
    rest interval from such a date. Source flags explicitly identify reconciliation.
    """
    prefix = "002" + season[2:4]  # NBA regular-season IDs; excludes 006 Cup final.
    g = games.copy()
    g.columns = g.columns.str.lower()
    s = schedule.copy()
    s.columns = s.columns.str.lower()
    fields = ["gameid", "gamedatetimeest", "hometeamid", "awayteamid"]
    check_columns(g, fields, "Played games archive")
    check_columns(s, fields, "Schedule archive")
    for frame in (g, s):
        frame["gameid"] = frame.gameid.str.zfill(10)
        # These archives label the field EST; one file adds a misleading +00:00.
        # Preserve its recorded calendar date, not a timezone-converted timestamp.
        frame["date"] = frame.gamedatetimeest.str[:10]
    g = g[g.gameid.str.startswith(prefix)].copy()
    s = s[s.gameid.str.startswith(prefix)].copy()
    unique(g, ["gameid"], "Played games archive")
    unique(s, ["gameid"], "Schedule archive")
    require(len(s) == 1230, f"{season}: expected 1,230 scheduled games, got {len(s)}")
    require(set(g.gameid).issubset(set(s.gameid)), "Played games absent from schedule")
    lookup = g.set_index("gameid")
    schedule_rows = s.set_index("gameid")
    actual_pairs = appearances[["game_date", "team_id", "opponent_id"]].drop_duplicates()
    observed = set(actual_pairs.itertuples(index=False, name=None))
    require(all((d, opponent, team) in observed for d, team, opponent in observed), "Unpaired player-log team-game")
    used: set[tuple] = set()
    resolved: dict[str, dict] = {}
    corrections = []
    for game_id, row in lookup.iterrows():
        original = schedule_rows.loc[game_id]
        require(row.hometeamid == original.hometeamid and row.awayteamid == original.awayteamid,
                f"Home/away disagreement for {game_id}")
        key = (row.date, row.hometeamid, row.awayteamid)
        require(key in observed, f"Played game has no matching player logs: {game_id} {key}")
        used.update([key, (row.date, row.awayteamid, row.hometeamid)])
        resolved[game_id] = {
            "date": row.date, "date_method": "played_games_archive",
            "date_source": games_source["url"], "date_retrieved_at": games_source["retrieved_at"],
        }
        if row.date != original.date:
            corrections.append({"season": season, "game_id": game_id,
                                "scheduled_date": original.date, "actual_date": row.date,
                                "reason": "played_game_date_replaces_schedule_date"})
    for game_id, row in schedule_rows.loc[~schedule_rows.index.isin(lookup.index)].iterrows():
        candidates = sorted(d for d, team, opponent in observed - used
                            if team == row.hometeamid and opponent == row.awayteamid)
        require(len(candidates) == 1,
                f"Cannot uniquely recover {game_id}: unmatched dates {candidates}. Manual source review required.")
        date = candidates[0]
        used.update([(date, row.hometeamid, row.awayteamid), (date, row.awayteamid, row.hometeamid)])
        resolved[game_id] = {
            "date": date, "date_method": "unique_unmatched_player_log_date",
            "date_source": appearances.source.iloc[0], "date_retrieved_at": appearances.retrieved_at.iloc[0],
        }
        corrections.append({"season": season, "game_id": game_id,
                            "scheduled_date": row.date, "actual_date": date,
                            "reason": "missing_played_game_recovered_from_unique_team_pair"})
    rows = []
    for game_id, row in schedule_rows.iterrows():
        actual = resolved[game_id]
        for home, team, opponent in [(1, row.hometeamid, row.awayteamid), (0, row.awayteamid, row.hometeamid)]:
            rows.append({
                "season": season, "season_type": "Regular Season", "game_id": game_id,
                "game_date": actual["date"], "team_id": team, "opponent_id": opponent,
                "team_abbreviation": ID_TO_TEAM[team], "opponent_abbreviation": ID_TO_TEAM[opponent],
                "home": home, "scheduled_game_date": row.date,
                "game_date_method": actual["date_method"],
                "game_date_source": actual["date_source"], "game_date_retrieved_at": actual["date_retrieved_at"],
                "source": schedule_source["url"], "retrieved_at": schedule_source["retrieved_at"],
            })
    result = pd.DataFrame(rows).sort_values(["game_date", "game_id", "home"], ascending=[True, True, False])
    validate_team_games(result, [season])
    return result, corrections


def validate_team_games(frame: pd.DataFrame, seasons: list[str]) -> None:
    unique(frame, ["game_id", "team_id"], "Team games")
    unique(frame, ["season", "team_id", "game_date"], "Team calendar")
    for season in seasons:
        sub = frame[frame.season.eq(season)]
        counts = sub.groupby("team_id").size()
        require(len(counts) == 30 and counts.eq(82).all(), f"{season}: not all 30 teams have 82 games")
        require(sub.game_id.nunique() == 1230, f"{season}: not 1,230 distinct regular-season games")
        start, end, _ = SEASONS[season]
        require(sub.game_date.between(start, end).all(), f"{season}: date outside regular season")
    require(frame.groupby("game_id").size().eq(2).all(), "Each game must have two team rows")
    require(frame.groupby("game_id").home.sum().eq(1).all(), "Each game must have one home designation")
    keys = set(frame[["game_id", "game_date", "team_id", "opponent_id"]].itertuples(index=False, name=None))
    require(all((g, d, o, t) in keys for g, d, t, o in keys), "Team/opponent records do not match")


def attach_game_ids(appearances: pd.DataFrame, team_games: pd.DataFrame, archive: pd.DataFrame, season: str):
    keys = ["game_date", "team_id", "opponent_id"]
    frame = appearances.merge(team_games[keys + ["game_id"]], on=keys, how="left", validate="many_to_one")
    unmatched = frame[frame.game_id.isna()]
    if len(unmatched):
        # Only an explicitly identified NBA Cup championship may fall inside the
        # season dates and legitimately fail the regular-season join.
        cup = archive.copy()
        cup.columns = cup.columns.str.lower()
        cup["gameid"] = cup.gameid.str.zfill(10)
        cup = cup[cup.gameid.str.startswith("006" + season[2:4])]
        allowed = set()
        for row in cup.itertuples():
            date = row.gamedatetimeest[:10]
            allowed.update([(date, row.hometeamid, row.awayteamid), (date, row.awayteamid, row.hometeamid)])
        unexpected = set(unmatched[keys].itertuples(index=False, name=None)) - allowed
        require(not unexpected, f"Unmatched regular-season player games: {sorted(unexpected)[:10]}")
    frame = frame[frame.game_id.notna()].copy()
    unique(frame, ["game_id", "player_id"], "Player games")
    expected = set(team_games[["game_id", "team_id"]].itertuples(index=False, name=None))
    found = set(frame[["game_id", "team_id"]].itertuples(index=False, name=None))
    require(expected == found, "Some scheduled teams have no player observations")
    columns = ["season", "game_id", "game_date", "player_id", "player_name", "team_id", "opponent_id",
               "team_abbreviation", "opponent_abbreviation", "position_game_log_raw", "minutes",
               "minutes_source_raw", "minutes_precision", "record_origin"] + COUNTS + ["source", "retrieved_at"]
    return frame[columns], len(unmatched)


def supplement_short_appearances(player_games, team_games, archive, source):
    """Restore short appearances absent from the rounded-minute game-log export.

    Keep the game-log shooting counts where sources overlap: six conflicting
    player records were checked against the NBA's official scorer reports.
    Every discrepancy and the resolving source is retained in the audit report.
    """
    numeric_minutes = pd.to_numeric(archive.numMinutes, errors="coerce")
    selected = archive[numeric_minutes.gt(0)].copy()
    zero_or_missing = archive[numeric_minutes.isna() | numeric_minutes.eq(0)]
    require((pd.to_numeric(zero_or_missing.fieldGoalsAttempted) + pd.to_numeric(zero_or_missing.freeThrowsAttempted)).eq(0).all(),
            "A zero/missing-minute archive record has attempts and needs manual review")
    compared = selected.merge(player_games, left_on=["gameId", "personId"], right_on=["game_id", "player_id"], how="left", validate="one_to_one", indicator=True)
    raw_columns = {"pts": "points", "fga": "fieldGoalsAttempted", "fgm": "fieldGoalsMade",
                   "fg3m": "threePointersMade", "fg3a": "threePointersAttempted",
                   "fta": "freeThrowsAttempted", "ftm": "freeThrowsMade"}
    discrepancies = []
    for field, raw_field in raw_columns.items():
        overlap = compared[compared._merge.eq("both")]
        differences = overlap[pd.to_numeric(overlap[raw_field]).ne(pd.to_numeric(overlap[field]))]
        for _, row in differences.iterrows():
            require(row.gameId in VERIFIED_MIRROR_GAMES, f"New source disagreement requires review: {row.gameId} {row.personId} {field}")
            discrepancies.append({"game_id": row.gameId, "player_id": row.personId, "field": field,
                                  "selected_value": int(row[field]), "archive_value": int(float(row[raw_field])),
                                  "resolution": "game_log_value_verified_against_official_scorer_report",
                                  "verification_source": VERIFIED_MIRROR_GAMES[row.gameId]})
    missing = compared[compared._merge.eq("left_only")].copy()
    require(missing.comment.eq("").all(), "A supplemental appearance has a nonparticipation comment")
    # In these short rows the pinned archive encodes minutes as MM.SS, not a
    # decimal fraction of a minute (e.g. 0.25 is 25 seconds). Fail if this changes.
    minute_values = pd.to_numeric(missing.numMinutes)
    require(minute_values.between(0, 0.30, inclusive="right").all(), "Unexpected supplemental minutes; inspect format")
    seconds = (minute_values * 100).round().astype(int)
    require((minute_values * 100 - seconds).abs().lt(1e-6).all(), "Unexpected MM.SS precision")
    supplement = pd.DataFrame({
        "season": missing.gameId.str[3:5].map({"24": "2024-25", "25": "2025-26"}),
        "game_id": missing.gameId, "game_date": missing.gameDateTimeEst.str[:10],
        "player_id": missing.personId, "player_name": (missing.firstName + " " + missing.lastName).str.strip(),
        "team_id": missing.playerteamId, "opponent_id": missing.opponentteamId,
        "team_abbreviation": missing.playerteamId.map(ID_TO_TEAM), "opponent_abbreviation": missing.opponentteamId.map(ID_TO_TEAM),
        "position_game_log_raw": missing.startingPosition, "minutes": seconds / 60,
        "minutes_source_raw": missing.numMinutes, "minutes_precision": "seconds_from_MM.SS_source",
        "record_origin": "historical_box_score_supplement",
        "source": source["url"], "retrieved_at": source["retrieved_at"],
    })
    for field, raw_field in raw_columns.items():
        values = pd.to_numeric(missing[raw_field])
        require((values.ge(0) & values.mod(1).eq(0)).all(), "Invalid supplemental shooting counts")
        supplement[field] = values.astype(int)
    require(supplement.pts.eq(2 * supplement.fgm + supplement.fg3m + supplement.ftm).all(), "Supplemental scoring identity failed")
    context_keys = ["game_id", "game_date", "team_id", "opponent_id"]
    checked = supplement.merge(team_games[context_keys], on=context_keys, how="left", validate="many_to_one", indicator=True)
    require(checked._merge.eq("both").all(), "Supplemental game context does not match schedule")
    combined = pd.concat([player_games, supplement[player_games.columns]], ignore_index=True)
    unique(combined, ["game_id", "player_id"], "Supplemented player games")
    archive_games = set(selected.gameId)
    report = {
        "supplemental_appearances": len(supplement),
        "supplemental_with_shooting_opportunities": int((supplement.fga + supplement.fta).gt(0).sum()),
        "zero_minutes_excluded_from_archive": int(numeric_minutes.eq(0).sum()),
        "blank_minutes_excluded_from_archive": int(numeric_minutes.isna().sum()),
        "regular_season_games_missing_from_archive": sorted(set(team_games.game_id) - archive_games),
        "shooting_count_discrepancies": discrepancies,
    }
    LOG.info("Restored %s short appearances (%s with shooting opportunities); %s field discrepancies resolved using official reports",
             len(supplement), report["supplemental_with_shooting_opportunities"], len(discrepancies))
    return combined, report


def audit_scores(player_games, team_games, games):
    totals = player_games.groupby(["game_id", "team_id"]).pts.sum()
    archive = games.copy()
    archive["gameId"] = archive.gameId.str.zfill(10)
    archive = archive[archive.gameId.isin(team_games.game_id)]
    checked, unavailable = 0, []
    for row in archive.itertuples():
        for team, score in [(row.hometeamId, row.homeScore), (row.awayteamId, row.awayScore)]:
            if not score or float(score) == 0:
                unavailable.append({"game_id": row.gameId, "team_id": team, "reason": "archive_score_missing_or_zero_placeholder"})
                continue
            require(int(totals.loc[(row.gameId, team)]) == int(float(score)), f"Player scoring does not sum to team score: {row.gameId} {team}")
            checked += 1
    missing_games = sorted(set(team_games.game_id) - set(archive.gameId))
    return {"team_scores_checked_and_matched": checked, "unavailable_team_scores": unavailable,
            "games_missing_from_score_archive": missing_games}


def normalize_players(raw: pd.DataFrame, source: dict, player_ids: set[str]) -> pd.DataFrame:
    check_columns(raw, ["personId", "firstName", "lastName", "birthDate", "guard", "forward", "center"], "Player biographies")
    frame = raw[raw.personId.isin(player_ids)].copy()
    unique(frame, ["personId"], "Player biographies")
    require(set(frame.personId) == player_ids, f"Missing biographies: {sorted(player_ids - set(frame.personId))}")
    result = pd.DataFrame({
        "player_id": frame.personId,
        "player_name": (frame.firstName + " " + frame.lastName).str.strip(),
        "birth_date": pd.to_datetime(frame.birthDate, format="%Y-%m-%d", errors="raise").dt.strftime("%Y-%m-%d"),
    })
    for role in ["guard", "forward", "center"]:
        values = pd.to_numeric(frame[role], errors="raise")
        require(values.isin([0, 1]).all(), f"Invalid role flag: {role}")
        result[role + "_raw"] = values.astype(int)
    # The archive supplies role flags, not an ordered position string. Preserve
    # the flags and label this constructed combination explicitly.
    result["position_raw"] = result.apply(
        lambda r: "-".join(role.title() for role in ["guard", "forward", "center"] if r[role + "_raw"] == 1), axis=1
    )
    require(result.position_raw.ne("").all(), "Missing position flags")
    result["position_source_format"] = "combination_of_guard_forward_center_flags"
    result["source"] = source["url"]
    result["retrieved_at"] = source["retrieved_at"]
    return result.sort_values("player_id").reset_index(drop=True)


def add_schedule_features(team_games: pd.DataFrame) -> pd.DataFrame:
    """Compute rest on the full team calendar, never on filtered player appearances."""
    frame = team_games.sort_values(["season", "team_id", "game_date"]).copy()
    dates = pd.to_datetime(frame.game_date, format="%Y-%m-%d")
    previous = dates.groupby([frame.season, frame.team_id]).shift(1)
    frame["previous_team_game_date"] = previous.dt.strftime("%Y-%m-%d")
    frame["days_since_team_game"] = (dates - previous).dt.days.astype("Int64")
    frame["rest_days"] = frame.days_since_team_game - 1
    frame["season_opener"] = previous.isna().astype(int)
    frame["back_to_back"] = frame.days_since_team_game.eq(1).fillna(False).astype(int)
    # Openers have known B2B=0 and undefined previous regular-season rest interval.
    require(frame.days_since_team_game.dropna().gt(0).all(), "Nonpositive interval between team games")
    return frame


def build_analysis(players: pd.DataFrame, team_games: pd.DataFrame, player_games: pd.DataFrame, age_center: float = 28.0) -> pd.DataFrame:
    context = add_schedule_features(team_games)
    fields = ["game_id", "team_id", "home", "previous_team_game_date", "days_since_team_game",
              "rest_days", "season_opener", "back_to_back", "game_date_method"]
    result = player_games.merge(context[fields], on=["game_id", "team_id"], how="left", validate="many_to_one", indicator=True)
    require(result._merge.eq("both").all(), "Unmatched team-game context")
    result = result.drop(columns="_merge")
    bio = players.drop(columns="player_name").rename(columns={"source": "player_bio_source", "retrieved_at": "player_bio_retrieved_at"})
    result = result.merge(bio, on="player_id", how="left", validate="many_to_one", indicator=True)
    require(result._merge.eq("both").all(), "Unmatched player biography")
    result = result.drop(columns="_merge").rename(columns={"source": "player_game_source", "retrieved_at": "player_game_retrieved_at"})
    require(len(result) == len(player_games), "A merge changed the player-game row count")
    dates = pd.to_datetime(result.game_date)
    births = pd.to_datetime(result.birth_date)
    require(births.notna().all(), "Missing birth dates")
    result["age_years"] = (dates - births).dt.days / 365.2425
    require(result.age_years.between(17, 50).all(), "Implausible game-date age")
    result["age_centered"] = result.age_years - age_center
    # Explicit precedence for hybrid flags; not an inference about minutes by role.
    result["position_group"] = result.position_raw.str.split("-").str[0].map({"Guard": "G", "Forward": "F", "Center": "C"})
    require(result.position_group.notna().all(), "Unmapped position")
    result["position_hybrid"] = result.position_raw.str.contains("-").astype(int)
    result["shooting_opportunities"] = result.fga + 0.44 * result.fta
    result["valid_ts"] = result.shooting_opportunities.gt(0).astype(int)
    result["ts_pct"] = result.pts.div(2 * result.shooting_opportunities.where(result.valid_ts.eq(1)))
    result["age_x_b2b"] = result.age_centered * result.back_to_back
    result["analysis_eligible"] = result.valid_ts
    # Deliberately no minimum-minutes/attempts cut and no clipping of TS > 1.
    return result.sort_values(["season", "game_date", "game_id", "team_id", "player_id"]).reset_index(drop=True)


def quality_report(players, team_games, player_games, analysis, corrections, exclusions, age_center):
    report = {
        "status": "passed", "created_at": utc_now(), "age_center": age_center,
        "players": len(players), "team_games": len(team_games), "player_games": len(player_games),
        "analysis_rows": len(analysis), "analysis_eligible_rows": int(analysis.analysis_eligible.sum()),
        "undefined_ts_rows": int(analysis.valid_ts.eq(0).sum()),
        "ts_above_one_rows": int(analysis.ts_pct.gt(1).sum()),
        "missing_birth_dates": int(analysis.birth_date.isna().sum()),
        "missing_position_group": int(analysis.position_group.isna().sum()),
        "duplicate_player_game_keys": int(analysis.duplicated(["game_id", "player_id"]).sum()),
        "season_summaries": {}, "schedule_corrections": corrections,
        "excluded_source_rows": exclusions,
        "checks": [
            "30 teams and 82 games per team per season", "1230 unique regular-season games per season",
            "paired home/away records and unique team-game keys", "no team plays twice on one date",
            "every team-game has player observations", "no duplicate player-game keys",
            "all player IDs have biographies and all joins preserve row count",
            "nonnegative integer shooting counts and scoring identity", "made shots do not exceed attempts",
            "rest calculated on complete schedules before shooting eligibility", "birth dates and game-date age present",
        ],
        "limitations": [
            "Third-party NBA-data snapshots; no live NBA Stats extraction or independent audit of every box score.",
            "Four 2024-25 games missing from the played-games archive are reconciled by a unique unmatched team pair in the player logs.",
            "Most minutes are whole-minute source values; supplemental short appearances use converted MM.SS values. See minutes_precision.",
            "Some zero-minute archive records have ambiguous participation; excluded and counted in box_score_audit. They have no shooting attempts.",
            "Positions are biography snapshot flags, not historical game-specific roles; hybrid grouping uses G then F then C precedence.",
            "Appearances only; no complete roster/DNP/injury table. Missing appearances are not coded as zero-efficiency games.",
            "Known season openers have back_to_back=0, with previous date and rest interval missing.",
        ],
    }
    for season in SEASONS:
        sub = analysis[analysis.season.eq(season)]
        teams = team_games[team_games.season.eq(season)]
        context = add_schedule_features(teams)
        bands = pd.cut(sub.age_years, [0, 25, 30, 35, 100], right=False, labels=["under_25", "25_to_29", "30_to_34", "35_plus"])
        counts = []
        for band in bands.cat.categories:
            for b2b in [0, 1]:
                segment = sub[(bands == band) & sub.back_to_back.eq(b2b) & sub.valid_ts.eq(1)]
                counts.append({"age_band": band, "back_to_back": b2b,
                               "player_games": len(segment), "distinct_players": segment.player_id.nunique()})
        report["season_summaries"][season] = {
            "games": teams.game_id.nunique(), "team_games": len(teams),
            "players": sub.player_id.nunique(), "player_games": len(sub),
            "valid_ts_rows": int(sub.valid_ts.sum()), "b2b_team_games": int(context.back_to_back.sum()),
            "b2b_player_games": int(sub.back_to_back.sum()),
            "first_game_date": sub.game_date.min(), "last_game_date": sub.game_date.max(),
            "team_game_counts": teams.groupby("team_abbreviation").size().to_dict(),
            "age_coverage_valid_ts_only": counts,
        }
    return report


def run(output_dir: Path, offline: bool, age_center: float) -> None:
    csv_dir = output_dir / "csv"
    reports_dir = output_dir / "reports"
    csv_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    downloads = Downloads(output_dir / "source_cache", offline=offline)
    games, games_source = downloads.kaggle("Games.csv")
    bios, bios_source = downloads.kaggle("Players.csv")
    team_frames, player_frames, corrections, exclusions = [], [], [], {}
    for season, (_, _, suffix) in SEASONS.items():
        LOG.info("Collecting %s", season)
        filename = f"NBA_players_game_log_{season}_as_of_{MIRROR_DATE}.csv"
        raw, source = downloads.csv(filename, f"{MIRROR_BASE}/{filename}")
        appearances, outside = normalize_player_log(raw, season, source)
        schedule, schedule_source = downloads.kaggle(f"LeagueSchedule{suffix}.csv")
        teams, fixes = reconcile_schedule(games, schedule, appearances, season, games_source, schedule_source)
        players, cup_rows = attach_game_ids(appearances, teams, schedule, season)
        team_frames.append(teams)
        player_frames.append(players)
        corrections.extend(fixes)
        exclusions[season] = {"outside_regular_season_dates": outside, "nba_cup_championship": cup_rows}
        LOG.info("%s: %s games, %s player appearances, %s schedule dates reconciled",
                 season, teams.game_id.nunique(), len(players), len(fixes))
    team_games = pd.concat(team_frames, ignore_index=True)
    player_games = pd.concat(player_frames, ignore_index=True).sort_values(["season", "game_date", "game_id", "player_id"])
    validate_team_games(team_games, list(SEASONS))
    unique(player_games, ["game_id", "player_id"], "Combined player games")
    archive, archive_source = downloads.player_statistics()
    player_games, box_score_audit = supplement_short_appearances(player_games, team_games, archive, archive_source)
    player_games = player_games.sort_values(["season", "game_date", "game_id", "player_id"])
    score_audit = audit_scores(player_games, team_games, games)
    players = normalize_players(bios, bios_source, set(player_games.player_id))
    analysis = build_analysis(players, team_games, player_games, age_center)
    report = quality_report(players, team_games, player_games, analysis, corrections, exclusions, age_center)
    report["box_score_audit"] = box_score_audit
    report["score_audit"] = score_audit
    outputs = {"players.csv": players, "team_games.csv": team_games,
               "player_games.csv": player_games, "analysis.csv": analysis}
    manifest = {
        "created_at": utc_now(), "seasons": list(SEASONS), "collection_mode": "pinned_public_snapshots",
        "mirror_commit": MIRROR_COMMIT, "kaggle_dataset_version": KAGGLE_VERSION,
        "age_center": age_center, "sources": list(downloads.sources.values()), "outputs": {},
    }
    # All season and join validation is complete before any final CSV is replaced.
    for filename, frame in outputs.items():
        path = csv_dir / filename
        temporary = path.with_name(filename + ".part")
        frame.to_csv(temporary, index=False, na_rep="", float_format="%.10g", lineterminator="\n")
        temporary.replace(path)
        manifest["outputs"][filename] = {"rows": len(frame), "columns": frame.columns.tolist(),
                                          "sha256": digest(path.read_bytes())}
        LOG.info("Saved %s: %s rows, %s columns", filename, len(frame), len(frame.columns))
    write_json(reports_dir / "quality_report.json", report)
    write_json(reports_dir / "collection_manifest.json", manifest)
    LOG.info("COMPLETE: %s players; %s appearances; %s usable TS observations",
             len(players), len(analysis), report["analysis_eligible_rows"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Data root containing csv/, reports/, and source_cache/ (default: parent of scripts/)")
    parser.add_argument("--offline", action="store_true", help="Rebuild only from checksum-verified cached source files")
    parser.add_argument("--age-center", type=float, default=28.0)
    parser.add_argument("--quiet", action="store_true", help="INFO logging instead of default DEBUG logging")
    args = parser.parse_args()
    require(math.isfinite(args.age_center), "Age center must be finite")
    reports_dir = args.output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO if args.quiet else logging.DEBUG,
                        format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(reports_dir / "collection.log", encoding="utf-8")])
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    try:
        run(args.output_dir, args.offline, args.age_center)
    except Exception:
        LOG.exception("Collection failed; do not use incomplete results. Inspect reports/collection.log.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
