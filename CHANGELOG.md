# Changelog

Todas as mudanças relevantes seguem Keep a Changelog e SemVer.

## [0.1.0a2] - 2026-12-09

### Added
- `--ignore-column` e `compare(..., ignore=[...])`: colunas fora da comparação, mesmo que existam
  só de um lado ou mudem de tipo.
- `--fail-on-diff`: código de saída 1 quando há diferenças, para testes de regressão em CI.
- `--summary`, `--show N` e `Diff.summary()`: resumo legível; valores só com exemplos pedidos.
- `Diff.has_differences`; `ignored_columns` nos formatos de saída 1.1.
- README em inglês para o PyPI (português em `README.pt-BR.md`) e palavras-chave.

### Changed
- `--output` passa a ser opcional: sem ele, a CLI só imprime o resultado.
- A CLI não falha ao imprimir valores fora da codificação do terminal (por exemplo, cp1252).

## [0.1.0a1] - 2026-12-09

### Added
- Comparação exata de CSV/Parquet por chave única simples ou composta.
- API e CLI com contagens, pares antes/depois e colunas alteradas.
- Exportação JSON tipada e Parquet, checksums e proteção contra sobrescrita.
- Casos sintéticos, exemplo real com proveniência e benchmark comparável.
- CI multiplataforma, build, CodeQL e publicação OIDC baseada no ode-template.

Versão alpha: publicação em índices pendente de configuração e aprovação do mantenedor.
