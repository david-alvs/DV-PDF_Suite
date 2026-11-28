# Instruções do Projeto — DV-PDF Suite

Antes de responder ou editar código neste repositório, leia e siga rigorosamente:
1. `AGENTS.md` (padrões técnicos, ambiente `uv`, arquitetura e protocolo de handover).
2. `docs/STATUS.md` (estado atual do desenvolvimento e próximo passo exato).
3. `docs/REGRAS_DE_NEGOCIO.md` (regras de negócio, requisitos funcionais e roadmap).

Regras rápidas:
- Use sempre `uv` (`uv sync`, `uv add`, `uv run ...`). Nunca use `pip` ou `requirements.txt`.
- Branch principal oficial: `main`. Crie branches sempre que necessário, faça commits semânticos e envie com `git push` após validar com `ruff` e `pytest`.
- Responda ao usuário e escreva textos de interface/documentação em Português do Brasil (`pt-BR`).
- Mantenha `docs/STATUS.md` atualizado ao final de entregas relevantes ou quando o chat ficar longo.
