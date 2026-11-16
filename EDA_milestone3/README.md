# Milestone 3 EDA

Prepare the final NBA player-game CSV for the proposal's regression models and examine its data quality. The source file is `../data/csv/analysis.csv`; the original data are preserved.

## Run

From the project root:

```bash
python3 -m pip install -r EDA_milestone3/requirements.txt
python3 EDA_milestone3/prepare_model_data.py
python3 -m jupyterlab EDA_milestone3/EDA_milestone3.ipynb
```

Open the notebook and run all cells. It also works when launched from this folder. The notebook includes saved outputs, so the tables and plots can be viewed without rerunning it.

The script defaults to the project's final CSV regardless of the working directory. To use another compatible input or destination:

```bash
python3 EDA_milestone3/prepare_model_data.py --input path/to/analysis.csv --output-dir path/to/outputs
```

## Files

- `prepare_model_data.py`: checks identifiers and model inputs, recalculates model variables, and records exclusions.
- `EDA_milestone3.ipynb`: continuous/numeric and categorical summaries, missingness checks, plots, and interpretation.
- `outputs/model_data.csv`: one row per eligible player appearance, with model variables and identifiers.
- `outputs/sample_flow.csv`: sequential row counts and exclusions.
- Other `outputs/` CSVs: EDA tables for original appearances and the model sample.
- `outputs/` PNGs: the notebook's plots.

## Model definitions

The preparation script exports `BASELINE_FORMULA` and `EXPANDED_FORMULA`, suitable for a later statsmodels formula-based fit:

```python
baseline = 'ts_pct ~ back_to_back + age_centered + home + C(position, Treatment(reference="G"))'
expanded = 'ts_pct ~ back_to_back * age_centered + home + C(position, Treatment(reference="G"))'
```

Age is centered at 28 years; guards are the position reference. TS is a proportion, not a 0–100 percentage. The saved `age_x_b2b` column supports matrix-based fitting; do not add it to the expanded formula because `*` already constructs that interaction.

The script excludes undefined TS and missing required model predictors, retaining valid TS above 1 and low-attempt appearances. Structural missing rest days for season openers are allowed because rest days are not a predictor in the proposal. The original team-schedule exposure and G/F/C position convention are preserved.

This is a complete analysis sample, not a train/test split. Keep player and game IDs as text when loading the CSV, and use them to address dependence in later inference or validation. The notebook does not fit the proposed models or make causal claims.
