# Monthly forecasting methodology

The audited warehouse is aggregated from 2024-01 through the requested
complete training month; empty months are explicit zeros. The fitting
routine accepts a contiguous sequence of nonnegative integer cents and
requires at least 12 months. The horizon is 1–6 months, so seasonal
predictions use the corresponding recorded month from the prior year.

- Last value: repeat the most recent complete revenue month.
- Seasonal naive: repeat the observed revenue from 12 months earlier.
- Linear trend: ordinary least squares against month index, computed with
  exact rational arithmetic, then rounded to nearest cent (ties to even)
  and clipped at zero.

The report contains the verified source hash, training period and
prediction month labels. It deliberately does not contain held-out
actuals or accuracy claims; a later rolling-origin evaluation quantifies
errors on the fictional series. A forecast beyond the fictional dataset
period is a model extrapolation, not an observed transaction value.
