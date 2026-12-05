# Final analysis and paper

[Read the paper](paper/main.pdf). Its editable sources are
[main.tex](paper/main.tex), [references.bib](paper/references.bib), generated
[tables](paper/tables/), and [figures](outputs/figures/).

## Requirements

- R with the `sandwich` package.
- Tectonic, or a standard LaTeX installation with BibTeX, to rebuild the PDF.

Executed R and package versions are recorded in
[outputs/sessionInfo.txt](outputs/sessionInfo.txt).

## Run the analysis

From the repository root:

```sh
Rscript milestone5/analysis.R
```

The script also accepts invocation by its absolute path from another working
directory. It reads `data/csv/analysis.csv` and `data/csv/model_data.csv`, calls
validation functions in `milestone3/analysis.R`, and writes outputs under
`milestone5/outputs/` and `milestone5/paper/tables/`. Source data are not modified.
No network access is needed for the analysis.

## Compile the paper

```sh
cd milestone5/paper
tectonic main.tex
```

The first Tectonic build may download standard TeX packages. Alternatively, with
the required LaTeX packages installed:

```sh
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

The paper adapts the official Journal of Quantitative Analysis in Sports /
De Gruyter author template. The original template archive is retained in
[paper/template/](paper/template/).

## Outputs

- `coefficients.csv`: coefficient estimates, clustered uncertainty, and tests.
- `model_fit.csv`: sample sizes and descriptive fit statistics.
- `wald_tests.csv`: joint restrictions for the age extensions.
- `age_contrasts.csv`: age-specific back-to-back contrasts.
- `correlation_pearson.csv` and `correlation_spearman.csv`: descriptive correlations.
- `diagnostics.csv`, `design_vif.csv`, `residual_spread.csv`, and
  `variance_diagnostic.csv`: regression diagnostics.
- `figures/`: EDA, correlations, age contrasts, and diagnostic figures.
- `baseline/`: reproduced preliminary models, input checksums, and data summaries.

## Statistical conventions

- M1 is additive; M2 adds a linear age interaction; M3 adds age squared and its
  back-to-back interaction. All three include home status, position, and season.
- Coefficient CSVs use the original TS proportion scale. Paper tables multiply
  estimates and confidence intervals by 100 to report percentage-point differences.
- Player/game clustered HC1 covariance uses `cadjust=TRUE`, `multi0=FALSE`, and
  `fix=FALSE`. Each sample uses `min(player clusters, game clusters)-1` degrees
  of freedom for approximate t and Wald tests.
- Age-specific intervals use the full coefficient covariance and are pointwise.
- WLS weights are `FGA + 0.44 * FTA`; the weighted projection differs from
  the unweighted appearance-level target.
- Correlation matrices are descriptive, without independent-observation tests.
- Cook-threshold deletion is an outcome-selected stress test. Its intervals
  are not selection-adjusted and the fit is not used as preferred data cleaning.
- Fit statistics are compared descriptively on the same unweighted sample;
  cross-sample or OLS/WLS R-squared differences are not model-selection evidence.
