# AGENTS.md — Guia de Orientação para Chats de IA (`DV-PDF Suite`)

> **LEITURA OBRIGATÓRIA**: Todo agente ou chat de IA que iniciar trabalho neste repositório **DEVE** ler este arquivo, seguido por `docs/STATUS.md` e `docs/REGRAS_DE_NEGOCIO.md`, antes de propor mudanças ou editar código.

---

## 1. Sobre o Projeto

- **Nome:** `DV-PDF Suite`
- **Autor:** David Alves (`https://github.com/david-alvs`)
- **Objetivo:** Construir uma suíte desktop de manipulação de PDFs de classe mundial — **moderna, linda, limpa, leve, ágil e 100% offline** — com foco em produtividade visual (grade de miniaturas interativa para selecionar, reordenar, rotacionar, duplicar, extrair e excluir páginas, além de mesclagem, divisão, compressão, conversão, proteção, marca d'água e preview integrado).
- **Plataforma Principal:** Windows 64-bit (mantendo compatibilidade cross-platform via Python + PySide6).
- **IDE Oficial:** **VS Code** (não criar arquivos do PyCharm/`.idea`).

---

## 2. Protocolo Obrigatório de Início e Continuidade (Gestão de Tokens)

Para manter a eficiência entre múltiplos chats sem perder contexto nem desperdiçar tokens:

### Ao iniciar um novo chat
1. Leia `AGENTS.md` (regras e padrões).
2. Leia `docs/STATUS.md` (ponto exato onde o desenvolvimento parou, decisões recentes e próximo passo).
3. Consulte `docs/REGRAS_DE_NEGOCIO.md` para garantir alinhamento com os requisitos do módulo em foco.
4. Não re-analise arquivos inteiros sem necessidade; confie no `docs/STATUS.md` e confirme apenas os arquivos que vai modificar.

### Ao finalizar uma entrega OU quando a conversa ficar longa/pesada
1. **Atualize `docs/STATUS.md`** registrando:
   - Data e fase/marco atual;
   - O que foi concluído (com lista dos arquivos criados/alterados);
   - Pendências, bugs conhecidos ou trabalho em andamento;
   - **Próximo passo exato** para o próximo chat retomar imediatamente;
   - Decisões técnicas importantes tomadas na sessão.
2. **Avise o usuário proativamente** sempre que a conversa acumular muitas etapas ou começar a consumir muitos tokens:
   > *"Atualizei o `docs/STATUS.md` com o status atual do projeto. Se quiser economizar tokens, você já pode abrir um novo chat (ou usar `/compact`) e continuar exatamente de onde paramos."*

---

## 3. Ambiente e Ferramentas (Padrão `uv` + VS Code)

- **Gerenciador de ambiente e dependências:** **EXCLUSIVAMENTE `uv`**.
  - **NUNCA** usar `pip install`, `requirements.txt` ou criar `venv/` manual.
  - Versão do Python fixada em `.python-version` (`3.12`) e `pyproject.toml` (`>=3.12,<3.14`).
- **Comandos essenciais:**
  - Sincronizar ambiente: `uv sync`
  - Adicionar dependência de produção: `uv add <pacote>`
  - Adicionar dependência de desenvolvimento: `uv add --dev <pacote>`
  - Executar aplicação: `uv run python main.py`
  - Rodar testes: `uv run pytest`
  - Lint e formatação: `uv run ruff check .` e `uv run ruff format .`
  - Build executável Windows: `uv run pyinstaller ...`

---

## 4. Stack Tecnológica Oficial

| Camada | Biblioteca | Papel |
|---|---|---|
| Interface Gráfica | `PySide6-Essentials` (Qt 6) | UI nativa, moderna, fluida, QSS modular (Light/Dark), Model/View (sem o peso de WebEngine) |
| Motor PDF Principal | `PyMuPDF` (`import pymupdf`) | Renderização ultrarrápida de miniaturas/preview, edição, rotação, divisão, extração, compressão, marca d'água, metadados, segurança (não usar o alias legado `fitz`) |
| Apoio Estrutural PDF | `pypdf` | Operações complementares de estrutura/bookmarks/compatibilidade quando útil |
| Imagens | `Pillow` | Pré-processamento e conversão Imagens ↔ PDF |
| Qualidade | `pytest`, `pytest-qt`, `ruff` | Testes automatizados e linting/formatação |
| Empacotamento | `PyInstaller` | Geração de executável standalone Windows |

> **Atenção:** `PyPDF2` é legado e descontinuado — **não reintroduzir**.

---

## 5. Arquitetura Alvo (v2.0+)

Toda nova implementação deve seguir a separação rigorosa de responsabilidades abaixo:

```text
DV-PDF_Suite/
├── AGENTS.md                   # Este guia para IAs
├── pyproject.toml              # Configuração do projeto, uv, ruff e pytest
├── uv.lock                     # Lockfile determinístico do uv
├── .python-version             # Versão Python gerenciada pelo uv
├── .vscode/                    # Configurações compartilhadas do VS Code
├── docs/
│   ├── REGRAS_DE_NEGOCIO.md    # Regras de negócio, requisitos e roadmap
│   └── STATUS.md               # Handover vivo entre chats de IA
├── main.py                     # Ponto de entrada enxuto da aplicação
├── src/
│   └── dv_pdf_suite/
│       ├── core/               # Lógica pura de PDF (SEM imports de PySide6)
│       ├── models/             # Modelos de estado (PageItem, DocumentWorkspace, Undo/Redo)
│       ├── workers/            # QRunnable/QThreadPool para tarefas assíncronas e thumbnails
│       ├── ui/                 # MainWindow, widgets, dialogs, themes (QSS), ícones SVG
│       └── utils/              # Configs persistentes, logging, validação de paths
└── tests/                      # Testes unitários (core/models) e GUI (pytest-qt)
```

---

## 6. Regras de Ouro de Engenharia & UX

1. **UI Nunca Trava (Zero Freeze):** Toda operação de disco, abertura de PDF grande, renderização de miniaturas, merge, split ou compressão DEVE rodar fora da thread principal (`QThreadPool` / `QRunnable`), emitindo sinais de progresso real e suportando cancelamento.
2. **Leveza e Memória Controlada:** Miniaturas devem usar carregamento sob demanda (*lazy loading*) + cache LRU em memória. Nunca renderizar 500 páginas em alta resolução ao abrir um arquivo.
3. **Edição Não-Destrutiva:** Reordenar, rotacionar, duplicar ou excluir páginas na área de trabalho altera apenas o modelo virtual em memória (suportando **Undo/Redo**). O arquivo original nunca é modificado sem ação explícita de salvar/exportar.
4. **Gravação Atômica e Segura:** Sempre salvar em arquivo temporário no diretório de destino e mover/substituir ao concluir com sucesso. Bloquear ou tratar de forma segura caso o destino coincida com um arquivo fonte aberto.
5. **Visual Moderno, Limpo e Consistente:**
   - Design minimalista, espaçamento generoso, tipografia moderna (`Segoe UI Variable` / `Inter` / `Segoe UI`), ícones vetoriais limpos (SVG) em vez de PNGs pixelados.
   - Suporte nativo a **Tema Claro** e **Tema Escuro** usando tokens/paleta centralizada em `ui/themes/`.
   - Estados vazios (*empty states*) convidativos com área clara de Drag & Drop.
6. **Idioma e Convenções:**
   - **UI, mensagens ao usuário, docs e comunicação com o usuário:** Português do Brasil (`pt-BR`).
   - **Código (nomes de classes, métodos, variáveis, módulos):** Inglês claro, consistente, com **type hints** completos e docstrings objetivas.
7. **Verificação Antes de Concluir:** Antes de reportar uma tarefa como concluída, rodar `uv run ruff check .` e `uv run pytest` (quando houver testes) e garantir que a aplicação inicia sem erros.

---

## 7. Fluxo Obrigatório de Git, Branches, Commits e Push

- **Branch principal oficial:** **`main`** (nunca recriar ou voltar para `master`).
- **Branches por demanda:** Sempre que iniciar uma nova fase, funcionalidade relevante ou correção estrutural, crie uma branch descritiva a partir de `main` (ex.: `feat/fase-3-dividir-pdf`, `fix/atalho-rotacao`, `chore/build-exe`), trabalhe nela e faça merge limpo para `main` ao finalizar e validar.
- **Commits semânticos e frequentes:** Use mensagens claras no padrão Conventional Commits em português ou inglês consistente (`feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`).
- **Sincronização com o remoto (`push`):** Após validar com `uv run ruff check .` e `uv run pytest`, **sempre realize commit e `git push`** (da branch de trabalho e da `main` após merge), mantendo o repositório remoto sempre atualizado e seguro.
- **Nunca commitar lixo:** `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `dist/`, `build/` e `.idea/` devem permanecer ignorados pelo `.gitignore`.
