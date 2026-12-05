# Milestone 5: final paper and reproducible analysis

`paper/main.pdf` is the complete teammate-review manuscript. `paper/main.tex`,
`paper/references.bib`, the official journal style, and generated table/figure
inputs are its editable sources. `HANDOFF_ZH.txt` and `CHANGES_ZH.txt` explain
review priorities separately from the scientific paper.

## Reproduce the analysis

From the repository root, with R and the `sandwich` package installed:

```sh
Rscript milestone5/analysis.R
```

The command also works using the script's absolute path from another directory.
The script reads the existing `data/csv/analysis.csv` and `model_data.csv`, calls
`milestone3/analysis.R` for input validation and proposal-model reproduction,
and writes new results only under `milestone5/`. No network access is needed.
The analysis uses base/recommended R plus `sandwich` (executed with R and package
versions recorded in `outputs/sessionInfo.txt`). Install if needed:

```r
install.packages("sandwich")
```

## Rebuild the PDF

```sh
cd milestone5/paper
tectonic main.tex
```

A standard TeX installation can instead run `pdflatex main.tex`, `bibtex main`,
then `pdflatex main.tex` twice. Missing standard TeX packages must be installed.
The first Tectonic build needs network access to populate its package cache.
The provided PDF is already compiled.

The manuscript adapts the official Journal of Quantitative Analysis in Sports /
De Gruyter LaTeX template. `template/` retains its original style and example,
with provenance in `audit/requirements_and_methods.txt`. It uses the template's
single-column layout and author-year citations. Author running heads and the
Research Article label are removed; all group names remain on the first page,
with page numbers only on subsequent pages. Figures are included inline. This is a course
paper, with no invented DOI, acceptance dates, or journal publication claim.

## Analysis conventions

- M1/M2 retain the proposal's additive/linear-interaction structures plus season.
- M3 adds age squared and its back-to-back interaction as an exploratory check.
- All model coefficient CSVs use the original TS proportion scale. Paper tables
  convert coefficients and confidence intervals to percentage points.
- Player/game clustered HC1 covariance: `cadjust=TRUE`, `multi0=FALSE`, `fix=FALSE`.
  Degrees of freedom are `min(player clusters, game clusters)-1` in each sample.
- Wald tests compare restrictions using clustered covariance, not IID ANOVA.
- WLS weights are `FGA + 0.44 FTA`. Its target differs from unweighted OLS.
- Correlations are descriptive; no IID correlation tests are reported.
- Cook-threshold deletion is a deliberately outcome-selected stress test, not
  a preferred analysis. Its positive result is explicitly disclosed, and its
  conditional confidence interval is not selection-adjusted.
- No model selection claim is based on cross-sample or OLS/WLS R-squared comparisons.
- Existing Milestone 3 files and source CSVs remain unchanged.

## Submission

Submit `paper/main.pdf` and the R sources on Gradescope as required by the
course. Include `milestone5/analysis.R`, `milestone3/analysis.R`, both prepared
input CSVs, and this README for an executable bundle. The repository/archive
also includes all generated tables, diagnostics, checksums, and session info.
The supplied guidelines require PDF and source R code, not explicitly a repository
link. A README is visible to a grader only if included in the uploaded archive or
if the repository is supplied and opened. The team checks the actual Gradescope
upload fields and completes the submission and contribution form.
