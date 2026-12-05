# Back-to-Back Scheduling, Age, and NBA Shooting Efficiency

STAT 139 final project, Fall 2026. Group members: Cecilia Zheng, Charles Wang,
Wyett Zeng, Tom Shan, and Chris Chen. Names are listed for group identification;
this repository does not designate a first author or rank contributions.

We study whether NBA players' true shooting percentage (TS) differs on the second
day of a team back-to-back, and whether that association varies with age. The
analysis covers the 2024–25 and 2025–26 regular seasons: 50,491 eligible shooting
appearances, 684 players, and 2,460 games. Results describe observational
associations among players who participated and attempted a shot or free throw.

## Start here

- **Final paper:** [PDF](milestone5/paper/main.pdf) and [editable LaTeX](milestone5/paper/main.tex).
- **Final analysis:** [R entry point](milestone5/analysis.R) and [reproduction guide](milestone5/README.md).
- **Results:** [model coefficients](milestone5/outputs/coefficients.csv), [joint tests](milestone5/outputs/wald_tests.csv), [age contrasts](milestone5/outputs/age_contrasts.csv), and [figures](milestone5/outputs/figures/).
- **中文交接：** [给组员的简短说明](milestone5/HANDOFF_ZH.txt)和[详细修改说明](milestone5/CHANGES_ZH.txt)。
- **Overleaf:** [editable project](https://www.overleaf.com/project/6b1481a152a097481dc0219a).

## Reproduce the final analysis

Requires R and the `sandwich` package. From the repository root:

```r
install.packages("sandwich") # only if not already installed
```

```sh
Rscript milestone5/analysis.R
```

The script also works using its absolute path from another directory. It reads
`data/csv/analysis.csv` and `data/csv/model_data.csv`, reuses the validation and
proposal-model functions in `milestone3/analysis.R`, and writes results under
`milestone5/outputs/` and LaTeX tables under `milestone5/paper/tables/`. It does
not modify source data and needs no live data download. Executed package versions
are recorded in [sessionInfo.txt](milestone5/outputs/sessionInfo.txt).

To compile the paper after running the analysis:

```sh
cd milestone5/paper
tectonic main.tex
```

A standard TeX installation can instead run `pdflatex main.tex`, `bibtex main`,
and `pdflatex main.tex` twice. The first Tectonic build may download standard
TeX packages. A compiled PDF is included.

## Main findings

The season-adjusted additive model estimates a back-to-back difference of
−0.637 TS percentage points (95% CI [−1.260, −0.014]). In the linear age-interaction
model, the age-28 contrast is −0.588 points and its interval includes zero; the
age interaction has p = 0.675. A quadratic age extension improves the mean
structure, but the joint test of age-dependent scheduling differences remains
inconclusive (p = 0.118). Opportunity weighting attenuates the estimate.

Low-volume appearances have much greater residual variability. Some results depend
on the mean specification and weighting. Aggressive outcome-based Cook-threshold
trimming reverses the contrast and is reported as a stress test, not a preferred
cleaning rule. The results do not establish causal fatigue effects or justify an
age-specific rest recommendation.

## What changed from Milestone 3 to Milestone 5

The earlier work already supplied the data collector, preparation notebook, EDA,
additive and age-interaction regressions, player/game-clustered uncertainty, season
sensitivity, and preliminary diagnostics. Those files are retained unchanged.
Milestone 5 adds the following in `milestone5/`:

1. **Complete paper:** abstract, literature-supported motivation, Data/EDA,
   Methods, Results, Conclusion/Discussion, references, and a diagnostic appendix.
   The official sports-journal template is adapted to a quieter course-paper
   presentation, with all group names on the first page and page numbers only.
2. **Verified literature:** three studies on rest, scheduling, or age-specific
   performance, plus a methods citation for multiway clustering. The age-specific
   study is explicitly identified as a preprint. Verification notes are in
   [audit/literature_verification.txt](milestone5/audit/literature_verification.txt).
3. **Correlation analysis:** Pearson and Spearman matrices, a correlation figure,
   and design-matrix VIF diagnostics; correlations are descriptive.
4. **Consistent main models:** M1/M2 preserve the proposal's additive and linear
   age-interaction structures while including season in both, because the realized
   dataset spans two seasons. Original non-season-adjusted results are reproduced.
5. **Justified complexity check:** M3 adds age squared and its scheduling
   interaction. Clustered joint Wald tests distinguish age curvature from actual
   age modification of scheduling differences.
6. **Expanded assumption assessment:** existence, mean structure/linearity,
   heteroscedasticity, normal Q–Q behavior, within-player residual dependence,
   leverage, Cook's distance, and collinearity. These are interpreted as evidence
   and limitations, not a checklist declaring every assumption satisfied.
7. **Sensitivity analyses:** opportunity-weighted least squares, at least five
   shooting opportunities, excluding season openers or hybrid positions,
   team/opponent adjustment, and the explicitly qualified influence stress test.
8. **Reproducible outputs:** one R entry point, coefficient/fit/contrast/test CSVs,
   generated LaTeX tables, diagnostic figures, input checksums and session details.
9. **Requirement and course-method audit:** links each analysis choice to the
   supplied guidance and lecture topics. Exact two-way clustering is an inherited
   extension supported by a methods reference, not claimed to be explicitly taught
   in the slides.
10. **Team documentation:** Chinese handoff, detailed change explanation, online
    file locations, and final review priorities, separate from the paper itself.

## Data and repository layout

- `data/csv/`: prepared inputs; `players.csv` contains biographies,
  `team_games.csv` the full team calendar, `player_games.csv` recorded appearances,
  `analysis.csv` the merged data, and `model_data.csv` complete model variables.
- `data/scripts/` and `data/reports/`: collector, existing tests, provenance
  manifests, and quality reports. See [data/README.md](data/README.md).
- `EDA_milestone3/`: original preparation script and executed EDA notebook.
- `milestone3/`: earlier R/Rmd analysis, outputs, and [earlier PDF](milestone3/milestone3_report.pdf).
- `milestone5/`: final paper, analysis, outputs, audit, and handoff.
- `project_requirements/`: supplied final-project guidelines.
- `miletone_doc/`: original proposal document (historical folder spelling retained).

The sources are fixed public NBA-derived archives, not a new live NBA API
extraction. TS is stored as a proportion; reported differences use percentage
points. Zero-opportunity appearances have undefined TS and are excluded; valid TS
values above 100% are retained. Back-to-back status follows the team's calendar,
even when a player skipped the preceding game.

## Validation and interpretation limits

The four collected CSVs match their original manifest SHA-256 values. The analysis
validates every prepared model column, keys, TS and age calculations, and schedule
exposure. An independent execution from another directory reproduced all 23 result
CSVs byte-for-byte. All seven existing collector tests passed. The paper was
compiled and visually checked; the final formatting pass changes presentation only.

Inference uses player/game-clustered HC1 covariance, cluster-count corrections,
and approximate finite-cluster t/Wald tests. Clustering does not cure omitted
variables, participation selection, a misspecified conditional mean, or every form
of cross-game team dependence. WLS changes the weighting target. Exploratory
model comparisons and sensitivity results are not independent confirmatory tests.
Original large source archives and manual scorer-report reconciliation were not
redownloaded/repeated in the final-paper work. See the [verification record](milestone5/audit/verification.txt).

## Course submission

The supplied [final-project guidelines](project_requirements/final_project_2026_instruction.pdf)
require the **paper PDF and source R code on Gradescope**. They do not explicitly
require submitting a GitHub repository link, and a repository link alone does not
replace those deliverables. The final upload fields in Gradescope should be
checked by the submitting group member.

For a self-contained code submission, include `milestone5/analysis.R`,
`milestone3/analysis.R`, `data/csv/analysis.csv`, `data/csv/model_data.csv`, and the
reproduction instructions. The repository provides the full supporting record.
A grader will see this README if it is included in the uploaded archive or if the
repository is supplied and opened; uploading only the PDF and R files does not
automatically expose the repository README. The team also completes the required
work-attribution form.
