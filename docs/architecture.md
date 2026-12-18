# Architecture

Current implementation:

```text
Seed + row count -> versioned generator -> canonical CSV + manifest
                                             |
                                    validation + exact replay
                                             |
                                       verified sales lines
```

Planned interfaces keep raw synthetic data, normalized SQLite facts and
dimensions, SQL aggregation, Python analysis, read-only PHP API and web
presentation separate. Financial quantities remain integer cents until
rendered. The CLI exposes generation and verification; future layers
must use verified provenance and reconcile their totals to it. No
external services or real transaction uploads are required.
