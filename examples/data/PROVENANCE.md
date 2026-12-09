# Proveniência — Palmer Penguins

- Arquivo: `penguins.csv`, 344 observações, distribuído sem alterações.
- Origem: [allisonhorst/palmerpenguins](https://github.com/allisonhorst/palmerpenguins).
- Versão: tag `v0.1.0`, commit `e5bfd5f2c7da95b0823e9501b9013eb2ef124fa7`.
- [URL imutável do CSV](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/e5bfd5f2c7da95b0823e9501b9013eb2ef124fa7/inst/extdata/penguins.csv).
- SHA-256: `f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93`.
- Obtido em 09/12/2026.
- Licença dos dados: **CC0**, conforme [DESCRIPTION](https://github.com/allisonhorst/palmerpenguins/blob/v0.1.0/DESCRIPTION)
  e [licença e informações de uso](https://github.com/allisonhorst/palmerpenguins/blob/v0.1.0/README.md#license).
- Autoria: Allison Marie Horst, Alison Presmanes Hill e Kristen B. Gorman (2020),
  *palmerpenguins: Palmer Archipelago (Antarctica) penguin data*, versão 0.1.0.
  Coleta: Kristen Gorman e Palmer Station LTER. DOI: https://doi.org/10.5281/zenodo.3960218.
- A origem pede observância das políticas de acesso LTER e contato com a pesquisadora
  em trabalhos de publicação/análise. Consulte os links de uso antes de pesquisa derivada.
  A licença Apache-2.0 do código não substitui a licença dos dados.

`real_data.py` verifica o checksum e cria duas versões **artificiais**: acrescenta
`record_id` pela ordem das linhas; remove ID 1; altera `body_mass_g` do ID 2 para
9999; reinsere a primeira observação sob ID 345. As mudanças só exercitam a ferramenta,
não são correções científicas nem revisões históricas do conjunto original.
