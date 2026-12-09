import hashlib
import json
import math
import random
import subprocess
import sys
from decimal import Decimal

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from deltadiff import ComparisonError, compare, compare_files


def test_classification_and_order():
    old = pa.table({"id": [3, 1, 2], "name": ["old", "keep", "gone"], "v": [1, None, 2]})
    new = pa.table({"v": [5, None, 4], "id": [4, 1, 3], "name": ["new", "keep", "changed"]})
    result = compare(old, new, keys=["id"])
    assert result.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 1}
    assert result.inserted["id"].to_pylist() == [4]
    assert result.removed["id"].to_pylist() == [2]
    assert result.before["id"].to_pylist() == [3]
    assert result.changed_columns == (("name", "v"),)
    assert old.column_names == ["id", "name", "v"]
    assert new.column_names == ["v", "id", "name"]


def test_composite_keys_and_delimiter_collisions():
    old = pa.table({"a": ["x|y", "x"], "b": ["z", "y|z"], "v": [1, 2]})
    new = old.take([1, 0])
    assert compare(old, new, keys=["a", "b"]).unchanged == 2


@pytest.mark.parametrize(
    "ids", [[1, 1], [1, None], ["", "x"], [float("nan"), 1.0], [float("inf"), 1.0]]
)
@pytest.mark.parametrize("side", ["before", "after"])
def test_rejects_ambiguous_keys(ids, side):
    bad = pa.table({"id": ids})
    good = bad.slice(1, 1)
    with pytest.raises(ComparisonError):
        compare(bad if side == "before" else good, bad if side == "after" else good, keys=["id"])


@pytest.mark.parametrize("keys", [[], ["missing"], ["id", "id"], "id"])
def test_key_contract(keys):
    table = pa.table({"id": [1]})
    with pytest.raises(ComparisonError):
        compare(table, table, keys=keys)


def test_schema_changes_are_errors():
    old = pa.table({"id": [1], "value": [2]})
    for new in [
        pa.table({"id": [1]}),
        pa.table({"id": [1], "value": [2.0]}),
        pa.table({"id": [1], "value": [[2]]}),
    ]:
        with pytest.raises(ComparisonError):
            compare(old, new, keys=["id"])
    duplicate = pa.Table.from_arrays([pa.array([1]), pa.array([1])], names=["id", "id"])
    with pytest.raises(ComparisonError):
        compare(duplicate, duplicate, keys=["id"])


def test_empty_tables_and_empty_exports(tmp_path):
    empty = pa.table({"id": pa.array([], type=pa.int64()), "v": pa.array([], type=pa.string())})
    diff = compare(empty, empty, keys=["id"])
    assert sum(diff.counts.values()) == 0
    diff.export(tmp_path / "empty")
    assert pq.read_table(tmp_path / "empty/changed.parquet").num_rows == 0
    one = pa.table({"id": [1], "v": ["x"]})
    assert compare(empty, one, keys=["id"]).counts["inserted"] == 1
    assert compare(one, empty, keys=["id"]).counts["removed"] == 1


def test_null_nan_and_exact_float_semantics():
    old = pa.table({"id": [1, 2, 3, 4], "v": [None, float("nan"), 0.0, 0.3]})
    new = pa.table({"id": [1, 2, 3, 4], "v": [None, float("nan"), -0.0, 0.1 + 0.2]})
    diff = compare(old, new, keys=["id"])
    assert diff.unchanged == 3
    assert diff.before["id"].to_pylist() == [4]
    changed = compare(old, pa.table({"id": [1, 2, 3, 4], "v": [1.0, None, 0.0, 0.3]}), keys=["id"])
    assert changed.counts["changed"] == 2


def test_nanosecond_precision_and_json_special_values(tmp_path):
    old = pa.table(
        {
            "id": [2**63 - 1],
            "ts": pa.array([1], type=pa.timestamp("ns", tz="UTC")),
            "money": pa.array([Decimal("1.23")], type=pa.decimal128(10, 2)),
            "bytes": [b"\x00\xff"],
            "v": [float("nan")],
        }
    )
    new = old.set_column(1, "ts", pa.array([2], type=pa.timestamp("ns", tz="UTC")))
    diff = compare(old, new, keys=["id"])
    assert diff.changed_columns == (("ts",),)
    diff.export(tmp_path / "diff")
    data = json.loads((tmp_path / "diff/diff.json").read_text())
    row = data["changed"][0]["before"]
    assert row["id"]["value"] == str(2**63 - 1)
    assert row["ts"]["value"] == "1"
    assert row["money"]["value"] == "1.23"
    assert row["bytes"]["base64"] == "AP8="
    assert row["v"]["value"] == "nan"
    typed = pq.read_table(tmp_path / "diff/changed.parquet")
    assert typed["before"].type["ts"].type == pa.timestamp("ns", tz="UTC")
    assert typed["before"].combine_chunks().field("ts").cast(pa.int64()).to_pylist() == [1]
    assert math.isnan(typed["before"][0]["v"].as_py())


def test_csv_lossless_and_sources(tmp_path):
    old = tmp_path / "old.csv"
    new = tmp_path / "new.csv"
    old.write_text('id,value\n001,"Olá, mundo"\n002,NA\n', encoding="utf-8")
    new.write_text('id,value\n001,"Olá, mundo"\n002,\n003,"a\nb"\n', encoding="utf-8", newline="")
    original = old.read_bytes()
    diff = compare_files(old, new, keys=["id"])
    assert diff.before["id"].to_pylist() == ["002"]
    assert diff.before["value"].to_pylist() == ["NA"]
    assert diff.after["value"].to_pylist() == [""]
    assert diff.inserted["value"].to_pylist() == ["a\nb"]
    assert old.read_bytes() == original
    assert diff.sources["before"]["sha256"] == hashlib.sha256(original).hexdigest()


def test_csv_null_option_and_bom_delimiter(tmp_path):
    source = tmp_path / "bom.csv"
    source.write_text("id;v\n001;NA\n", encoding="utf-8-sig")
    diff = compare_files(source, source, keys=["id"], delimiter=";", null_token="NA")
    assert diff.unchanged == 1
    with pytest.raises(ComparisonError):
        compare_files(source, source, keys=["id"], delimiter="::")


@pytest.mark.parametrize(
    "text", ["", "id,id\n1,1\n", "id,v\n1\n", "id,v\n1,2,3\n", 'id,v\n1,"unterminated', "id,v\n\n"]
)
def test_malformed_csv(tmp_path, text):
    source = tmp_path / "bad.csv"
    source.write_text(text)
    with pytest.raises(ComparisonError):
        compare_files(source, source, keys=["id"])


def test_parquet_files_and_input_preservation(tmp_path):
    old, new = tmp_path / "old.parquet", tmp_path / "new.parquet"
    pq.write_table(pa.table({"id": [1, 2], "v": [True, False]}), old)
    pq.write_table(pa.table({"id": [1, 3], "v": [False, True]}), new)
    hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (old, new)]
    diff = compare_files(old, new, keys=["id"])
    assert diff.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 0}
    assert hashes == [hashlib.sha256(p.read_bytes()).hexdigest() for p in (old, new)]
    with pytest.raises(ComparisonError):
        diff.export(old)


def test_atomic_cleanup_and_existing_output(tmp_path, monkeypatch):
    diff = compare(pa.table({"id": [1]}), pa.table({"id": [2]}), keys=["id"])
    output = tmp_path / "result"
    diff.export(output, format="json")
    existing = (output / "diff.json").read_bytes()
    with pytest.raises(ComparisonError):
        diff.export(output)
    assert (output / "diff.json").read_bytes() == existing

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(pq, "write_table", fail)
    with pytest.raises(OSError):
        diff.export(tmp_path / "failed")
    assert not (tmp_path / "failed").exists()


def test_randomized_against_direct_dictionary_baseline():
    rng = random.Random(42)
    for _ in range(40):
        old = {key: rng.randrange(5) for key in rng.sample(range(30), 20)}
        new = {key: rng.randrange(5) for key in rng.sample(range(30), 20)}
        diff = compare(
            pa.table({"id": list(old), "v": list(old.values())}),
            pa.table({"id": list(new), "v": list(new.values())}),
            keys=["id"],
        )
        assert diff.inserted["id"].to_pylist() == [k for k in new if k not in old]
        assert diff.removed["id"].to_pylist() == [k for k in old if k not in new]
        assert diff.before["id"].to_pylist() == [k for k in old if k in new and old[k] != new[k]]
        assert diff.unchanged == sum(old[k] == new[k] for k in old.keys() & new.keys())


def test_cli_success_and_private_errors(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("id,v\nsecret-key,secret-value\n")
    args = [
        sys.executable,
        "-m",
        "deltadiff",
        str(source),
        str(source),
        "--key",
        "id",
        "--output",
        str(tmp_path / "out"),
    ]
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["unchanged"] == 1
    assert "secret" not in result.stdout
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 2
    assert "secret" not in result.stderr
    assert "Traceback" not in result.stderr
