# STAT 139 Final Project

Data files in `data/csv/`:

- `players.csv`: Player biographies and positions.
- `team_games.csv`: Team schedules and home/away information, one row per team-game.
- `player_games.csv`: Player statistics, one row per game appearance.
- `analysis.csv`: Merged player-game data with age, back-to-back status, and shooting efficiency.
- `model_data.csv`: Training-ready data with complete model variables (50,491 observations).

`EDA_milestone3/` with a data-preparation script and an executed EDA notebook.

## Milestone 3 report

The standalone report is in `output/pdf/milestone3_report.pdf`. Its R Markdown source,
analysis code, generated results, and reproduction instructions are in `milestone3/`.
It includes the required EDA, fitted additive and age-interaction models, player/game-
clustered confidence intervals, a season sensitivity analysis, and diagnostics.

From the project root, render with `Rscript milestone3/render_report.R`.

## Final paper (Milestone 5)

See [milestone5/README.md](milestone5/README.md) for the complete journal-style
paper, reproducible R analysis, diagnostics, literature verification and teammate
handoff. The original data and Milestone 3 work are retained.
