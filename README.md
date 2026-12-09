# Delta — deltadiff

Compara duas versões de uma base por chave única e identifica registros inseridos,
removidos, alterados e inalterados. API Python e CLI locais, CSV/Parquet como entrada,
JSON e Parquet como saída. **0.1.0a1 — alpha, ainda não publicada no PyPI.**

Implementa [Toolkit #3](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit/issues/3),
com estrutura baseada no [ode-template](https://github.com/YUCAVALCANTE/ode-template).

## Instalação

Python 3.11+. Na raiz do checkout:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv/Scripts/Activate.ps1
python -m pip install .
```

A única dependência de execução é PyArrow. Depois de instalar, não há rede ou telemetria.

## Primeira execução reproduzível

```sh
python examples/real_data.py exemplo
```

Cria uma pasta nova com duas versões controladas de Palmer Penguins e exporta
`exemplo/diff/`. Resultado esperado: **1 inserido, 1 removido, 1 alterado, 342 inalterados**.
O exemplo roda offline, valida SHA-256 e documenta as modificações artificiais e a
[proveniência/licença dos dados](examples/data/PROVENANCE.md).

```sh
deltadiff exemplo/before.csv exemplo/after.csv --key record_id --null-token NA --output resultado
# Chave composta: --key municipio --key codigo
# Só JSON: --format json; só Parquet + manifesto: --format parquet
```

Saída padrão: contagens JSON. Código de saída 0 significa comparação/exportação bem-sucedida,
inclusive se houver diferenças; 2 significa erro. Mensagens não reproduzem valores de dados.
A pasta de saída deve ser nova e sua pasta pai deve existir. Entradas e saídas existentes
não são sobrescritas; falha de exportação remove a saída parcial criada por esta chamada.
A saída contém registros completos, portanto deve receber a mesma proteção que as entradas.

## API

```python
import pyarrow as pa
from deltadiff import compare, compare_files

old = pa.table({"id": [1, 2], "value": ["old", "same"]})
new = pa.table({"id": [1, 3], "value": ["new", "added"]})
diff = compare(old, new, keys=["id"])
assert diff.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 0}
diff.export("resultado-api")

# Arquivos locais:
# diff = compare_files('antes.parquet', 'depois.parquet', keys=['id'])
```

`Diff.inserted`, `removed`, `before` e `after` são tabelas Arrow. `before` e `after`
contêm apenas alterados, alinhados pela posição; `changed_columns` informa as colunas
alteradas de cada par. `unchanged` é a contagem de linhas idênticas. `to_dict()` produz
um relatório JSON serializável. `compare_files` registra SHA-256 dos bytes efetivamente lidos.

## Contrato de comparação

- Chave simples/composta, única em cada entrada; null, string vazia e float não finito
  na chave são erros. Espaços e caixa são preservados. Trocar a chave gera remoção + inserção.
- Mesmos nomes e tipos de colunas; ordem pode mudar. Adições/remoções de colunas e mudanças
  de tipo são erros. Não há coerção implícita. Metadata/nullable Arrow não definem mudanças.
- Igualdade exata; null = null, NaN = NaN, +0 = -0; null difere de NaN. Sem tolerância numérica.
- Inseridos seguem a ordem nova; removidos/alterados, a ordem antiga. Não exige ordenação.
- CSV UTF-8 (BOM aceito), cabeçalho obrigatório e único, largura de linhas estrita.
  Todas as colunas são strings: `001`, `NA` e string vazia são preservados por padrão.
  `--null-token NA` converte esse token em null; não distingue token entre aspas.
  `--delimiter ';'` altera o separador. Linha vazia e aspas não fechadas geram erro.
- Parquet preserva tipos escalares: booleanos, inteiros, floats, strings, binários,
  decimais, datas, horários, timestamps e durações. Não aceita nested, dictionary,
  extension ou união. Schema e fuso precisam coincidir. Nanossegundos são preservados.
- Comparar CSV com Parquet só funciona se o schema Parquet também for textual.
  Para normalizar tipos, carregue explicitamente com Arrow e use `compare`.

## Formatos de saída v1.0

`diff.json`: chaves, schema, checksums, contagens, registros inseridos/removidos e
alterados com `before`, `after` e `columns`. Inteiros e decimais usam
`{"type":"int64","value":"123"}`; temporais usam ticks inteiros como string e o tipo
Arrow inclui unidade/fuso; binários usam `base64`. NaN e infinitos usam `value` textual
(`nan`, `inf`, `-inf`). Null/string/bool/float finito mantêm os valores JSON correspondentes.
Isso evita perda de inteiros grandes, decimais e nanossegundos em consumidores JSON.

`inserted.parquet` e `removed.parquet`: schema das tabelas correspondentes.
`changed.parquet`: structs `before` e `after`, mais lista `changed_columns`.
`manifest.json`: versão do formato, chaves, contagens e checksums (quando comparou arquivos).
Arquivos vazios também são gravados com schema. `format='both'` é o padrão.

## Limites e evidência

Processamento em memória: tabelas, índices, estruturas temporárias e saídas precisam caber
na RAM. Não é streaming/distribuído. Não processa diretórios, URLs, partições Hive ou arquivos
Parquet criptografados. Não reconstrói dados nem decide como corrigir duplicatas/schema.
Nenhum log contém valores, mas arquivos de saída contêm os dados comparados.

[ADR do contrato](docs/adr/0001-comparison-contract.md) e
[benchmark reproduzível](benchmarks/README.md). Sem alegação de vantagem de desempenho.

## Desenvolvimento e publicação

```sh
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
mypy src
pytest -q
python -m build
twine check --strict dist/*
```

CI: Python 3.11–3.14 em Linux, Windows e macOS, qualidade, build e instalação limpa com
exemplo real. Dependabot e CodeQL configurados. PyArrow não fornece tipagem completa;
o mypy estrito verifica nosso código, com exceções explícitas para imports sem stubs
e chamadas sem anotações do PyArrow.

A publicação segue o template: release com tag igual à versão → TestPyPI → aprovação
no ambiente `pypi` → PyPI, via OIDC. Antes da primeira publicação, verificar disponibilidade
do nome, configurar Trusted Publishers em ambos os índices e ambiente `pypi` com revisor,
tags `v*` e sem bypass administrativo. **Essas configurações externas não são feitas pelo
workflow. Não publicar enquanto estiverem pendentes.** Ver [gate](docs/RELEASE.md).

Código Apache-2.0. Dados de referência CC0, com atribuição e condições documentadas separadamente.
