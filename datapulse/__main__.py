"""Command-line access to DataPulse's fictional retail research pipeline."""
import argparse
import json
import sqlite3
from datapulse.dataset import export_dataset, read_verified


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="Create seeded synthetic transactions")
    gen.add_argument("--seed", type=int, default=42)
    gen.add_argument("--rows", type=int, default=1200)
    gen.add_argument("--output", required=True)
    verify = commands.add_parser("verify", help="Reproduce and validate dataset provenance")
    verify.add_argument("directory")
    load = commands.add_parser("import-db", help="Import a verified dataset into SQLite")
    load.add_argument("directory")
    load.add_argument("--database", required=True)
    audit = commands.add_parser("audit-db", help="Verify a normalized SQLite dataset")
    audit.add_argument("database")
    analytics = commands.add_parser("analytics", help="Compute reconciled filtered KPIs")
    analytics.add_argument("database")
    analytics.add_argument("--start", default="2024-01-01")
    analytics.add_argument("--end", default="2025-12-31")
    for key in ("store-id", "region", "product-id", "category", "channel"):
        analytics.add_argument("--" + key)
    analytics.add_argument("--output", help="Write JSON and monthly CSV to a fresh directory")
    prediction = commands.add_parser("forecast", help="Fit chronological monthly revenue baselines")
    prediction.add_argument("database")
    prediction.add_argument("--cutoff", default="2025-06")
    prediction.add_argument("--horizon", type=int, default=3)
    evaluation = commands.add_parser("backtest", help="Evaluate forecasting baselines with rolling origins")
    evaluation.add_argument("database")
    evaluation.add_argument("--horizon", type=int, default=3)
    evaluation.add_argument("--min-train", type=int, default=12)
    screening = commands.add_parser("anomalies", help="Screen monthly revenue against trailing robust baselines")
    screening.add_argument("database")
    screening.add_argument("--window", type=int, default=6)
    screening.add_argument("--floor-cents", type=int, default=10000)
    for name, help_text in (("report-bundle", "Export reproducible analysis bundle"),
                            ("verify-bundle", "Replay and verify a report bundle")):
        bundle = commands.add_parser(name, help=help_text)
        bundle.add_argument("database")
        bundle.add_argument("directory")
        bundle.add_argument("--horizon", type=int, default=3)
        bundle.add_argument("--min-train", type=int, default=12)
        bundle.add_argument("--window", type=int, default=6)
        bundle.add_argument("--floor-cents", type=int, default=10000)
    args = p.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.output, seed=args.seed, rows=args.rows)
        elif args.command == "verify":
            _, result = read_verified(args.directory)
        elif args.command == "import-db":
            from datapulse.database import import_dataset
            result = import_dataset(args.directory, args.database)
        elif args.command == "audit-db":
            from datapulse.database import audit_database
            result = audit_database(args.database)
        elif args.command == "forecast":
            from datapulse.forecast import forecast
            result = forecast(args.database, args.cutoff, args.horizon)
        elif args.command == "backtest":
            from datapulse.backtest import backtest
            result = backtest(args.database, args.horizon, args.min_train)
        elif args.command == "anomalies":
            from datapulse.anomalies import anomalies
            result = anomalies(args.database, args.window, args.floor_cents)
        elif args.command in ("report-bundle", "verify-bundle"):
            from datapulse.reporting import export_bundle, verify_bundle
            parameters = dict(horizon=args.horizon, min_train=args.min_train,
                              window=args.window, floor_cents=args.floor_cents)
            if args.command == "report-bundle":
                export_bundle(args.database, args.directory, **parameters)
            result = verify_bundle(args.database, args.directory, **parameters)
        else:
            from datapulse.analytics import Filters, report, export_report
            filters = Filters(start=args.start, end=args.end, store_id=args.store_id,
                              region=args.region, product_id=args.product_id,
                              category=args.category, channel=args.channel)
            result = report(args.database, filters)
            if args.output:
                export_report(result, args.output)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, sqlite3.Error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
