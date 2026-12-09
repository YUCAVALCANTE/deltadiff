import json
import subprocess
import sys

import pyarrow as pa
import pytest

from deltadiff import ComparisonError, compare


def run(*args):
    return subprocess.run(
        [sys.executable, "-m", "deltadiff", *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


@pytest.fixture
def versions(tmp_path):
    before = tmp_path / "before.csv"
    after = tmp_path / "after.csv"
    before.write_text(
        "id,price,loaded_at\n001,40,2026-12-01\n002,1,2026-12-01\n003,5,2026-12-01\n",
        encoding="utf-8",
    )
    after.write_text(
        "id,price,loaded_at\n001,42,2026-12-09\n003,5,2026-12-09\n004,30,2026-12-09\n",
        encoding="utf-8",
    )
    return before, after


def test_ignore_columns_are_left_out():
    old = pa.table({"id": [1, 2], "v": ["a", "b"], "ts": [1, 1]})
    new = pa.table({"id": [1, 2], "v": ["a", "c"], "ts": [2, 2]})
    assert compare(old, new, keys=["id"]).counts["changed"] == 2
    result = compare(old, new, keys=["id"], ignore=["ts"])
    assert result.counts == {"inserted": 0, "removed": 0, "changed": 1, "unchanged": 1}
    assert result.changed_columns == (("v",),)
    assert result.ignored == ("ts",)
    assert "ts" not in result.before.column_names
    assert result.to_dict()["ignored_columns"] == ["ts"]
    assert old.column_names == ["id", "v", "ts"]


def test_ignored_column_may_exist_on_one_side_or_change_type():
    old = pa.table({"id": [1], "v": ["a"], "extra": ["x"]})
    new = pa.table({"id": [1], "v": ["a"], "loaded": [3]})
    assert compare(old, new, keys=["id"], ignore=["extra", "loaded"]).unchanged == 1
    old = pa.table({"id": [1], "ts": ["2026"]})
    new = pa.table({"id": [1], "ts": [2026]})
    assert compare(old, new, keys=["id"], ignore=["ts"]).unchanged == 1


@pytest.mark.parametrize(
    ("ignore", "message"),
    [(["id"], "key column"), (["nope"], "does not exist"), ("ts", "sequence")],
)
def test_ignore_contract(ignore, message):
    table = pa.table({"id": [1], "ts": [1]})
    with pytest.raises(ComparisonError, match=message):
        compare(table, table, keys=["id"], ignore=ignore)


def test_summary_without_values_holds_no_data():
    old = pa.table({"id": ["secret-1", "k"], "v": ["secret-a", "same"]})
    new = pa.table({"id": ["secret-1", "n"], "v": ["secret-b", "new"]})
    result = compare(old, new, keys=["id"])
    text = result.summary()
    assert text.splitlines()[0] == "inserted 1 | removed 1 | changed 1 | unchanged 0"
    assert "changed columns: v (1)" in text
    assert "secret" not in text
    assert result.has_differences
    detailed = result.summary(examples=5)
    assert 'id="secret-1"' in detailed
    assert 'v: "secret-a" -> "secret-b"' in detailed
    assert 'id="n"' in detailed and 'id="k"' in detailed
    with pytest.raises(ComparisonError):
        result.summary(examples=-1)


def test_summary_limits_examples_and_formats_nulls():
    old = pa.table({"id": [1, 2, 3], "v": [None, 1.5, 2.0]})
    new = pa.table({"id": [1, 2, 3], "v": [1.0, None, 3.0]})
    detailed = compare(old, new, keys=["id"]).summary(examples=2)
    assert "changed (first 2):" in detailed
    assert "v: null -> 1.0" in detailed
    assert "v: 1.5 -> null" in detailed
    assert "id=3" not in detailed


def test_identical_inputs_have_no_differences():
    table = pa.table({"id": [1], "v": [1]})
    assert not compare(table, table, keys=["id"]).has_differences


def test_cli_fail_on_diff_and_ignore(versions):
    before, after = versions
    result = run(before, after, "--key", "id", "--fail-on-diff")
    assert result.returncode == 1, result.stderr
    assert json.loads(result.stdout) == {"inserted": 1, "removed": 1, "changed": 2, "unchanged": 0}
    result = run(before, after, "--key", "id", "--ignore-column", "loaded_at")
    assert result.returncode == 0
    assert json.loads(result.stdout)["unchanged"] == 1
    result = run(before, before, "--key", "id", "--fail-on-diff")
    assert result.returncode == 0


def test_cli_summary_and_show(versions, tmp_path):
    before, after = versions
    result = run(before, after, "--key", "id", "--ignore-column", "loaded_at", "--summary")
    assert result.returncode == 0
    assert "changed columns: price (1)" in result.stdout
    assert "ignored columns: loaded_at" in result.stdout
    assert "001" not in result.stdout
    result = run(before, after, "--key", "id", "--ignore-column", "loaded_at", "--show", "3")
    assert 'id="001"' in result.stdout
    assert 'price: "40" -> "42"' in result.stdout
    assert not (tmp_path / "out").exists()
    result = run(before, after, "--key", "id", "--show", "-1")
    assert result.returncode == 2


def test_cli_errors_keep_exit_code_two(versions):
    before, after = versions
    result = run(before, after, "--key", "id", "--ignore-column", "id", "--fail-on-diff")
    assert result.returncode == 2
    assert "Traceback" not in result.stderr
