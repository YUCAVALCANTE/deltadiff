import json
import subprocess
import sys
from pathlib import Path


def test_real_data_example(tmp_path):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "examples/real_data.py"), str(tmp_path / "example")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "inserted": 1,
        "removed": 1,
        "changed": 1,
        "unchanged": 342,
    }
