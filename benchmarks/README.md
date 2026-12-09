# Benchmark local

```sh
python benchmarks/compare.py 10000
```

Executa três repetições em tabelas Arrow já na memória. Compara com um baseline direto
de dicionários Python que converte as tabelas para registros e calcula as quatro contagens.
O Delta também materializa linhas de saída, portanto as cargas não são idênticas;
o baseline é uma referência de custo, não prova de superioridade. O teste garante
que as contagens coincidem. `tracemalloc` mede apenas alocações Python e exclui memória
nativa Arrow; não representa RSS total. Não mede instalação, leitura ou exportação.

`windows-python313.json` registra uma execução de referência, versões, CPU e volume.
Resultados dependem do ambiente. Reexecute para dimensionar sua própria carga.
