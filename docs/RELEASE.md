# Gate de liberação

Referência: PADROES.md do Open Data Engineering Toolkit.

- [x] API/CLI de comparação e exportação implementadas.
- [x] Contrato, limites e instruções reproduzíveis documentados.
- [x] Dados reais com versão, origem, checksum e licença documentados.
- [ ] CI verde em main após revisão/merge.
- [ ] Confirmar nome disponível e criar projeto/Trusted Publisher no TestPyPI e PyPI.
- [ ] Configurar ambiente pypi: revisor, tags v*, sem bypass de administradores.
- [ ] Aprovar versão candidata e publicar release/tag correspondente.

Testes/build/instalação limpa são executados no PR; o status efetivo é o da CI.
Nenhuma release ou publicação é disparada automaticamente por um merge.

Consulta ao endpoint `https://pypi.org/pypi/deltadiff/json` em 09/12/2026 retornou 404.
Isso não reserva o nome nem garante elegibilidade; reconfirmar ao publicar.
