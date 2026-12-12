# DiD and event studies

Use the [shared DiD design](../../econ-fin-empirical/references/did.md) to define treatment paths, eligible comparisons, timing, anticipation, aggregation and inference. These R examples assume a first-adoption design with no reversals. For common timing with suitable controls see [fixest FE](panel-and-inference.md). With staggered adoption, do not presume a pooled TWFE coefficient recovers the desired ATT.

## Callaway-Sant'Anna group-time effects

The `did` package codes never-treated units as `g = 0`, with first-treatment cohort constant within unit. Verify unit-time uniqueness and actual outcome coverage.

```r
att <- did::att_gt(
  yname = "y", tname = "time", idname = "id", gname = "g",
  xformla = ~ 1, data = df, panel = TRUE,
  control_group = "nevertreated", anticipation = 0,
  bstrap = TRUE, biters = 999, cband = TRUE,
  clustervars = "assignment_cluster"
)
overall <- did::aggte(att, type = "simple")
dynamic <- did::aggte(att, type = "dynamic")
summary(overall)
did::ggdid(dynamic)
```

These choices are examples, not defaults for every project. Change control group to `notyettreated` only if justified by the design. Explain covariate timing and conditional parallel trends when adding `xformla`; do not automatically include post-treatment controls. Record panel balancing/attrition and any small-group or overlap warnings.

## Sun-Abraham using fixest

`sunab()` has different cohort coding from `did`. A never-treated code should lie beyond all observed periods when supplying calendar time; do not indiscriminately pass `g = 0` to `sunab`. Remove or explicitly handle units already treated before the sample: an out-of-range past cohort must not be accidentally treated as never-treated.

```r
df_sa <- df
never_code <- max(df_sa$time) + 100L
df_sa$g_sa <- ifelse(df_sa$g == 0, never_code, df_sa$g)
sa <- fixest::feols(y ~ sunab(g_sa, time, ref.p = -1) | id + time,
                    data = df_sa, vcov = ~ assignment_cluster)
fixest::iplot(sa)
summary(sa, agg = "ATT")
```

Check cohort support and aggregation weights before comparing this estimator with group-time ATT. Do not require a Bacon decomposition or an extra TWFE benchmark automatically. If requested, distinguish the decomposition of TWFE comparisons from a robust effect estimator.

## R output

Preserve the `att_gt` object and the selected `aggte` result separately. Record the reference period, balancing, supported cohorts by horizon, aggregation weights and whether intervals are pointwise or simultaneous. Keep pre-period diagnostics separate from effect estimates. Nonrejection alone cannot confirm parallel trends.

Primary sources: [did introduction](https://bcallaway11.github.io/did/articles/did-basics.html), [Sun-Abraham implementation and cohort rules](https://lrberge.github.io/fixest/reference/sunab.html).
