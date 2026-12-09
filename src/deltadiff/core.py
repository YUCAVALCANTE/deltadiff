"""In-memory comparison; no implicit type conversion or key normalization."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import math
import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq


class ComparisonError(ValueError):
    """Invalid input or contract; diagnostics omit dataset values."""


def _supported(dtype: pa.DataType) -> bool:
    return any(
        predicate(dtype)
        for predicate in (
            pa.types.is_null,
            pa.types.is_boolean,
            pa.types.is_integer,
            pa.types.is_floating,
            pa.types.is_string,
            pa.types.is_large_string,
            pa.types.is_binary,
            pa.types.is_large_binary,
            pa.types.is_fixed_size_binary,
            pa.types.is_decimal,
            pa.types.is_date,
            pa.types.is_time,
            pa.types.is_timestamp,
            pa.types.is_duration,
        )
    )


def _value(scalar: pa.Scalar) -> Any:
    if not scalar.is_valid:
        return None
    dtype = scalar.type
    # Integer ticks avoid Python datetime precision loss for nanoseconds.
    if pa.types.is_temporal(dtype):
        integer = (
            pa.int32() if pa.types.is_date32(dtype) or pa.types.is_time32(dtype) else pa.int64()
        )
        return scalar.cast(integer).as_py()
    return scalar.as_py()


def _equal(left: Any, right: Any) -> bool:
    if (
        isinstance(left, float)
        and isinstance(right, float)
        and math.isnan(left)
        and math.isnan(right)
    ):
        return True
    return bool(left == right)


def _index(table: pa.Table, keys: tuple[str, ...]) -> dict[tuple[Any, ...], int]:
    index: dict[tuple[Any, ...], int] = {}
    for row in range(table.num_rows):
        key = tuple(_value(table[name][row]) for name in keys)
        if any(
            value is None or value == "" or (isinstance(value, float) and not math.isfinite(value))
            for value in key
        ):
            raise ComparisonError("Key contains a null, empty string or non-finite value.")
        if key in index:
            raise ComparisonError("Key is not unique; duplicate rows must be resolved explicitly.")
        index[key] = row
    return index


def _take(table: pa.Table, indices: list[int]) -> pa.Table:
    return table.take(pa.array(indices, type=pa.int64()))


def _json_value(scalar: pa.Scalar) -> Any:
    value = _value(scalar)
    if value is None:
        return None
    dtype = scalar.type
    if pa.types.is_temporal(dtype) or pa.types.is_decimal(dtype):
        return {"type": str(dtype), "value": str(value)}
    if isinstance(value, bytes):
        return {"type": str(dtype), "base64": base64.b64encode(value).decode("ascii")}
    if isinstance(value, float) and not math.isfinite(value):
        return {"type": str(dtype), "value": str(value)}
    if pa.types.is_integer(dtype):
        # Avoid loss in JSON consumers that only support IEEE-754 numbers.
        return {"type": str(dtype), "value": str(value)}
    return value


def _display(scalar: pa.Scalar) -> str:
    if not scalar.is_valid:
        return "null"
    value = scalar.as_py()
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>"
    return str(value)


def _rows(table: pa.Table) -> list[dict[str, Any]]:
    return [
        {name: _json_value(table[name][row]) for name in table.column_names}
        for row in range(table.num_rows)
    ]


@dataclass(frozen=True)
class Diff:
    """Typed row sets. Changed before/after rows share the same index."""

    keys: tuple[str, ...]
    inserted: pa.Table
    removed: pa.Table
    before: pa.Table
    after: pa.Table
    changed_columns: tuple[tuple[str, ...], ...]
    unchanged: int
    sources: dict[str, dict[str, str]] = field(default_factory=dict)
    ignored: tuple[str, ...] = ()

    @property
    def has_differences(self) -> bool:
        return bool(self.inserted.num_rows or self.removed.num_rows or self.before.num_rows)

    @property
    def counts(self) -> dict[str, int]:
        return {
            "inserted": self.inserted.num_rows,
            "removed": self.removed.num_rows,
            "changed": self.before.num_rows,
            "unchanged": self.unchanged,
        }

    def summary(self, *, examples: int = 0) -> str:
        """Readable report. Without examples it holds only counts and column names;
        examples > 0 adds that many rows per category, with their key and values."""
        if examples < 0:
            raise ComparisonError("The number of examples cannot be negative.")
        counts = self.counts
        lines = [
            f"inserted {counts['inserted']} | removed {counts['removed']} | "
            f"changed {counts['changed']} | unchanged {counts['unchanged']}"
        ]
        if self.ignored:
            lines.append("ignored columns: " + ", ".join(self.ignored))
        frequency = Counter(name for columns in self.changed_columns for name in columns)
        if frequency:
            lines.append(
                "changed columns: "
                + ", ".join(f"{name} ({total})" for name, total in frequency.most_common())
            )
        if not examples:
            return "\n".join(lines)

        def key(table: pa.Table, row: int) -> str:
            return ", ".join(f"{name}={_display(table[name][row])}" for name in self.keys)

        for title, table in (("inserted", self.inserted), ("removed", self.removed)):
            shown = min(examples, table.num_rows)
            if shown:
                lines.append(f"{title} (first {shown}):")
                lines.extend(f"  {key(table, row)}" for row in range(shown))
        shown = min(examples, self.before.num_rows)
        if shown:
            lines.append(f"changed (first {shown}):")
            for row in range(shown):
                lines.append(f"  {key(self.before, row)}")
                lines.extend(
                    f"    {name}: {_display(self.before[name][row])} -> "
                    f"{_display(self.after[name][row])}"
                    for name in self.changed_columns[row]
                )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "format_version": "1.1",
            "keys": list(self.keys),
            "ignored_columns": list(self.ignored),
            "counts": self.counts,
            "schema": [{"name": f.name, "type": str(f.type)} for f in self.inserted.schema],
            "sources": self.sources,
            "inserted": _rows(self.inserted),
            "removed": _rows(self.removed),
            "changed": [
                {"before": before, "after": after, "columns": list(columns)}
                for before, after, columns in zip(
                    _rows(self.before), _rows(self.after), self.changed_columns, strict=True
                )
            ],
        }

    def export(self, destination: str | Path, *, format: str = "both") -> Path:
        """Write to a new directory, remove partial output on failure, never overwrite."""
        if format not in {"json", "parquet", "both"}:
            raise ComparisonError("Output format must be json, parquet or both.")
        destination = Path(destination)
        try:
            destination.mkdir()  # Exclusive claim, including protection against racing writers.
        except FileExistsError:
            raise ComparisonError("Output already exists; choose a new directory.") from None
        try:
            if format in {"json", "both"}:
                (destination / "diff.json").write_text(
                    json.dumps(self.to_dict(), ensure_ascii=False, indent=2, allow_nan=False),
                    encoding="utf-8",
                )
            if format in {"parquet", "both"}:
                pq.write_table(self.inserted, destination / "inserted.parquet")
                pq.write_table(self.removed, destination / "removed.parquet")
                before = self.before.combine_chunks().to_struct_array()
                after = self.after.combine_chunks().to_struct_array()
                changed = pa.table(
                    {
                        "before": before,
                        "after": after,
                        "changed_columns": pa.array(
                            self.changed_columns, type=pa.list_(pa.string())
                        ),
                    }
                )
                pq.write_table(changed, destination / "changed.parquet")
                manifest = {
                    "format_version": "1.1",
                    "keys": self.keys,
                    "ignored_columns": self.ignored,
                    "counts": self.counts,
                    "sources": self.sources,
                }
                (destination / "manifest.json").write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
                )
        except Exception:
            shutil.rmtree(destination)
            raise
        return destination


def compare(
    before: pa.Table,
    after: pa.Table,
    *,
    keys: list[str] | tuple[str, ...],
    ignore: list[str] | tuple[str, ...] = (),
) -> Diff:
    """Compare Arrow tables with unique non-null keys and matching names/types.

    Insertions follow after order; removals and changes follow before order.
    Null equals null; NaN equals NaN in values. No floating-point tolerance.
    Columns in ``ignore`` are dropped from both tables before anything else, so they
    may also be missing from one side or change type; they are absent from the result.
    """
    if not isinstance(before, pa.Table) or not isinstance(after, pa.Table):
        raise ComparisonError("Inputs must be pyarrow.Table objects.")
    if isinstance(keys, str) or not keys or any(not isinstance(k, str) for k in keys):
        raise ComparisonError("Provide a nonempty sequence of key column names.")
    key_names = tuple(keys)
    if len(set(key_names)) != len(key_names):
        raise ComparisonError("Key column names must not repeat.")
    if isinstance(ignore, str) or any(not isinstance(name, str) for name in ignore):
        raise ComparisonError("Provide ignored columns as a sequence of names.")
    ignored = tuple(dict.fromkeys(ignore))
    if set(ignored) & set(key_names):
        raise ComparisonError("A key column cannot be ignored.")
    if isinstance(before, pa.Table) and isinstance(after, pa.Table) and ignored:
        if any(
            name not in before.column_names and name not in after.column_names for name in ignored
        ):
            raise ComparisonError("An ignored column does not exist in either input.")
        before = before.drop_columns([n for n in ignored if n in before.column_names])
        after = after.drop_columns([n for n in ignored if n in after.column_names])
    for table in (before, after):
        names = table.column_names
        if not names or len(set(names)) != len(names) or any(not name for name in names):
            raise ComparisonError("Column names must be nonempty and unique.")
        if not set(key_names).issubset(names):
            raise ComparisonError("A required key column is missing.")
        if any(not _supported(f.type) for f in table.schema):
            raise ComparisonError(
                "Unsupported Arrow type; nested and dictionary types are rejected."
            )
    if set(before.column_names) != set(after.column_names):
        raise ComparisonError(
            "Schemas differ: added or removed columns require explicit alignment."
        )
    after = after.select(before.column_names)
    if any(a.type != b.type for a, b in zip(before.schema, after.schema, strict=True)):
        raise ComparisonError("Schemas differ: column types must match without implicit coercion.")
    old, new = _index(before, key_names), _index(after, key_names)
    inserted = [index for key, index in new.items() if key not in old]
    removed = [index for key, index in old.items() if key not in new]
    changed_old: list[int] = []
    changed_new: list[int] = []
    columns: list[tuple[str, ...]] = []
    unchanged = 0
    values = [name for name in before.column_names if name not in key_names]
    for key, old_index in old.items():
        if key not in new:
            continue
        new_index = new[key]
        differences = tuple(
            name
            for name in values
            if not _equal(_value(before[name][old_index]), _value(after[name][new_index]))
        )
        if differences:
            changed_old.append(old_index)
            changed_new.append(new_index)
            columns.append(differences)
        else:
            unchanged += 1
    return Diff(
        key_names,
        _take(after, inserted),
        _take(before, removed),
        _take(before, changed_old),
        _take(after, changed_new),
        tuple(columns),
        unchanged,
        ignored=ignored,
    )


def _read(path: Path, *, delimiter: str, null_token: str | None) -> tuple[pa.Table, str]:
    if path.suffix.lower() not in {".csv", ".parquet"}:
        raise ComparisonError("Input must be a local CSV or Parquet file.")
    try:
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if path.suffix.lower() == ".parquet":
            return pq.read_table(pa.BufferReader(data)), digest
        reader = csv.reader(
            io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=delimiter, strict=True
        )
        names = next(reader, [])
        if not names or len(set(names)) != len(names) or any(not n for n in names):
            raise ComparisonError("CSV header must contain unique nonempty column names.")
        columns: list[list[str | None]] = [[] for _ in names]
        for row in reader:
            if len(row) != len(names):
                raise ComparisonError("CSV row width does not match its header.")
            for column, value in zip(columns, row, strict=True):
                column.append(None if null_token is not None and value == null_token else value)
        table = pa.Table.from_arrays([pa.array(c, type=pa.string()) for c in columns], names=names)
        return table, digest
    except ComparisonError:
        raise
    except Exception:
        raise ComparisonError(
            "Cannot read input; check file access, encoding and format."
        ) from None


def compare_files(
    before: str | Path,
    after: str | Path,
    *,
    keys: list[str] | tuple[str, ...],
    delimiter: str = ",",
    null_token: str | None = None,
    ignore: list[str] | tuple[str, ...] = (),
) -> Diff:
    """CSV is UTF-8 text, never type-inferred. Parquet retains its Arrow schema."""
    if len(delimiter) != 1 or delimiter in {"\r", "\n", '"'}:
        raise ComparisonError("CSV delimiter must be one character other than newline or quote.")
    old, old_hash = _read(Path(before), delimiter=delimiter, null_token=null_token)
    new, new_hash = _read(Path(after), delimiter=delimiter, null_token=null_token)
    diff = compare(old, new, keys=keys, ignore=ignore)
    diff.sources.update({"before": {"sha256": old_hash}, "after": {"sha256": new_hash}})
    return diff
