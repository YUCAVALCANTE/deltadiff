"""Command-line interface; diagnostics contain counts, not dataset values."""

import argparse
import json
import sys

from .core import ComparisonError, compare_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare CSV/Parquet datasets by unique key.")
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--key", action="append", required=True, help="Repeat for composite keys")
    parser.add_argument("--output", required=True, help="New output directory")
    parser.add_argument("--format", choices=["json", "parquet", "both"], default="both")
    parser.add_argument("--delimiter", default=",")
    parser.add_argument("--null-token", help="Explicit CSV null token; default: no null conversion")
    args = parser.parse_args()
    try:
        diff = compare_files(
            args.before,
            args.after,
            keys=args.key,
            delimiter=args.delimiter,
            null_token=args.null_token,
        )
        diff.export(args.output, format=args.format)
    except ComparisonError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception:
        print(
            "Cannot export result; check permissions, disk space and output types.", file=sys.stderr
        )
        return 2
    print(json.dumps(diff.counts))
    return 0
