# deltadiff

**Exact, keyed comparison of two versions of a CSV or Parquet dataset: which rows were
inserted, removed or changed, and in which columns. Local, typed, no silent coercion.**

[Português](https://github.com/YUCAVALCANTE/deltadiff/blob/main/README.pt-BR.md)
· [Changelog](https://github.com/YUCAVALCANTE/deltadiff/blob/main/CHANGELOG.md)
· Part of the [Open Data Engineering Toolkit](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit)

> **Status: alpha (0.1.0a3).** Tested on Linux, Windows and macOS with Python 3.11–3.14.
> The API may still change before 0.1.0.

```sh
python -m pip install --pre deltadiff
```

The only runtime dependency is PyArrow. No network access or telemetry after installation.

## Quick start

```sh
deltadiff before.csv after.csv --key id --summary
```

```text
inserted 1 | removed 1 | changed 1 | unchanged 1
changed columns: price (1)
```

Add `--show 5` to see up to five example rows per category, with their key and the values that
changed (`price: "40" -> "42"`). Without `--show`, nothing printed contains dataset values.

### Use it as a data regression test

```sh
deltadiff expected.parquet actual.parquet --key id --ignore-column loaded_at --fail-on-diff
```

| Exit code | Meaning |
| --- | --- |
| 0 | Comparison succeeded (with `--fail-on-diff`: and nothing differs) |
| 1 | `--fail-on-diff` and at least one row was inserted, removed or changed |
| 2 | Error: invalid input, duplicate or null keys, schema mismatch, unwritable output |

`--ignore-column` (repeatable) leaves columns such as load timestamps out of the comparison. An
ignored column may also exist on only one side or change type; it is absent from the result.

### Save the full result

```sh
deltadiff before.csv after.csv --key id --output result            # JSON + Parquet
deltadiff before.csv after.csv --key municipio --key codigo --output result --format json
deltadiff before.csv after.csv --key record_id --null-token NA --delimiter ";" --output result
```

The output directory must be new; existing files are never overwritten, and a failed export
removes the partial output. Outputs hold complete records: protect them like the inputs.

## Python API

```python
import pyarrow as pa
from deltadiff import compare, compare_files

old = pa.table({"id": [1, 2], "value": ["old", "same"], "ts": [1, 1]})
new = pa.table({"id": [1, 3], "value": ["new", "added"], "ts": [2, 2]})
diff = compare(old, new, keys=["id"], ignore=["ts"])
assert diff.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 0}
print(diff.summary(examples=3))
diff.export("result-api")

# diff = compare_files("before.parquet", "after.parquet", keys=["id"])
```

`Diff.inserted`, `removed`, `before` and `after` are Arrow tables; `before`/`after` hold only
changed rows, aligned by position, and `changed_columns` lists the columns that changed in each
pair. `unchanged` is a count, `has_differences` a boolean, `to_dict()` a JSON-ready report.
`compare_files` records the SHA-256 of the bytes it actually read.

## Comparison contract

- Simple or composite key, unique on each side. Null, empty string or non-finite float in a key
  is an error. Whitespace and case are kept: changing a key means one removal plus one insertion.
- Same column names and types; order may differ. Added or removed columns and type changes are
  errors (unless the column is ignored). No implicit coercion.
- Exact equality: null = null, NaN = NaN, +0 = -0, null ≠ NaN. No numeric tolerance yet.
- Inserted rows follow the new order; removed and changed rows follow the old order.
- CSV: UTF-8 (BOM accepted), unique header, strict row width. Every column is read as text, so
  `001`, `NA` and empty strings are preserved; `--null-token` turns one token into null.
- Parquet keeps scalar types (booleans, integers, floats, strings, binaries, decimals, dates,
  times, timestamps and durations, nanoseconds included). Nested, dictionary, extension and union
  types are rejected. To compare CSV with typed Parquet, load both with Arrow and call `compare`.

## Output formats 1.1

`diff.json`: keys, ignored columns, schema, checksums, counts, inserted and removed records, and
changed records with `before`, `after` and `columns`. Integers and decimals are encoded as
`{"type": "int64", "value": "123"}`, temporal values as integer ticks with their Arrow type,
binaries as base64, and NaN/infinities as text, so no JSON consumer loses precision.
`inserted.parquet`, `removed.parquet`, `changed.parquet` (structs `before`/`after` plus
`changed_columns`) and `manifest.json`. Version 1.1 only adds `ignored_columns` to 1.0.

## Limits

Everything happens in memory: inputs, indexes and outputs must fit in RAM. Keys are matched
with an Arrow hash join and columns are compared with Arrow kernels; types without a kernel fall
back to an equivalent row-by-row path. No streaming,
directories, URLs, Hive partitions or encrypted Parquet. deltadiff does not decide how to fix
duplicates or schema differences. See the
[contract ADR](https://github.com/YUCAVALCANTE/deltadiff/blob/main/docs/adr/0001-comparison-contract.md)
and the [reproducible benchmark](https://github.com/YUCAVALCANTE/deltadiff/blob/main/benchmarks/README.md),
which makes no performance claims. A runnable example with real data (Palmer Penguins, CC0) is in
[`examples/`](https://github.com/YUCAVALCANTE/deltadiff/tree/main/examples).

## Development

```sh
python -m pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy src && pytest -q
python -m build && twine check --strict dist/*
```

Releases follow the [release gate](https://github.com/YUCAVALCANTE/deltadiff/blob/main/docs/RELEASE.md):
a GitHub release whose tag matches the version publishes to TestPyPI and, after maintainer
approval in the `pypi` environment, to PyPI, with Trusted Publishing (no tokens).

Code under Apache-2.0. Reference data CC0, with attribution documented separately.
