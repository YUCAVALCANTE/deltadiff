"""Command-line interface; diagnostics contain counts, not dataset values.

Values are printed only when the user asks for examples with --show.
Exit codes: 0 success, 1 differences found with --fail-on-diff, 2 error.
"""

import argparse
import json
import sys

from .core import ComparisonError, compare_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare CSV/Parquet datasets by unique key.")
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--key", action="append", required=True, help="Repeat for composite keys")
    parser.add_argument("--output", help="New output directory; omit to only print the result")
    parser.add_argument("--format", choices=["json", "parquet", "both"], default="both")
    parser.add_argument("--delimiter", default=",")
    parser.add_argument("--null-token", help="Explicit CSV null token; default: no null conversion")
    parser.add_argument(
        "--ignore-column",
        action="append",
        default=[],
        metavar="COLUMN",
        help="Leave a column out of the comparison (repeatable), e.g. a load timestamp",
    )
    parser.add_argument(
        "--fail-on-diff",
        action="store_true",
        help="Exit with code 1 when any row was inserted, removed or changed",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print a readable summary instead of JSON counts (no data values)",
    )
    parser.add_argument(
        "--show",
        type=int,
        default=0,
        metavar="N",
        help="With the summary, show up to N example rows per category, including their values",
    )
    args = parser.parse_args()
    # Data values may not fit the console encoding (for example cp1252 on Windows).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if args.show < 0:
        print("--show must be zero or positive.", file=sys.stderr)
        return 2
    try:
        diff = compare_files(
            args.before,
            args.after,
            keys=args.key,
            delimiter=args.delimiter,
            null_token=args.null_token,
            ignore=args.ignore_column,
        )
        if args.output:
            diff.export(args.output, format=args.format)
    except ComparisonError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception:
        print(
            "Cannot export result; check permissions, disk space and output types.", file=sys.stderr
        )
        return 2
    if args.summary or args.show:
        print(diff.summary(examples=args.show))
    else:
        print(json.dumps(diff.counts))
    return 1 if args.fail_on_diff and diff.has_differences else 0
