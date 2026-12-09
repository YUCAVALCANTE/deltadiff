# ADR 0001 — comparação exata por chave, em memória

Status: aceito para a alpha da v0.1.

Usar PyArrow como representação de tabelas e leitor/escritor Parquet. CSV é lido
estritamente como UTF-8 textual: inferir tipos perderia zeros à esquerda e misturaria
identificadores com medidas. Conversão de tipos deve ser explícita antes de comparar.

Chave simples ou composta, única em cada entrada. Recusar null, string vazia e
float não finito em qualquer componente. Usar tuplas de valores, sem concatenar
strings ou aceitar correspondência probabilística. Mudança de chave é remoção + inserção.

Exigir os mesmos nomes e tipos de colunas; aceitar reordenação. Comparar valores
exatos: null = null, NaN = NaN, +0 = -0, sem tolerância numérica ou normalização textual.
Metadata Arrow e nullable não definem alteração de linha. Recusar tipos aninhados,
dictionary e extension na v0.1. Timestamps/datas/durações usam ticks inteiros para
evitar perda de nanossegundos; os tipos (incluindo fuso) precisam coincidir.

Saída determinística: inseridos na ordem nova, removidos/alterados na ordem antiga.
Parquet mantém tipos e agrupa antes/depois em structs. JSON marca inteiros, decimais,
temporais, binários e floats não finitos explicitamente para evitar perda de precisão.
O formato JSON é um relatório tipado documentado, não JSON comum de registros inferidos.

Complexidade esperada O((n+m)×c) em tempo e memória; há tabelas, índices e cópias de
saída em memória. Não é um motor distribuído, streaming ou adequado a arquivos que
não cabem na RAM. Benchmark compara com dicionários Python e inclui a conversão de
tabelas em registros no baseline. Nenhuma alegação de superioridade de desempenho.
