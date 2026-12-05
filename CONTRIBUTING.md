# Como contribuir

1. Abra uma issue descrevendo o problema ou a proposta antes de um PR grande.
2. Ambiente: `python -m pip install -e ".[dev]"`.
3. Antes do PR: `ruff check .`, `ruff format .`, `mypy src` e `pytest`.
4. Toda mudança de comportamento precisa de teste e de uma linha no `CHANGELOG.md`.
5. Não inclua dados pessoais reais (CPF, nomes, endereços) em testes, exemplos ou issues.

Este pacote faz parte do [Open Data Engineering Toolkit](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit)
e segue os padrões comuns descritos lá.
