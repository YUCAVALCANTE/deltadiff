"""The Arrow path must give exactly the row-by-row reference results."""

import datetime as dt
import random
from decimal import Decimal

import pyarrow as pa
import pytest

from deltadiff import ComparisonError, compare, core


def both(old, new, keys):
    fast = core._classify_arrow(old, new, tuple(keys))
    slow = core._classify_python(old, new, tuple(keys))
    assert fast == slow
    return fast


def test_value_semantics_match_reference():
    nan, inf = float("nan"), float("inf")
    old = pa.table(
        {
            "id": [1, 2, 3, 4, 5, 6, 7],
            "f": [nan, 0.0, None, 1.5, nan, inf, None],
            "s": ["a", "b", None, "", "x", "y", None],
        }
    )
    new = pa.table(
        {
            "id": [7, 6, 5, 4, 3, 2, 1],
            "f": [None, inf, None, 1.5, nan, -0.0, nan],
            "s": [None, "y", "x", "", None, "b", "a"],
        }
    )
    inserted, removed, changed_old, _, columns, unchanged = both(old, new, ["id"])
    assert (inserted, removed) == ([], [])
    # id 3: None -> NaN differs (null != NaN); id 5: NaN -> None differs.
    assert changed_old == [2, 4] and columns == [("f",), ("f",)]
    assert unchanged == 5


def test_types_match_reference():
    old = pa.table(
        {
            "k": pa.array([b"\x00", b"\x01", b"\x02"], pa.binary()),
            "d": pa.array([Decimal("1.10"), Decimal("2.00"), None], pa.decimal128(5, 2)),
            "t": pa.array([0, 1, 2], pa.timestamp("ns", tz="UTC")),
            "day": pa.array([dt.date(2026, 1, 1)] * 3),
            "b": [True, False, None],
            "dur": pa.array([1, 2, 3], pa.duration("s")),
        }
    )
    new = old.set_column(
        1, "d", pa.array([Decimal("1.10"), Decimal("2.01"), None], pa.decimal128(5, 2))
    )
    new = new.set_column(2, "t", pa.array([0, 1, 3], pa.timestamp("ns", tz="UTC")))
    *_, columns, unchanged = both(old, new, ["k"])
    assert columns == [("d",), ("t",)] and unchanged == 1


def test_float_keys_negative_zero_and_composite_keys():
    old = pa.table({"a": [0.0, 1.0], "b": ["x", "y"], "v": [1, 2]})
    new = pa.table({"a": [-0.0, 1.0], "b": ["x", "z"], "v": [1, 2]})
    inserted, removed, _, _, _, unchanged = both(old, new, ["a", "b"])
    assert (inserted, removed, unchanged) == ([1], [1], 1)


def test_order_and_empty_tables():
    old = pa.table({"id": [5, 3, 9], "v": [1, 1, 1]})
    new = pa.table({"id": [8, 9, 1, 3], "v": [0, 2, 0, 1]})
    inserted, removed, changed_old, changed_new, _, _ = both(old, new, ["id"])
    assert inserted == [0, 2] and removed == [0]
    assert changed_old == [2] and changed_new == [1]
    empty = old.slice(0, 0)
    assert both(empty, empty, ["id"]) == ([], [], [], [], [], 0)
    keys_only = pa.table({"id": [1, 2]})
    assert both(keys_only, keys_only, ["id"])[-1] == 2


@pytest.mark.parametrize("seed", range(5))
def test_randomized_against_reference(seed):
    rng = random.Random(seed)
    values = [None, float("nan"), 0.0, -0.0, 1.5, "a", "", "b"]

    def table(ids):
        rows = [(i, rng.choice(values[:5]), rng.choice([None, "a", "", "b"])) for i in ids]
        return pa.table(
            {
                "id": [r[0] for r in rows],
                "f": pa.array([r[1] for r in rows], pa.float64()),
                "s": pa.array([r[2] for r in rows], pa.string()),
            }
        )

    old = table(rng.sample(range(400), 250))
    new = table(rng.sample(range(400), 250))
    both(old, new, ["id"])


@pytest.mark.parametrize("ids", [[1, 1], [1, None], ["", "x"], [float("nan"), 1.0]])
def test_key_errors_are_the_same(ids):
    bad = pa.table({"id": ids})
    good = bad.slice(0, 0)  # valid and empty
    for args in ((bad, good), (good, bad)):
        with pytest.raises(ComparisonError) as fast:
            core._classify_arrow(*args, ("id",))
        with pytest.raises(ComparisonError) as slow:
            core._classify_python(*args, ("id",))
        assert str(fast.value) == str(slow.value)


def test_fallback_when_arrow_kernel_is_missing(monkeypatch):
    def missing(*args, **kwargs):
        raise pa.ArrowNotImplementedError("no kernel")

    monkeypatch.setattr(core, "_classify_arrow", missing)
    old = pa.table({"id": [1, 2], "v": ["a", "b"]})
    new = pa.table({"id": [1, 3], "v": ["c", "d"]})
    assert compare(old, new, keys=["id"]).counts == {
        "inserted": 1,
        "removed": 1,
        "changed": 1,
        "unchanged": 0,
    }
