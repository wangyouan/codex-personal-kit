# IV and 2SLS

Use the [shared IV design and diagnostics](../../econ-fin-empirical/references/iv.md) when available. Map the specified endogenous regressor, excluded instrument, exogenous controls and fixed effects into the R formula. Preserve the actual identifying variation and analytic sample in both stages. Without the companion, check relevance, independence, exclusion and any additional assumptions for a local effect before interpreting it.

## R implementations

For an IV model with FE:

```r
iv_fit <- fixest::feols(y ~ x | id + time | endog ~ z,
                        data = df, vcov = ~ assignment_cluster)
summary(iv_fit, stage = 1)
summary(iv_fit, stage = 2)
```

The last formula part identifies the endogenous regressor and excluded instrument; included exogenous controls also enter the first stage. For several instruments use `endog ~ z1 + z2`. Check support in the installed package before using multiple endogenous variables.

For conventional cross-sectional diagnostics:

```r
iv_fit <- ivreg::ivreg(y ~ endog + x | z + x, data = df)
summary(iv_fit, diagnostics = TRUE)
V <- sandwich::vcovCL(iv_fit, cluster = df$assignment_cluster, type = "HC1")
lmtest::coeftest(iv_fit, vcov. = V)
```

Use a deliberately complete-case input `df` in this illustration so its cluster vector is aligned to fitted rows. The covariance-aware `coeftest` is the inferential output here; default `summary` diagnostic tests may use a different covariance. Verify robust diagnostic support rather than relabeling default tests as cluster-robust.

## R diagnostics

Check the fitted first-stage and structural objects. Record the test name, instrument count, degrees of freedom, covariance and number of clusters. Check the installed version's `fitstat` and `ssc` options. Do not infer weak-IV robustness from an ordinary F or t statistic. Compare reduced form and first stage on the IV sample. Preserve the original inference settings for replication.

Primary sources: [fixest IV support](https://lrberge.github.io/fixest/articles/fixest_walkthrough.html), [ivreg diagnostics](https://zeileis.github.io/ivreg/articles/ivreg.html).
