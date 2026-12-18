# Robust chronological revenue screening

For each month t, use only the previous W complete calendar months
(default six; allowed three to twelve). The first W months are marked
insufficient history. The median of that trailing window is the baseline
and its median absolute deviation (MAD) describes dispersion.

The threshold, in cents, is max(floor, 3 × 1.4826 × MAD). The coefficient
is a robust scale heuristic, not a calibrated confidence level. The default
floor is 10,000 cents (100 fictional USD). A strict deviation above the
threshold is high; strictly below its negative is low; equality is within.
The observed month is excluded from the fitting window and only enters
subsequent trailing windows. Fraction arithmetic preserves half-cent
medians and exact threshold comparisons. Output decimals are presentation
values, not floats used for classification.

Synthetic retail seasonality, sparse activity, promotions and trends can
all trigger a flag even without any defect. A large prior spike can also
affect later windows, despite the median's robustness. This is an
exploratory rule, not supervised learning, fraud detection, a real-world
performance claim, or a substitute for contextual investigation.

## Seeded example

On the committed seed-2026 1,200-line example, 6 months are warmup, 14
within threshold and 4 high (November/December of 2024 and 2025). No low
months are flagged. The recurring year-end flags coincide with the
generator's deliberately artificial seasonal quantity pattern; they
illustrate why this rule is not an explanation of cause or evidence of
fraud. Regenerate and compare the JSON using the CLI and CI.
