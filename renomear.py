"""Troca o nome-modelo pelo nome do pacote novo: python renomear.py ode-delta"""

import re
import sys
from pathlib import Path

if len(sys.argv) != 2 or not re.fullmatch(r"ode-[a-z0-9]+(-[a-z0-9]+)*", sys.argv[1]):
    raise SystemExit("uso: python renomear.py ode-<nome>")
dist = sys.argv[1]
modulo = dist.replace("-", "_")
raiz = Path(__file__).parent
ignorar = {".git", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache", ".venv"}
for p in raiz.rglob("*"):
    if (
        not p.is_file()
        or ignorar & set(p.parts)
        or p.suffix not in {".py", ".toml", ".md", ".yml", ""}
    ):
        continue
    try:
        t = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    novo = t.replace("ode-pacote", dist).replace("ode_pacote", modulo)
    if novo != t:
        p.write_text(novo, encoding="utf-8", newline="\n")
(raiz / "src" / "ode_pacote").rename(raiz / "src" / modulo)
(raiz / "tests" / "test_pacote.py").rename(
    raiz / "tests" / f"test_{modulo.removeprefix('ode_')}.py"
)
Path(__file__).unlink()
print(f"Pacote renomeado para {dist} ({modulo}). Revise o pyproject e o README.")
