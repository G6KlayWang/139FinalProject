"""Targeted checks for schedule exposure, undefined ratios, and safe joins.

Run from this directory: python3 -m unittest -v test_collect_nba.py
The full collector separately validates actual downloaded season coverage.
"""

import unittest

import pandas as pd

from collect_nba import add_schedule_features, build_analysis, normalize_player_log


def fixtures():
    players = pd.DataFrame([{
        "player_id": "p1", "player_name": "Example", "birth_date": "2000-10-23",
        "position_raw": "Guard-Forward", "source": "fixture", "retrieved_at": "fixture",
    }])
    team_games = pd.DataFrame([
        {"season": "2024-25", "game_id": "g1", "team_id": "t1", "game_date": "2024-10-22", "home": 1, "game_date_method": "fixture"},
        {"season": "2024-25", "game_id": "g2", "team_id": "t1", "game_date": "2024-10-23", "home": 0, "game_date_method": "fixture"},
        {"season": "2024-25", "game_id": "g3", "team_id": "t1", "game_date": "2024-10-25", "home": 1, "game_date_method": "fixture"},
    ])
    # The player missed g1. Exposure must still be B2B in g2.
    appearances = pd.DataFrame([
        {"season": "2024-25", "game_id": "g2", "game_date": "2024-10-23", "team_id": "t1", "player_id": "p1", "pts": 3, "fga": 1, "fta": 0},
        {"season": "2024-25", "game_id": "g3", "game_date": "2024-10-25", "team_id": "t1", "player_id": "p1", "pts": 0, "fga": 0, "fta": 0},
    ])
    return players, team_games, appearances


class CollectorTests(unittest.TestCase):
    def test_b2b_uses_team_schedule_even_if_player_missed_previous_game(self):
        result = build_analysis(*fixtures()).set_index("game_id")
        self.assertEqual(result.loc["g2", "back_to_back"], 1)
        self.assertEqual(result.loc["g2", "rest_days"], 0)
        self.assertEqual(result.loc["g3", "back_to_back"], 0)
        self.assertEqual(result.loc["g3", "rest_days"], 1)

    def test_ts_above_one_preserved_and_no_attempts_remain_missing(self):
        result = build_analysis(*fixtures()).set_index("game_id")
        self.assertAlmostEqual(result.loc["g2", "ts_pct"], 1.5)
        self.assertTrue(pd.isna(result.loc["g3", "ts_pct"]))
        self.assertEqual(result.loc["g3", "analysis_eligible"], 0)
        self.assertEqual(len(result), 2)

    def test_free_throw_only_game_has_defined_ts(self):
        players, teams, games = fixtures()
        games.loc[0, ["pts", "fga", "fta"]] = [2, 0, 2]
        result = build_analysis(players, teams, games)
        self.assertAlmostEqual(result.iloc[0].ts_pct, 2 / (2 * .44 * 2))

    def test_calendar_sorting_and_season_boundary(self):
        _, teams, _ = fixtures()
        opener = teams.iloc[[0]].copy()
        opener["season"], opener["game_id"], opener["game_date"] = "2025-26", "g4", "2025-10-21"
        result = add_schedule_features(pd.concat([opener, teams.iloc[::-1]], ignore_index=True)).set_index("game_id")
        self.assertEqual(result.loc["g2", "days_since_team_game"], 1)
        for game in ["g1", "g4"]:
            self.assertEqual(result.loc[game, "season_opener"], 1)
            self.assertEqual(result.loc[game, "back_to_back"], 0)
            self.assertTrue(pd.isna(result.loc[game, "rest_days"]))

    def test_duplicate_join_keys_are_rejected(self):
        players, teams, games = fixtures()
        with self.assertRaises(pd.errors.MergeError):
            build_analysis(pd.concat([players, players]), teams, games)
        with self.assertRaisesRegex(ValueError, "Nonpositive interval"):
            build_analysis(players, pd.concat([teams, teams.iloc[[1]]]), games)

    def test_age_changes_with_game_date_and_centers_at_requested_value(self):
        result = build_analysis(*fixtures(), age_center=25).set_index("game_id")
        self.assertAlmostEqual(result.loc["g3", "age_years"] - result.loc["g2", "age_years"], 2 / 365.2425)
        self.assertAlmostEqual(result.loc["g2", "age_centered"], result.loc["g2", "age_years"] - 25)
        self.assertEqual(result.loc["g2", "position_group"], "G")

    def test_invalid_shooting_counts_are_rejected(self):
        raw = pd.DataFrame([{
            "Date": "2024-10-22", "Player": "Example", "ID": "p1", "Team": "BOS", "Opp": "NYK",
            "Pos": "G", "Season": "2024-25", "Minutes": "10", "Points": "2", "FGA": "0",
            "FGM": "1", "3PM": "0", "3PA": "0", "FTA": "0", "FTM": "0",
        }])
        with self.assertRaisesRegex(ValueError, "Makes exceed attempts"):
            normalize_player_log(raw, "2024-25", {"url": "fixture", "retrieved_at": "fixture"})


if __name__ == "__main__":
    unittest.main()
