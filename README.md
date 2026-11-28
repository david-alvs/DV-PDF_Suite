# DV-PDF Suite

Suíte desktop moderna, leve, ágil e 100% offline para visualização, organização e manipulação completa de documentos PDF.

## Requisitos e Ambiente (`uv` + VS Code)

Este projeto utiliza **[uv](https://docs.astral.sh/uv/)** para gerenciamento de ambiente e dependências com Python 3.12+.

```bash
# 1. Instalar dependências e criar o ambiente virtual (.venv)
uv sync

# 2. Executar a aplicação
uv run python main.py

# 3. Verificar lint/formatação e testes
uv run ruff check .
uv run pytest
```

## Documentação

- [AGENTS.md](AGENTS.md) — Guia de arquitetura, padrões e continuidade para chats de IA
- [docs/REGRAS_DE_NEGOCIO.md](docs/REGRAS_DE_NEGOCIO.md) — Regras de negócio, requisitos funcionais e roadmap
- [docs/STATUS.md](docs/STATUS.md) — Status atual do projeto e ponto de retomada

## Autor

- **David Alves** — [GitHub](https://github.com/david-alvs)
