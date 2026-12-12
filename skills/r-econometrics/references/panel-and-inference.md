# Panel models and inference

See [shared panel and inference checks](../../econ-fin-empirical/references/panel.md) for identification, dependence and estimator choice. In an R-only installation check variation after absorption, selection into the estimation sample, cluster counts and whether small-sample inference is appropriate. Choose covariance from assignment and dependence. Never infer the cluster level just from the panel key.

## Established R calls

```r
library(fixest)
stopifnot(!anyNA(df[c("id", "time")]),
          !anyDuplicated(df[c("id", "time")]))
fit <- feols(y ~ treatment + x | id + time, data = df, vcov = ~ policy_region)
ct <- coeftable(fit)
ci <- confint(fit)
```

Here `policy_region` is illustrative and must match the actual design. For justified two-way dependence use `vcov = ~ id + time`; state why each dimension is needed and whether either has too few clusters. Report the covariance used for the extracted table, not a later default re-summary.

For nonnegative outcomes whose conditional mean supports PPML:

```r
fit_ppml <- fepois(y ~ treatment + x | id + time, data = df,
                  vcov = ~ policy_region)
```

PPML is not interchangeable with log-OLS. Preserve zeros where the design requires them; inspect separation, dropped observations and convergence before interpreting the fit.

## Sample and output reconciliation

Use `fixest::obs(fit)` to locate the used rows in the exact input data, retaining their stable source keys. Explain NA, collinearity, singleton/perfect-fit removals and weights. Report overall versus within R-squared using their correct labels; likelihood/pseudo-R-squared for nonlinear models is not OLS R-squared.

When comparing specifications, either deliberately use a common sample or explain model-specific samples. When comparing Stata/Python, align FE, intercept, interactions, weights, singleton handling, covariance type, degrees of freedom and small-sample correction. Compare coefficients separately from inference. Retain raw unrounded values and add stars from the actual p-values.

For a reproduction that requires explicit small-sample choices, inspect `fixest::ssc()` and save the supplied arguments. Do not change the correction to force agreement without reporting why.

Primary sources: [fixest walkthrough](https://lrberge.github.io/fixest/articles/fixest_walkthrough.html), [standard errors and small samples](https://lrberge.github.io/fixest/articles/standard_errors.html).
