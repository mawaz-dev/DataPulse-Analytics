# DataPulse Analytics — reproducible synthetic retail study

## Scope and provenance

This study uses exclusively fictional seeded retail records. It is not evidence of real business performance.
- Source CSV SHA-256: `1a75fad2d8c5fe2c4ab76189d122347786237ebcda0f5869ff1c078eb6a527dd`
- Period: 2024-01-01 to 2025-12-31 (inclusive); currency USD.
- Forecast horizon: 3 months; minimum backtest training: 12 months.
- Anomaly history: 6 months; practical floor: $100.00.

## Reconciled retail KPIs

| Metric | Result |
| --- | ---: |
| Sales lines | 1,200 |
| Gross / returned / net units | 3,982 / 236 / 3,746 |
| Net revenue | $162,476.84 |
| Net cost | $72,071.00 |
| Gross profit | $90,405.84 |
| Return rate | 5.93% |
| Gross margin | 55.64% |

Monthly totals include all calendar months; zero denominators have no defined rate.

| Month | Sales lines | Net revenue | Gross profit |
| --- | ---: | ---: | ---: |
| 2024-01 | 52 | $6,348.31 | $3,548.31 |
| 2024-02 | 46 | $6,376.40 | $3,566.90 |
| 2024-03 | 47 | $5,961.29 | $3,335.79 |
| 2024-04 | 57 | $5,544.80 | $3,175.80 |
| 2024-05 | 65 | $7,522.13 | $4,226.13 |
| 2024-06 | 55 | $6,415.98 | $3,584.98 |
| 2024-07 | 51 | $7,186.29 | $3,973.29 |
| 2024-08 | 51 | $5,826.28 | $3,333.78 |
| 2024-09 | 52 | $5,923.27 | $3,345.77 |
| 2024-10 | 46 | $5,209.32 | $2,810.82 |
| 2024-11 | 49 | $10,288.71 | $5,648.21 |
| 2024-12 | 52 | $10,882.22 | $6,030.72 |
| 2025-01 | 49 | $6,226.42 | $3,479.42 |
| 2025-02 | 40 | $3,879.20 | $2,121.70 |
| 2025-03 | 48 | $5,363.01 | $3,022.01 |
| 2025-04 | 52 | $5,716.10 | $3,079.10 |
| 2025-05 | 45 | $5,104.77 | $2,858.77 |
| 2025-06 | 35 | $4,667.22 | $2,650.22 |
| 2025-07 | 54 | $6,050.18 | $3,411.68 |
| 2025-08 | 55 | $7,075.03 | $4,038.03 |
| 2025-09 | 41 | $4,434.05 | $2,507.55 |
| 2025-10 | 54 | $5,798.14 | $3,313.64 |
| 2025-11 | 50 | $12,992.52 | $7,008.02 |
| 2025-12 | 54 | $11,685.20 | $6,335.20 |

## Chronological forecast comparison

Final training month: 2025-12. All 24 complete months train the displayed future baselines.
Rolling-origin evaluation uses 10 expanding training origins; each origin predicts the next 3 complete months.
Overlapping target months are distinct origin/step observations, not independent samples. WAPE is undefined when total observed revenue is zero.

| Baseline | Pooled observations | Total absolute error | MAE (cents) | WAPE |
| --- | ---: | ---: | ---: | ---: |
| last_value | 30 | $66,025.92 | 220086.40 | 35.8290% |
| seasonal_naive | 30 | $39,522.69 | 131742.30 | 21.4470% |
| linear_trend | 30 | $66,319.58 | 221065.27 | 35.9884% |

Lowest exact pooled MAE on these fictional folds: **seasonal_naive**. This is a retrospective comparison, not a guarantee or an independently validated model-selection result.

| Baseline | Step | Observations | MAE (cents) | WAPE |
| --- | ---: | ---: | ---: | ---: |
| last_value | 1 | 10 | 163016.80 | 30.0137% |
| last_value | 2 | 10 | 258151.60 | 42.2644% |
| last_value | 3 | 10 | 239090.80 | 34.7081% |
| seasonal_naive | 1 | 10 | 120176.90 | 22.1263% |
| seasonal_naive | 2 | 10 | 145996.10 | 23.9024% |
| seasonal_naive | 3 | 10 | 129053.90 | 18.7344% |
| linear_trend | 1 | 10 | 157997.00 | 29.0895% |
| linear_trend | 2 | 10 | 234618.30 | 38.4115% |
| linear_trend | 3 | 10 | 270580.50 | 39.2793% |

### Future baseline values (no observed outcomes)

| Month | last_value | seasonal_naive | linear_trend |
| --- | ---: | ---: | ---: |
| 2026-01 | $11,685.20 | $6,226.42 | $7,690.92 |
| 2026-02 | $11,685.20 | $3,879.20 | $7,764.60 |
| 2026-03 | $11,685.20 | $5,363.01 | $7,838.29 |

## Past-only anomaly screening

Each month is compared with the median of earlier complete months; the threshold is the larger of the practical floor and 4.4478 × MAD. Warmup months are not classified.

| Status | Months |
| --- | ---: |
| insufficient_history | 6 |
| high | 4 |
| low | 0 |
| within | 14 |

| Month | Observed revenue | Prior baseline (cents) | Threshold (cents) | Status |
| --- | ---: | ---: | ---: | --- |
| 2024-01 | $6,348.31 | N/A | N/A | insufficient_history |
| 2024-02 | $6,376.40 | N/A | N/A | insufficient_history |
| 2024-03 | $5,961.29 | N/A | N/A | insufficient_history |
| 2024-04 | $5,544.80 | N/A | N/A | insufficient_history |
| 2024-05 | $7,522.13 | N/A | N/A | insufficient_history |
| 2024-06 | $6,415.98 | N/A | N/A | insufficient_history |
| 2024-07 | $7,186.29 | 636235.50 | 101118.5091 | within |
| 2024-08 | $5,826.28 | 639619.00 | 272427.7500 | within |
| 2024-09 | $5,923.27 | 618863.50 | 223766.5941 | within |
| 2024-10 | $5,209.32 | 616962.50 | 215311.3263 | within |
| 2024-11 | $10,288.71 | 616962.50 | 289918.7235 | high |
| 2024-12 | $10,882.22 | 616962.50 | 289918.7235 | high |
| 2025-01 | $6,226.42 | 655478.00 | 461227.9644 | within |
| 2025-02 | $3,879.20 | 607484.50 | 247762.4751 | within |
| 2025-03 | $5,363.01 | 607484.50 | 680773.5963 | within |
| 2025-04 | $5,716.10 | 579471.50 | 556177.3749 | within |
| 2025-05 | $5,104.77 | 597126.00 | 600521.9409 | within |
| 2025-06 | $4,667.22 | 553955.50 | 249443.7435 | within |
| 2025-07 | $6,050.18 | 523389.00 | 233260.4232 | within |
| 2025-08 | $7,075.03 | 523389.00 | 233260.4232 | within |
| 2025-09 | $4,434.05 | 553955.50 | 210249.7299 | within |
| 2025-10 | $5,798.14 | 541043.50 | 307556.4744 | within |
| 2025-11 | $12,992.52 | 545145.50 | 307556.4744 | high |
| 2025-12 | $11,685.20 | 592416.00 | 535472.8659 | high |

## Limitations

- The seeded generator imposes an artificial seasonal pattern; this is a reproducibility demonstration, not real market evidence.
- Baselines omit covariates and uncertainty intervals; small, overlapping validation folds limit interpretation.
- Median/MAD flags are exploratory deviations, not fraud detection or statistical guarantees.
- The source hash identifies exact CSV bytes; regenerate and audit the dataset and replay the bundle rather than trusting a hash alone.

See the repository's reporting, forecast, anomaly and dataset guides for definitions and replay instructions.
