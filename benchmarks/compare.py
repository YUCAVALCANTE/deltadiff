"""Small reproducible comparison against direct Python dictionaries; no claims of speedup."""

import json
import platform
import statistics
import sys
import time
import tracemalloc

import pyarrow as pa

from deltadiff import __version__, compare


def main() -> None:
    size = int(sys.argv[1]) if len(sys.argv) > 1 else 10000
    old = pa.table({"id": range(size), "v": [f"v{i}" for i in range(size)]})
    new = pa.table({"id": range(1, size + 1), "v": [f"v{i + 1}" for i in range(size)]})

    def baseline():
        left = {r["id"]: r for r in old.to_pylist()}
        right = {r["id"]: r for r in new.to_pylist()}
        return {
            "inserted": sum(k not in left for k in right),
            "removed": sum(k not in right for k in left),
            "changed": sum(left[k] != right[k] for k in left.keys() & right.keys()),
            "unchanged": sum(left[k] == right[k] for k in left.keys() & right.keys()),
        }

    results = {}
    for name, function in [
        ("deltadiff", lambda: compare(old, new, keys=["id"]).counts),
        ("python_dict_counts", baseline),
    ]:
        times = []
        for _ in range(3):
            start = time.perf_counter()
            counts = function()
            times.append(time.perf_counter() - start)
        tracemalloc.start()
        function()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        results[name] = {
            "median_seconds": statistics.median(times),
            "python_peak_bytes": peak,
            "counts": counts,
        }
    assert results["deltadiff"]["counts"] == results["python_dict_counts"]["counts"]
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "cpu": platform.processor(),
                "python": platform.python_version(),
                "pyarrow": pa.__version__,
                "deltadiff": __version__,
                "rows_per_input": size,
                "columns": 2,
                "repeats": 3,
                "results": results,
                "limitations": "In-memory only; no I/O; tracemalloc excludes Arrow native "
                "memory; baseline returns counts while deltadiff materializes row sets.",
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
