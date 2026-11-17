# Run from the project root: Rscript milestone3/render_report.R
args <- commandArgs(trailingOnly = FALSE)
script <- sub("^--file=", "", args[grep("^--file=", args)][1])
folder <- dirname(normalizePath(script, mustWork = TRUE))
root <- dirname(folder)
required <- c("rmarkdown", "knitr", "sandwich")
missing <- required[!vapply(required, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) stop("Install required packages: ", paste(missing, collapse = ", "))
destination <- file.path(root, "output", "pdf")
dir.create(destination, recursive = TRUE, showWarnings = FALSE)
rmarkdown::render(file.path(folder, "milestone3_report.Rmd"),
                  output_dir = destination, output_file = "milestone3_report.pdf",
                  knit_root_dir = folder, envir = new.env(parent = globalenv()),
                  clean = TRUE)
