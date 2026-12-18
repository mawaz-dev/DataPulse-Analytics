# Architecture

Current implementation:

```text
Seed + row count -> versioned generator -> canonical CSV + manifest
                                             |
                                    validation + exact replay
                                             |
                                       verified sales lines
                                             |
                              atomic normalized SQLite import
                                             |
                         product + store + sales_fact + source_dataset
                                             |
                               audited sales_line_metrics view
                                             |
                      validated SQL filters + independent Python aggregation
                                             |
                             KPIs + JSON/CSV + measured chart
                                             |
                               read-only PHP analytics API
                                             |
                      responsive dashboard + accessible data table
```

Planned interfaces keep raw synthetic data, normalized SQLite facts and
dimensions, SQL aggregation, Python analysis, read-only PHP API and web
presentation separate. Financial quantities remain integer cents until
rendered. The CLI exposes generation, verification, database import and audit; future layers
must use verified provenance and reconcile their totals to it. No
external services or real transaction uploads are required.
