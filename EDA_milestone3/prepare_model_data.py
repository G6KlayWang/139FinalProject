"""Prepare player-game data for the two regression models in the proposal.

Run from the project root: python3 EDA_milestone3/prepare_model_data.py
TS% is a proportion; age is centered at 28 years. No model is fitted here.
"""

import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd


FOLDER = Path(__file__).resolve().parent
DEFAULT_INPUT = FOLDER.parent / "data" / "csv" / "analysis.csv"
AGE_CENTER = 28
ID_COLUMNS = ["game_id", "player_id", "team_id", "opponent_id"]
MODEL_COLUMNS = ["ts_pct", "back_to_back", "age_centered", "home", "position"]

# C() treats position as categorical. Guards are the reference category.
BASELINE_FORMULA = (
    'ts_pct ~ back_to_back + age_centered + home + C(position, Treatment(reference="G"))'
)
EXPANDED_FORMULA = (
    'ts_pct ~ back_to_back * age_centered + home + C(position, Treatment(reference="G"))'
)


def load_data(path=DEFAULT_INPUT):
    """Read identifiers as text so game IDs keep their leading zeros."""
    data = pd.read_csv(path, dtype={column: "string" for column in ID_COLUMNS})
    logging.info("Read %s rows from %s", f"{len(data):,}", path)
    return data


def prepare_model_data(raw):
    """Return complete model rows and a sequential record of exclusions."""
    data = raw.copy()
    required = ID_COLUMNS + [
        "season", "game_date", "birth_date", "player_name", "team_abbreviation",
        "pts", "fga", "fta", "minutes", "home", "back_to_back", "position_group",
        "position_hybrid", "season_opener", "days_since_team_game", "rest_days",
    ]
    missing_columns = sorted(set(required) - set(data.columns))
    if missing_columns:
        raise ValueError(f"Missing columns: {missing_columns}")
    if data[ID_COLUMNS].isna().any().any():
        raise ValueError("Player, game, team, and opponent IDs must not be missing.")
    if data.duplicated(["game_id", "player_id"]).any():
        raise ValueError("Each player-game pair must appear only once.")

    for column in ["pts", "fga", "fta", "minutes"]:
        if (data[column].dropna() < 0).any():
            raise ValueError(f"Negative values found in {column}.")
    for column in ["home", "back_to_back", "season_opener", "position_hybrid"]:
        if not data[column].dropna().isin([0, 1]).all():
            raise ValueError(f"{column} must contain only 0, 1, or missing values.")
    if not data["position_group"].dropna().isin(["G", "F", "C"]).all():
        raise ValueError("Position must be G, F, C, or missing.")

    # Keep exposure from the complete team schedule, even if a player skipped a game.
    known_schedule = data["days_since_team_game"].notna()
    expected_b2b = data.loc[known_schedule, "days_since_team_game"].eq(1).astype(int)
    observed_b2b = data.loc[known_schedule, "back_to_back"]
    if (observed_b2b.notna() & observed_b2b.ne(expected_b2b)).any():
        raise ValueError("Back-to-back status disagrees with the team schedule.")

    game_date = pd.to_datetime(data["game_date"], errors="raise")
    birth_date = pd.to_datetime(data["birth_date"], errors="raise")
    data["age_years"] = (game_date - birth_date).dt.days / 365.2425
    data["age_centered"] = data["age_years"] - AGE_CENTER
    data["age_x_b2b"] = data["age_centered"] * data["back_to_back"]
    data["shooting_opportunities"] = data["fga"] + 0.44 * data["fta"]
    denominator = 2 * data["shooting_opportunities"]
    data["ts_pct"] = data["pts"] / denominator.where(denominator > 0)
    data["position"] = data["position_group"]

    # Check agreement with the collector, allowing for CSV rounding.
    for column in ["age_years", "age_centered", "age_x_b2b", "shooting_opportunities", "ts_pct"]:
        if column in raw and not np.allclose(
            data[column], raw[column], rtol=1e-7, atol=1e-8, equal_nan=True
        ):
            raise ValueError(f"Recalculated {column} disagrees with the source CSV.")

    numeric = data[["ts_pct", "age_years", "age_centered", "age_x_b2b"]]
    if np.isinf(numeric.to_numpy()).any():
        raise ValueError("Infinite model values found; inspect the source data.")

    # Exclude undefined outcomes first, then incomplete required predictors.
    has_response = data["ts_pct"].notna()
    complete_model = data[MODEL_COLUMNS].notna().all(axis=1)
    keep = has_response & complete_model
    flow = pd.DataFrame({
        "step": ["Original player-game rows", "After excluding undefined TS%", "Complete model rows"],
        "rows_remaining": [len(data), int(has_response.sum()), int(keep.sum())],
        "rows_removed": [0, int((~has_response).sum()), int((has_response & ~complete_model).sum())],
    })
    columns = [
        "season", "game_id", "game_date", "player_id", "player_name", "team_id",
        "opponent_id", "team_abbreviation", "ts_pct", "back_to_back", "age_years",
        "age_centered", "home", "position", "age_x_b2b", "minutes", "pts", "fga",
        "fta", "shooting_opportunities", "rest_days", "season_opener", "position_hybrid",
    ]
    model_data = data.loc[keep, columns].reset_index(drop=True)
    if model_data.empty:
        raise ValueError("No complete observations remain for the proposed models.")
    logging.info("Prepared %s model rows; removed %s rows", f"{len(model_data):,}", f"{len(data) - len(model_data):,}")
    logging.debug("Row exclusions:\n%s", flow.to_string(index=False))
    return model_data, flow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=FOLDER / "outputs")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s: %(message)s")
    model_data, flow = prepare_model_data(load_data(args.input))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    model_data.to_csv(args.output_dir / "model_data.csv", index=False)
    flow.to_csv(args.output_dir / "sample_flow.csv", index=False)
    logging.info("Saved model_data.csv and sample_flow.csv in %s", args.output_dir)


if __name__ == "__main__":
    main()
