# Delta — deltadiff

[English](README.md) · Compara duas versões de uma base por chave única e identifica registros inseridos,
removidos, alterados e inalterados. API Python e CLI locais, CSV/Parquet como entrada,
JSON e Parquet como saída. **0.1.0a3 — alpha, no PyPI como pré-release.**

Implementa [Toolkit #3](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit/issues/3),
com estrutura baseada no [ode-template](https://github.com/YUCAVALCANTE/ode-template).

## Instalação

Python 3.11+:

```sh
python -m pip install --pre deltadiff
```

Para o exemplo abaixo, use um clone do repositório (`python -m pip install .` na raiz).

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

`--output` é opcional: sem ele, nada é gravado e só o resultado é impresso.

```sh
deltadiff antes.csv depois.csv --key id --summary          # resumo legível, sem valores
deltadiff antes.csv depois.csv --key id --show 5           # + até 5 exemplos por categoria
deltadiff esperado.parquet atual.parquet --key id --ignore-column carregado_em --fail-on-diff
```

Saída padrão: contagens JSON; `--summary` troca por um resumo legível com contagens e colunas
alteradas. Mensagens não reproduzem valores de dados, exceto os exemplos pedidos com `--show N`
(chave e valores antes/depois). `--ignore-column` (repetível) tira colunas como carimbos de
carga da comparação; a coluna ignorada pode existir só de um lado ou mudar de tipo e fica fora
do resultado. Códigos de saída: 0 sucesso; 1 com `--fail-on-diff` quando há qualquer linha
inserida, removida ou alterada (útil como teste de regressão de dados em CI); 2 erro.
A pasta de saída deve ser nova e sua pasta pai deve existir. Entradas e saídas existentes
não são sobrescritas; falha de exportação remove a saída parcial criada por esta chamada.
A saída contém registros completos, portanto deve receber a mesma proteção que as entradas.

## API

```python
import pyarrow as pa
from deltadiff import compare, compare_files

old = pa.table({"id": [1, 2], "value": ["old", "same"], "ts": [1, 1]})
new = pa.table({"id": [1, 3], "value": ["new", "added"], "ts": [2, 2]})
diff = compare(old, new, keys=["id"], ignore=["ts"])
assert diff.counts == {"inserted": 1, "removed": 1, "changed": 1, "unchanged": 0}
print(diff.summary(examples=3))
diff.export("resultado-api")

# Arquivos locais:
# diff = compare_files('antes.parquet', 'depois.parquet', keys=['id'])
```

`Diff.inserted`, `removed`, `before` e `after` são tabelas Arrow. `before` e `after`
contêm apenas alterados, alinhados pela posição; `changed_columns` informa as colunas
alteradas de cada par. `unchanged` é a contagem de linhas idênticas e `has_differences` diz se algo mudou.
`summary(examples=N)` produz o resumo legível. `to_dict()` produz
um relatório JSON serializável. `compare_files` registra SHA-256 dos bytes efetivamente lidos.

## Contrato de comparação

- Chave simples/composta, única em cada entrada; null, string vazia e float não finito
  na chave são erros. Espaços e caixa são preservados. Trocar a chave gera remoção + inserção.
- Mesmos nomes e tipos de colunas; ordem pode mudar. Adições/remoções de colunas e mudanças
  de tipo são erros, salvo em colunas ignoradas. Não há coerção implícita. Metadata/nullable Arrow não definem mudanças.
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

## Formatos de saída v1.1

`diff.json`: chaves, colunas ignoradas, schema, checksums, contagens, registros inseridos/removidos e
alterados com `before`, `after` e `columns`. Inteiros e decimais usam
`{"type":"int64","value":"123"}`; temporais usam ticks inteiros como string e o tipo
Arrow inclui unidade/fuso; binários usam `base64`. NaN e infinitos usam `value` textual
(`nan`, `inf`, `-inf`). Null/string/bool/float finito mantêm os valores JSON correspondentes.
Isso evita perda de inteiros grandes, decimais e nanossegundos em consumidores JSON.

`inserted.parquet` e `removed.parquet`: schema das tabelas correspondentes.
`changed.parquet`: structs `before` e `after`, mais lista `changed_columns`.
`manifest.json`: versão do formato, chaves, contagens e checksums (quando comparou arquivos).
Arquivos vazios também são gravados com schema. `format='both'` é o padrão.
A v1.1 só acrescenta `ignored_columns` à v1.0.

## Limites e evidência

Processamento em memória: tabelas, índices, estruturas temporárias e saídas precisam caber
na RAM. As chaves são pareadas por hash join do Arrow e as colunas comparadas com kernels
do Arrow; tipos sem kernel usam um caminho linha a linha equivalente. Não é streaming/distribuído. Não processa diretórios, URLs, partições Hive ou arquivos
Parquet criptografados. Não reconstrói dados nem decide como corrigir duplicatas/schema.
Nenhum log contém valores (exceto os exemplos pedidos com `--show`), mas arquivos de saída contêm os dados comparados.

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
no ambiente `pypi` → PyPI, via OIDC (sem tokens). Trusted Publishers nos dois índices e
ambiente `pypi` com revisor, tags `v*` e sem bypass administrativo estão configurados desde
a 0.1.0a1 (09/12/2026). Ver [gate](docs/RELEASE.md).

Código Apache-2.0. Dados de referência CC0, com atribuição e condições documentadas separadamente.
