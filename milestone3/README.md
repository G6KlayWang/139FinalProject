# Milestone 3 report

Standalone EDA and preliminary regression report for HW9 Question 3. The report retains the submitted proposal's additive and age-interaction models, adds player/game-clustered uncertainty, and checks sensitivity to season adjustment.

The concise PDF retains the required data summaries, EDA visuals, hypotheses, and model specifications, plus fitted results and a brief discussion of checks and limitations. Auxiliary tables and full diagnostic/contrast functions remain in the analysis code and generated outputs rather than the report.

## Deliverables

- `../output/pdf/milestone3_report.pdf`: rendered report.
- `milestone3_report.Rmd`: report source with generated tables, figures, and numerical interpretations.
- `analysis.R`: data validation, EDA, model fits, clustered covariance estimates, contrasts, and diagnostics.
- `render_report.R`: rendering entry point.
- `outputs/`: generated CSV tables, PNG figures, input checksums, and `sessionInfo.txt`.

## Reproduce

Requires R, Pandoc, a working LaTeX installation, and the R packages `rmarkdown`, `knitr`, and `sandwich`. Install missing packages if needed:

```r
install.packages(c("rmarkdown", "knitr", "sandwich"))
```

From the project root:

```sh
Rscript milestone3/render_report.R
```

The script also works when invoked by its absolute path from another directory. In RStudio, opening the Rmd and clicking Knit will place a PDF next to the source; the rendering script uses the canonical `output/pdf/` destination.

To run only the analysis from the project root:

```r
source("milestone3/analysis.R")
a <- run_milestone_analysis(".")
```

Only the committed `data/csv/analysis.csv` and `data/csv/model_data.csv` are needed to reproduce the report. No downloads or raw-source cache are required. All prepared model columns are compared against the eligible rows of the merged data. Source files and the teammate's notebook are not modified.

## Statistical conventions

- TS is stored as a proportion; report coefficients and confidence intervals multiply it by 100 to give percentage points.
- Age is centered at 28; guards are the position reference. All four fits use the same 50,491 eligible appearances.
- OLS coefficients use `sandwich::vcovCL` with player and game clusters, `type = "HC1"`, `cadjust = TRUE`, `multi0 = FALSE`, and `fix = FALSE`. A check rejects non-positive-semidefinite covariance matrices rather than silently correcting them.
- Two-sided tests and 95% intervals use `min(number of players, number of games) - 1 = 683` degrees of freedom, an approximate finite-sample convention. No IID ANOVA F-test is used to assess the interaction.
- Age-specific contrasts use the full covariance between the back-to-back and interaction coefficients.
- Model CSV coefficient values remain in the original proportion scale. The report labels the converted percentage-point scale.
- The report distinguishes preliminary association estimates from causal effects, notes the limited R-squared, and documents remaining dependence and selection concerns.

The existing preparation script was independently run in memory during review and reproduced the committed model CSV within numeric serialization tolerance. SHA-256 hashes of the four original collected tables matched `data/reports/collection_manifest.json`. Each report render also records MD5 checksums for its two inputs and records the active R session.
