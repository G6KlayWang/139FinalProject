# Back-to-Back Scheduling, Age, and NBA Shooting Efficiency

An observational analysis of NBA shooting efficiency and consecutive-day game
scheduling, completed for STAT 139, Fall 2026.

**Authors:** Cecilia Zheng, Charles Wang, Wyett Zeng, Tom Shan, and Chris Chen.

## Research question

Is playing on the second day of a team back-to-back associated with lower true
shooting percentage (TS), and does that association vary with player age?

The study includes 50,491 eligible appearances from 684 players in 2,460 games
across the 2024–25 and 2025–26 NBA regular seasons.

## Paper and results

- [Final paper](milestone5/paper/main.pdf)
- [LaTeX source and bibliography](milestone5/paper/)
- [Analysis code](milestone5/analysis.R)
- [Model estimates and diagnostic outputs](milestone5/outputs/)
- [Detailed reproduction instructions](milestone5/README.md)

The additive model estimates a back-to-back difference of −0.637 TS percentage
points (95% CI [−1.260, −0.014]). The linear age interaction is inconclusive
(p = 0.675), as is the joint age-interaction test in the quadratic model
(p = 0.118). Opportunity weighting attenuates the estimated difference.

The findings describe associations among observed shooting appearances. They do
not establish causal fatigue effects or support an age-specific rest recommendation.
The paper discusses heteroscedasticity, functional-form sensitivity, participation
selection, and the limits of clustered inference.

## Data

Inputs are pinned public NBA-derived game-log and historical box-score archives.
Source versions, retrieval dates, checksums, variable definitions, and reconciliation
procedures are documented in [data/README.md](data/README.md) and
[data/reports/](data/reports/).

Each observation represents a player appearance. TS is calculated as
`PTS / (2 * (FGA + 0.44 * FTA))` and stored as a proportion. Appearances without
shooting opportunities have undefined TS and are excluded from the regression;
valid TS values above 100% are retained. Back-to-back exposure is constructed
from the full team calendar, including games the player did not attend.

## Methods

The analysis uses additive and age-interaction linear regressions adjusted for
home status, position, and season. A quadratic age extension assesses curvature.
Standard errors are clustered by player and game. Further analyses include
Pearson and Spearman correlations, regression diagnostics, opportunity-weighted
least squares, and sensitivity to shooting volume, season openers, position
classification, team/opponent adjustment, and influential observations.

## Reproduce the analysis

Requires R and the `sandwich` package. Install the package if needed:

```r
install.packages("sandwich")
```

From the repository root:

```sh
Rscript milestone5/analysis.R
```

The script reads the committed prepared CSVs and generates numerical results,
figures, and LaTeX tables. No data download is required. Package versions are
recorded in [sessionInfo.txt](milestone5/outputs/sessionInfo.txt).

To rebuild the paper with Tectonic:

```sh
cd milestone5/paper
tectonic main.tex
```

The first Tectonic build may download standard TeX packages. A compiled PDF is
included. Alternative compilation commands and statistical conventions are in
[milestone5/README.md](milestone5/README.md).

## Repository structure

- `data/`: prepared CSVs, source provenance, collection scripts, and data tests.
- `EDA_milestone3/`: data preparation and exploratory analysis notebook.
- `milestone3/`: preliminary regression analysis and report.
- `milestone5/`: final analysis, generated outputs, and paper sources.
- `project_requirements/`: course project guidelines.
- `miletone_doc/`: original project proposal.
