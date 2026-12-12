# Regression discontinuity

Use the [shared RDD design](../../econ-fin-empirical/references/rdd.md) for identification, sorting, support, local interpretation and inference. Record cutoff, side assignment and units before forming input vectors. Examine support and mass points on either side. Density diagnostics depend on the eligible score distribution, which may differ from the outcome-complete sample.

## Maintained implementation

```r
ok <- complete.cases(df[c("y", "running")])
rd_data <- df[ok, ]
sharp <- rdrobust::rdrobust(y = rd_data$y, x = rd_data$running,
                            c = cutoff, p = 1, kernel = "triangular")
summary(sharp)
rdrobust::rdplot(y = rd_data$y, x = rd_data$running, c = cutoff)
density <- rddensity::rddensity(X = df$running[is.finite(df$running)], c = cutoff)
summary(density)
```

For fuzzy treatment, establish a discontinuous first stage and the additional IV assumptions before using `fuzzy = rd_data$treatment`; include treatment in the complete-case preparation. Where clustering is warranted, pass an aligned cluster vector and inspect the package's available variance options.

Report the point-estimate convention and robust bias-corrected inference explicitly. Do not combine an unqualified conventional estimate/SE with the robust p-value while presenting all as one conventional regression row. Preserve bandwidths, polynomial orders, kernel, cutoff, effective N on both sides and warnings.

Inspect the installed version's output names and retain both sides' bandwidths, effective counts, mass-point warnings, estimates and inference. Record any differences between the estimation and density samples. Do not treat a density test as proof against sorting. For specialized RD designs check the actual package and assumptions.

Primary source: [RD Packages and its maintained implementations](https://rdpackages.github.io/).
