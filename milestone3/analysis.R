# Reproducible Milestone 3 analysis. No source data are modified.
# source("milestone3/analysis.R"); a <- run_milestone_analysis(".")

run_milestone_analysis <- function(project_root, output_dir = NULL) {
  if (!requireNamespace("sandwich", quietly = TRUE))
    stop("Install the sandwich package before running this analysis.")
  project_root <- normalizePath(project_root, mustWork = TRUE)
  if (is.null(output_dir)) output_dir <- file.path(project_root, "milestone3", "outputs")
  dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)
  read_data <- function(name) read.csv(
    file.path(project_root, "data", "csv", name),
    colClasses = c(game_id = "character", player_id = "character",
                  team_id = "character", opponent_id = "character"),
    stringsAsFactors = FALSE
  )
  raw <- read_data("analysis.csv")
  d <- read_data("model_data.csv")
  required <- c("ts_pct", "back_to_back", "age_centered", "home", "position")
  raw$position <- raw$position_group
  eligible <- complete.cases(raw[, required])
  expected <- raw[eligible, names(d)]
  stopifnot(nrow(d) == nrow(expected),
            !anyDuplicated(d[c("player_id", "game_id")]),
            !anyNA(d[, c(required, "player_id", "game_id")]))
  # Verify every committed model column against the eligible merged data.
  for (nm in names(d)) {
    if (is.numeric(d[[nm]])) {
      stopifnot(isTRUE(all.equal(d[[nm]], expected[[nm]],
                                tolerance = 1e-7, check.attributes = FALSE)))
    } else stopifnot(identical(d[[nm]], expected[[nm]]))
  }
  opportunities <- raw$fga + .44 * raw$fta
  ts <- ifelse(opportunities > 0, raw$pts / (2 * opportunities), NA_real_)
  age <- as.numeric(as.Date(raw$game_date) - as.Date(raw$birth_date)) / 365.2425
  stopifnot(isTRUE(all.equal(ts, raw$ts_pct, tolerance = 1e-7)),
            isTRUE(all.equal(age, raw$age_years, tolerance = 1e-7)),
            isTRUE(all.equal(age - 28, raw$age_centered, tolerance = 1e-7)),
            all(raw$back_to_back[raw$season_opener == 1] == 0))
  known <- !is.na(raw$days_since_team_game)
  stopifnot(all(raw$back_to_back[known] == as.integer(raw$days_since_team_game[known] == 1)))
  d$position <- factor(d$position, levels = c("G", "F", "C"))
  d$season <- factor(d$season, levels = c("2024-25", "2025-26"))

  flow <- data.frame(
    Stage = c("Recorded appearances", "Defined TS", "Complete model sample"),
    Appearances = c(nrow(raw), sum(!is.na(raw$ts_pct)), nrow(d)),
    Removed = c(0, sum(is.na(raw$ts_pct)), sum(!is.na(raw$ts_pct)) - nrow(d)),
    Players = c(length(unique(raw$player_id)),
                length(unique(raw$player_id[!is.na(raw$ts_pct)])), length(unique(d$player_id)))
  )
  numeric_vars <- c("ts_pct", "age_years", "age_centered", "age_x_b2b", "minutes",
                    "rest_days", "shooting_opportunities", "pts", "fga", "fta")
  numeric_summary <- function(x) do.call(rbind, lapply(numeric_vars, function(nm) {
    v <- x[[nm]]
    data.frame(variable = nm, missing = sum(is.na(v)), nonmissing = sum(!is.na(v)),
               mean = mean(v, na.rm = TRUE), median = median(v, na.rm = TRUE),
               sd = sd(v, na.rm = TRUE), IQR = IQR(v, na.rm = TRUE))
  }))
  categorical_vars <- c("back_to_back", "home", "position", "season", "team_abbreviation",
                         "season_opener", "position_hybrid")
  categorical_summary <- function(x, vars) do.call(rbind, lapply(vars, function(nm) {
    v <- as.character(x[[nm]])
    counts <- table(v, useNA = "ifany")
    data.frame(variable = nm, missing = sum(is.na(v)), nonmissing = sum(!is.na(v)),
               level = names(counts), count = as.integer(counts))
  }))
  numeric_raw <- numeric_summary(raw)
  numeric_model <- numeric_summary(d)
  categorical_raw <- categorical_summary(raw, c(categorical_vars, "analysis_eligible", "record_origin"))
  categorical_model <- categorical_summary(d, categorical_vars)
  b2b_summary <- do.call(rbind, lapply(0:1, function(b) {
    x <- d$ts_pct[d$back_to_back == b]
    data.frame(back_to_back = b, n = length(x), mean = mean(x), median = median(x), sd = sd(x))
  }))
  d$age_group <- cut(d$age_years, c(-Inf, 23, 28, 33, Inf), right = FALSE,
                     labels = c("Under 23", "23-27", "28-32", "33+"))
  age_summary <- do.call(rbind, lapply(levels(d$age_group), function(g) {
    do.call(rbind, lapply(0:1, function(b) {
      x <- d[d$age_group == g & d$back_to_back == b, ]
      data.frame(age_group = g, back_to_back = b, n = nrow(x),
                 players = length(unique(x$player_id)), mean_ts = mean(x$ts_pct))
    }))
  }))

  baseline <- lm(ts_pct ~ back_to_back + age_centered + home + position, data = d)
  interaction <- lm(ts_pct ~ back_to_back * age_centered + home + position, data = d)
  season_baseline <- update(baseline, . ~ . + season)
  season_interaction <- update(interaction, . ~ . + season)
  models <- list(baseline = baseline, interaction = interaction,
                 season_baseline = season_baseline, season_interaction = season_interaction)
  cluster_df <- min(length(unique(d$player_id)), length(unique(d$game_id))) - 1L
  critical <- qt(.975, df = cluster_df)
  covariances <- lapply(models, function(m) {
    v <- sandwich::vcovCL(m, cluster = d[c("player_id", "game_id")],
                          type = "HC1", cadjust = TRUE, multi0 = FALSE, fix = FALSE)
    # Fail explicitly if the covariance matrix is not positive semidefinite.
    stopifnot(min(eigen(v, symmetric = TRUE, only.values = TRUE)$values) > -1e-12)
    v
  })
  coefficients <- do.call(rbind, lapply(names(models), function(nm) {
    m <- models[[nm]]; b <- coef(m); se <- sqrt(diag(covariances[[nm]]))
    data.frame(model = nm, term = names(b), estimate = b, std_error = se,
               lower = b - critical * se, upper = b + critical * se,
               t = b / se, df = cluster_df, p = 2 * pt(-abs(b / se), df = cluster_df),
               row.names = NULL)
  }))
  fit_summary <- do.call(rbind, lapply(names(models), function(nm) {
    m <- models[[nm]]
    data.frame(model = nm, n = nobs(m), r_squared = summary(m)$r.squared,
               adjusted_r_squared = summary(m)$adj.r.squared,
               residual_sd = sigma(m), rmse = sqrt(mean(resid(m)^2)))
  }))
  # Full covariance is used for contrasts; separate coefficient CIs cannot be added.
  contrast <- function(age) {
    m <- interaction; w <- setNames(rep(0, length(coef(m))), names(coef(m)))
    w["back_to_back"] <- 1; w["back_to_back:age_centered"] <- age - 28
    estimate <- sum(w * coef(m)); se <- sqrt(drop(t(w) %*% covariances$interaction %*% w))
    data.frame(age = age, estimate = estimate, std_error = se,
               lower = estimate - critical * se, upper = estimate + critical * se)
  }
  age_contrasts <- do.call(rbind, lapply(c(22, 28, 34), contrast))
  contrast_curve <- do.call(rbind, lapply(seq(19, 41, length.out = 100), contrast))

  # Diagnostics are descriptive; no IID p-values are used for assumption checks.
  residual <- resid(baseline)
  opportunity_band <- cut(d$shooting_opportunities, c(-Inf, 1, 5, 10, Inf),
                           labels = c("At most 1", "Over 1 to 5", "Over 5 to 10", "Over 10"))
  residual_spread <- do.call(rbind, lapply(levels(opportunity_band), function(g) {
    ix <- opportunity_band == g
    data.frame(opportunities = g, n = sum(ix), residual_sd = sd(residual[ix]),
               mean_residual = mean(residual[ix]))
  }))
  diag_metrics <- data.frame(
    metric = c("min_fitted", "max_fitted", "max_leverage", "max_cook", "cook_gt_4_n",
                "ts_above_one", "raw_missing_rest", "model_missing_rest"),
    value = c(range(fitted(baseline)), max(hatvalues(baseline)), max(cooks.distance(baseline)),
               sum(cooks.distance(baseline) > 4/nrow(d)), sum(d$ts_pct > 1),
               sum(is.na(raw$rest_days)), sum(is.na(d$rest_days)))
  )
  tables <- list(sample_flow = flow, numeric_raw = numeric_raw, numeric_model = numeric_model,
                  categorical_raw = categorical_raw, categorical_model = categorical_model,
                  back_to_back_summary = b2b_summary, age_summary = age_summary,
                  coefficients = coefficients, model_fit = fit_summary,
                  age_contrasts = age_contrasts, residual_spread = residual_spread,
                  diagnostic_metrics = diag_metrics)
  for (nm in names(tables)) write.csv(tables[[nm]], file.path(output_dir, paste0(nm, ".csv")), row.names = FALSE)
  writeLines(capture.output(sessionInfo()), file.path(output_dir, "sessionInfo.txt"))
  hashes <- data.frame(file = c("analysis.csv", "model_data.csv"),
                       md5 = unname(tools::md5sum(file.path(project_root, "data", "csv",
                                                          c("analysis.csv", "model_data.csv")))))
  write.csv(hashes, file.path(output_dir, "input_checksums.csv"), row.names = FALSE)
  list(raw = raw, data = d, tables = tables, models = models, covariances = covariances,
       cluster_df = cluster_df, contrast_curve = contrast_curve, output_dir = output_dir)
}

plot_eda <- function(a, panels = 1:4) {
  d <- a$data; colors <- c("#28688C", "#C66D35")
  stopifnot(length(panels) %in% c(1L, 4L), all(panels %in% 1:4))
  old <- par(mfrow = if (length(panels) == 4L) c(2, 2) else c(1, 1),
             mar = c(3.8, 5.1, .6, .8), mgp = c(2.3, .7, 0),
             las = 1, cex = .85, bty = "l")
  on.exit(par(old))
  if (1L %in% panels) {
    hist(100 * d$ts_pct, breaks = seq(0, 150, by = 5), col = colors[1], border = "white",
         main = "", xlab = "TS (%)", ylab = "")
    mtext("Appearances", side = 2, line = 3.4, las = 0)
  }
  if (2L %in% panels) {
    hist(d$age_years, breaks = seq(18, 42, by = 1), col = colors[1], border = "white",
         main = "", xlab = "Age (years)", ylab = "")
    mtext("Appearances", side = 2, line = 3.4, las = 0)
  }
  if (3L %in% panels) {
    boxplot(100 * ts_pct ~ back_to_back, d, names = c("Other games", "Back-to-back"),
            col = colors, pch = 20, cex = .3, main = "",
            xlab = "Schedule", ylab = "TS (%)")
  }
  if (4L %in% panels) {
    s <- a$tables$age_summary
    plot(1:4, 100 * s$mean_ts[s$back_to_back == 0], type = "o", pch = 16,
         col = colors[1], xaxt = "n", ylim = c(52, 59), xlim = c(.8, 4.2), xlab = "Age group (years)",
         ylab = "Mean TS (%)", main = "")
    axis(1, at = 1:4, labels = c("Under 23", "23-27", "28-32", "33+"), cex.axis = .8)
    lines(1:4, 100 * s$mean_ts[s$back_to_back == 1], type = "o", pch = 17, col = colors[2])
    legend("topleft", c("Other games", "Back-to-back"), col = colors, pch = c(16, 17),
           lty = 1, bty = "n", cex = .8)
  }
}

plot_age_contrast <- function(a) {
  s <- a$contrast_curve
  old <- par(mar = c(3.6, 4, .7, .8), mgp = c(2.3, .7, 0), las = 1, bty = "l")
  on.exit(par(old))
  plot(s$age, 100*s$estimate, type = "n", ylim = range(100*s[c("lower", "upper")]),
       xlab = "Age (years)", ylab = "Difference in TS (pp)")
  polygon(c(s$age, rev(s$age)), 100*c(s$lower, rev(s$upper)),
          col = "#DCEAF1", border = NA)
  abline(h = 0, lty = 2, col = "gray40")
  lines(s$age, 100*s$estimate, col = "#28688C", lwd = 2)
  rug(a$data$age_years[a$data$back_to_back == 1], col = adjustcolor("#28688C", .05))
}

plot_diagnostics <- function(a) {
  m <- a$models$baseline; d <- a$data; r <- resid(m); f <- fitted(m)
  old <- par(mfrow = c(2, 2), mar = c(3.7, 4, 2.2, .8), mgp = c(2.3, .7, 0),
             las = 1, cex = .8, bty = "l")
  on.exit(par(old))
  # Binned residual means use the full sample. The scatter also includes all rows.
  plot(100*f, 100*r, pch = 16, cex = .18, col = adjustcolor("#28688C", .08),
       xlab = "Fitted TS (%)", ylab = "Residual (pp)", main = "A  Residuals versus fitted")
  abline(h = 0, col = "gray40", lty = 2)
  bins <- cut(f, unique(quantile(f, seq(0, 1, length.out = 21))), include.lowest = TRUE)
  lines(tapply(100*f, bins, mean), tapply(100*r, bins, mean), col = "#C66D35", lwd = 2)
  qqnorm(rstandard(m), pch = 16, cex = .2, col = adjustcolor("#28688C", .3),
         main = "B  Normal Q-Q plot", ylab = "Standardized residual")
  qqline(rstandard(m), col = "#C66D35", lwd = 2)
  plot(d$shooting_opportunities, 100*r, pch = 16, cex = .18,
       col = adjustcolor("#28688C", .07), xlab = "FGA + 0.44 FTA", ylab = "Residual (pp)",
       main = "C  Variability and shooting volume")
  abline(h = 0, col = "gray40", lty = 2)
  bins <- cut(d$age_years, c(18, 23, 28, 33, 38, 43), right = FALSE)
  means <- tapply(100*r, bins, mean)
  plot(1:5, means, type = "o", pch = 16, col = "#28688C", xaxt = "n",
       ylim = range(c(means, 0)), xlab = "Age group (years)", ylab = "Mean residual (pp)",
       main = "D  Remaining age pattern")
  axis(1, at = 1:5, labels = c("18-22", "23-27", "28-32", "33-37", "38-42"))
  abline(h = 0, col = "gray40", lty = 2)
}
