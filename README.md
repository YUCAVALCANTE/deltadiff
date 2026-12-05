# ode-template

Repositório-modelo dos pacotes do [Open Data Engineering Toolkit](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit).
Cada pacote novo começa daqui, já com estrutura `src/`, tipagem, testes, CI em Linux/Windows/macOS
e Python 3.11–3.14, build verificado com instalação limpa e publicação no TestPyPI/PyPI por
Trusted Publishing.

## Criar um pacote novo

1. **Use this template → Create a new repository**, com o nome da distribuição (ex.: `ode-delta`).
2. Clone e rode, na raiz:

   ```
   python renomear.py ode-delta
   ```

   Isso troca `ode-pacote`/`ode_pacote` pelo nome novo em todos os arquivos e renomeia a pasta.
3. Ajuste a descrição em `pyproject.toml` e o quickstart no README e no passo de fumaça do CI.
4. Crie os ambientes `testpypi` e `pypi` (Settings → Environments) e, no `pypi`, marque
   **Required reviewers**, desmarque **Allow administrators to bypass** e limite a tags `v*`.
5. Cadastre o *pending publisher* no [TestPyPI](https://test.pypi.org/manage/account/publishing/)
   e no [PyPI](https://pypi.org/manage/account/publishing/): owner `YUCAVALCANTE`, repositório,
   workflow `publicar.yml` e o ambiente correspondente.

## Publicar uma versão

1. Atualize `__version__` em `src/<modulo>/__init__.py` e o `CHANGELOG.md`.
2. Crie uma Release com a tag `v<versão>` (ex.: `v0.1.0`).
3. O workflow **Publicar** confere versão × tag, gera wheel e sdist, publica no TestPyPI e
   espera a aprovação no ambiente `pypi` para publicar no PyPI.
4. Na execução, **Review deployments → Approve** publica no PyPI; **Reject** encerra só com o
   TestPyPI. Versões de teste (`.devN`) devem ser rejeitadas.

Uma versão publicada no PyPI não pode ser substituída; erros se corrigem com uma versão nova.

## O que vem pronto

| Arquivo | Função |
|---|---|
| `pyproject.toml` | Metadados, licença Apache-2.0, extras `dev`, ruff, mypy estrito, pytest |
| `src/ode_pacote/` | Código; `py.typed` marca o pacote como tipado |
| `.github/workflows/ci.yml` | Lint, tipos, testes (3 sistemas × 4 versões), build e instalação limpa |
| `.github/workflows/publicar.yml` | TestPyPI → aprovação → PyPI, via OIDC |
| `.github/dependabot.yml` | Atualizações mensais de actions e dependências |
| `SECURITY.md`, `CONTRIBUTING.md`, templates | Governança mínima |
