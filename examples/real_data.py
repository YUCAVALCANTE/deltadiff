"""Reproducible, offline integration example with a checksum-pinned real dataset."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

from deltadiff import compare_files

ROOT = Path(__file__).parent
SHA256 = "f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "destination", type=Path, help="New directory for generated inputs and diff"
    )
    args = parser.parse_args()
    data = (ROOT / "data/penguins.csv").read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Dataset checksum mismatch")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    # A synthetic row ID and controlled edits, not historical versions of the research data.
    old = [{"record_id": str(i), **row} for i, row in enumerate(rows, 1)]
    new = [dict(row) for row in old[1:]]
    new[0]["body_mass_g"] = "9999"
    new.append({**old[0], "record_id": "345"})
    args.destination.mkdir()
    for name, records in [("before.csv", old), ("after.csv", new)]:
        with (args.destination / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(old[0]))
            writer.writeheader()
            writer.writerows(records)
    result = compare_files(
        args.destination / "before.csv",
        args.destination / "after.csv",
        keys=["record_id"],
        null_token="NA",
    )
    assert result.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 342}
    result.export(args.destination / "diff")
    print(json.dumps(result.counts))


if __name__ == "__main__":
    main()
