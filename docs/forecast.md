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

## Expanding-window backtest

An origin consists of the first N complete months; a forecast is made
for 1 through H months ahead without fitting on any of those months.
The origin advances one month and repeats until H observed months are
available. The default 24-month dataset, 12 initial training months and
3-month horizon give 10 origins / 30 forecast-step observations.

MAE (mean absolute error) is the total absolute prediction error divided
by the number of evaluated observations, rounded to hundredths of a
cent. WAPE is absolute-error sum divided by actual-revenue sum times
100, rounded to four decimal places; null denotes zero actual sum.
Separate step-level summaries preserve the difference between horizons.
All errors are descriptive on synthetic data; no model-selection
adjustment, independent test dataset, confidence interval, or
generalization claim is provided.
