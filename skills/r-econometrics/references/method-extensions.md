# Method extensions

Start with the [shared extension checks](../../econ-fin-empirical/references/extensions.md) when installed. The R notes here identify candidate implementations. Confirm the installed API and the project's dependencies before use. Do not install packages automatically.

## Synthetic control and synthetic DiD

The [synthdid documentation](https://synth-inference.github.io/synthdid/) describes a block-treatment design. Confirm simultaneous adoption and matrix row and column ordering before using `panel.matrices()` and `synthdid_estimate()`. Verify donor eligibility and time weights. Use a supported staggered implementation for staggered designs. Check the requested variance method against the number of treated units.

## Double/debiased machine learning

Use [DoubleML's R API](https://docs.doubleml.org/r/stable/) with a class and score matching the estimand. Check the actual nuisance learners, overlap, folds and the installed implementation's support for clustered splits. Save the split indices and seed. Cross-fitting does not remove omitted confounding.

## Causal forests and heterogeneous effects

For [grf](https://grf-labs.github.io/grf/), check the forest's honesty, sample weights, clusters, tuning and prediction sample. Keep the distinction between conditional predictions and the estimator used to report average effects. Separate subgroup discovery and evaluation.

## Further methods

For shift-share, bunching, structural estimation, or specialized event-study models, start from the actual paper's design and an authoritative implementation. The companion `econ-fin-writing` method-narrative module helps articulate their assumptions but is not a substitute for a verified numerical backend. Add a tested module only when a real project requires it, retaining provenance and software versions.
