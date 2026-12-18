"""Command-line access to DataPulse's fictional retail research pipeline."""
import argparse
import json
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
    args = p.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.output, seed=args.seed, rows=args.rows)
        else:
            _, result = read_verified(args.directory)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
