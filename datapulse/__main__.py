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
    args = p.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.output, seed=args.seed, rows=args.rows)
        elif args.command == "verify":
            _, result = read_verified(args.directory)
        elif args.command == "import-db":
            from datapulse.database import import_dataset
            result = import_dataset(args.directory, args.database)
        else:
            from datapulse.database import audit_database
            result = audit_database(args.database)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, sqlite3.Error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
