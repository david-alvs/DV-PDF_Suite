# Status do Projeto & Handover — DV-PDF Suite

> **Para IAs iniciando um novo chat:** Leia `AGENTS.md` e este documento antes de agir. Aqui está o ponto exato onde paramos.

**Última atualização:** 28/11/2026  
**Fase atual:** **Fases 1, 2, 3 e 4 CONCLUÍDAS!** (Grade de Miniaturas, Preview, Dividir PDF, Exportar Imagens PNG/JPG, Compressão, Proteção AES-256/Desbloqueio, Marca d'Água, Numeração de Páginas & Metadados) → Prontos para **Fase 5 (Polimento, Performance Extreme & Empacotamento `.exe`)**.

---

## 1. O Que Já Foi Concluído

### Fase 0 — Fundação & Governança
- [x] Limpeza completa de arquivos legados do PyCharm (`.idea/`), `venv/`, `requirements.txt` e código v1.2 antigo (`main_window.py`, `merge_worker.py`, `progress_bar.py`, `resources/`).
- [x] Workspace configurado para **VS Code** (`.vscode/settings.json`, `extensions.json`, `launch.json`, `.gitignore`).
- [x] Migração completa para **`uv`** com Python `3.12` (`.python-version`, `pyproject.toml`, `uv.lock`, `.venv/`).
- [x] Documentação criada: `AGENTS.md`, `.github/copilot-instructions.md`, `docs/REGRAS_DE_NEGOCIO.md` e `docs/STATUS.md`.
- [x] Branch principal migrada de `master` para **`main`** com política de branches, commits semânticos e `push` registrada em `AGENTS.md`.

### Fase 1 — Arquitetura Modular & Design System (Vermelho PDF `#E11D48`)
- [x] Estrutura profissional em `src/dv_pdf_suite/` (`core/`, `models/`, `workers/`, `ui/`, `utils/`) + `tests/`.
- [x] **Tema Claro e Tema Escuro** (`src/dv_pdf_suite/ui/themes/theme_manager.py`) com detecção automática do tema do Windows na primeira abertura, botão instantâneo para alternar e cor de destaque **Vermelho PDF Elegante (`#E11D48`)** escolhida pelo usuário.
- [x] **Ícones vetoriais SVG** (`src/dv_pdf_suite/ui/icons/svg_icons.py`) renderizados com 2x supersampling HiDPI (zero PNGs pixelados).
- [x] **Preferências persistentes e logging** (`src/dv_pdf_suite/utils/settings.py`, `logger.py`).

### Fase 2 — Motor PDF + Grade Interativa de Miniaturas + Preview Rápido
- [x] **Workspace Não-Destrutivo com Undo/Redo** (`src/dv_pdf_suite/models/document.py`, `workspace.py`): suporta adicionar PDFs/imagens, página em branco A4, rotacionar (`+90°`/`-90°`), duplicar, excluir, reordenar múltiplas páginas, inverter ordem, remover por documento e parser de intervalos (`1-3, 5, 8-10`).
- [x] **Motor PDF Puro (`PyMuPDF 2.2` + `Pillow`)** (`src/dv_pdf_suite/core/pdf_engine.py`, `cache.py`, `exceptions.py`):
  - Leitura e validação de PDFs (incluindo detecção de corrupção e proteção por senha) e imagens (`PNG/JPG/WEBP/BMP/TIFF`).
  - Renderização rápida de miniaturas e preview com rotação aplicada.
  - Exportação/mesclagem **atômica** (arquivo temporário + `os.replace`), proteção contra sobrescrita de arquivo fonte aberto, preservação de qualidade vetorial, geração automática de bookmarks por documento, progresso real e cancelamento cooperativo.
  - Cache LRU thread-safe com limite configurável de RAM (`ThumbnailCache`).
- [x] **Workers Assíncronos** (`src/dv_pdf_suite/workers/thumbnail_worker.py`, `import_worker.py`, `export_worker.py`): `ThumbnailManager` sobre `QThreadPool` (carregamento lazy sem duplicar tarefas), `ImportWorker` com diálogo de progresso real etapa a etapa ao abrir múltiplos PDFs + cancelamento, e `ExportWorker` com progresso real e cancelamento.
- [x] **Interface Moderna & Fácil de Usar** (`src/dv_pdf_suite/ui/`):
  - `EmptyStateWidget` com área convidativa de Drag & Drop.
  - `FilesSidebar` recolhível listando documentos carregados com barra de cor, contagem de páginas, tamanho e clique para selecionar/remover páginas do arquivo.
  - `ThumbnailGridView` virtualizado (`QListView` + `QAbstractListModel` + `QStyledItemDelegate`) suportando seleção múltipla (`Ctrl+Click`, `Shift+Click`, arrasto rubber-band, `Ctrl+A`, pares/ímpares/intervalo), **reordenação dinâmica em tempo real enquanto arrasta** (com card translúcido e slot tracejado Vermelho PDF), ações rápidas no hover (`Visualizar`, `Girar 90°`, `Excluir`), menu de contexto rico e slider de zoom (`Ctrl + Scroll`).
  - **Moldura própria moderna (Frameless)** na `MainWindow` com controles nativos integrados (Minimizar/Maximizar/Fechar), arrasto com Aero Snap do Windows, redimensionamento pelas bordas e **zero caixas/barras nativas antigas do Windows**.
  - **Tela de abertura moderna (`SplashScreen`)** com logo Vermelho PDF, passos de carregamento e fade-out suave.
  - **Notificação Toast flutuante (`ToastNotification`)** ao salvar PDFs (com botão inline `Abrir pasta`) e diálogos frameless modernos (`ModernAlertDialog`, `ModernTextInputDialog`, `PreviewDialog`, `PasswordDialog`, `ExportProgressDialog`, `AboutDialog`).
- [x] **Qualidade Validada (Fase 2):** `uv run ruff check .` sem erros e `uv run pytest` com 25 testes passando.

### Fase 3 — Dividir PDF & Exportar Páginas como Imagens (PNG/JPG)
- [x] **Motor PDF Expandido (`src/dv_pdf_suite/core/pdf_engine.py`, `models/workspace.py`):**
  - `parse_split_ranges(...)` e `PdfEngine.plan_split_groups(...)` para planejamento determinístico de partes.
  - `PdfEngine.split_pdf(...)` (RF-03.3) com 4 modos: **Por intervalos personalizados** (`1-3, 4-7, 8-10`), **A cada N páginas**, **Uma página por arquivo** e **Por tamanho máximo aproximado (MB)** — com gravação atômica (`.tmp` + `os.replace`), liberação segura de handles, preservação de rotações/imagens/páginas em branco, progresso real e limpeza completa de parciais em cancelamento.
  - `PdfEngine.export_as_images(...)` (RF-06.2) para exportação em **PNG** (sem perda) ou **JPEG** (qualidade configurável 10–100%), seleção de DPI (`72`, `150`, `300`), respeito a rotações, páginas em branco, imagens e PDFs protegidos por senha, com gravação atômica e cancelamento limpo.
  - Sanitização segura de prefixos de arquivo para Windows/POSIX (`PdfEngine.sanitize_filename_prefix`).
- [x] **Workers Assíncronos (`src/dv_pdf_suite/workers/split_worker.py`, `image_export_worker.py`):**
  - `SplitWorker` e `ExportImagesWorker` em `QThread` dedicada com sinais `progress`, `succeeded`, `cancelled` e `failed` (zero freeze na UI).
- [x] **Diálogos Frameless Modernos & Integração UI:**
  - Novos tokens QSS no `ThemeManager` para formulários (`QComboBox`, `QSpinBox`, `QDoubleSpinBox`, `QRadioButton`, `QCheckBox`, `OptionCard`, `PreviewBanner`) em Tema Claro e Escuro + ícones SVG `scissors`, `image` e `layers`.
  - `SplitDialog` (`src/dv_pdf_suite/ui/dialogs/split_dialog.py`) com os 4 modos de divisão, seletor de pasta/prefixo e **prévia dinâmica ao vivo** (validação instantânea de intervalos).
  - `ExportImagesDialog` (`src/dv_pdf_suite/ui/dialogs/export_images_dialog.py`) com escopo (Todas vs. Selecionadas), formato PNG/JPEG, slider de qualidade JPEG dinâmico, DPI (`72/150/300`) e prévia ao vivo.
  - Integração completa na `MainWindow` (botões `Dividir` e `Imagens` na barra superior, atalhos `Ctrl+Shift+S` e `Ctrl+E`), `SelectionActionBar` (`Para Imagens`) e menu de contexto da grade, finalizando com `ToastNotification` + botão `Abrir pasta`.
- [x] **Qualidade Validada (Fase 3):** `uv run ruff check .` sem erros e 34 testes passando.

### Fase 4 — Compressão, Segurança AES-256, Marca d'Água, Numeração & Metadados
- [x] **Motor Avançado Puro (`src/dv_pdf_suite/core/pdf_tools.py`):**
  - **Compressão e Otimização (RF-05.1, RF-05.2):** 3 perfis (`Leve / Alta Qualidade`, `Equilibrado`, `Máxima Compressão / Web`) com reamostragem inteligente de imagens (preservando transparência/smask e vetores), compactação estrutural (`garbage=4`, `deflate_images`, `deflate_fonts`, `use_objstms`), remoção opcional de metadados e `CompressionResult` com métricas exatas antes/depois e economia (%).
  - **Segurança AES-256 & Desbloqueio (RF-07.1, RF-07.2):** `protect_workspace(...)` com criptografia `PDF_ENCRYPT_AES_256`, senha de abertura e proprietário, controle granular de permissões (impressão, cópia, anotações, modificação) e `unlock_workspace(...)` para remoção limpa de senhas/restrições.
  - **Marca d'Água (RF-08.1):** `apply_watermark_workspace(...)` + `render_watermark_preview(...)` com texto vetorial (`fill_opacity` + rotação livre) ou imagem/logo PNG transparente, 6 posições (incluindo **Mosaico**), camada sobre/atrás do conteúdo e escopo (todas ou selecionadas).
  - **Numeração de Páginas (RF-08.2):** `apply_page_numbers_workspace(...)` + `render_page_number_preview(...)` com modelos (`Página {n} de {total}`, `{n} / {total}`, `{n}`, etc.), 6 posições (cabeçalho/rodapé), página inicial e opção de pular capa (`start_from_page`).
  - **Metadados e Inspeção (RF-09.1, RF-09.2):** `inspect_workspace_metadata(...)` e `export_with_metadata(...)` para inspecionar versão PDF, páginas, tamanho e criptografia, editar propriedades ou executar limpeza completa (incluindo XMP via `del_xml_metadata`).
- [x] **Worker & 5 Diálogos Frameless Modernos:**
  - `PdfToolWorker` (`src/dv_pdf_suite/workers/tool_worker.py`) assíncrono com progresso real e cancelamento.
  - `CompressDialog`, `ProtectDialog`, `WatermarkDialog` (com **prévia real ao vivo** da página), `PageNumberDialog` (com **prévia real ao vivo** da página) e `MetadataDialog` (com botão 1-clique **Limpar Metadados**).
  - Menu limpo **Ferramentas ▾** na barra superior da `MainWindow` mantendo a largura confortável até em `960px`, finalizando com `ToastNotification` + botão `Abrir pasta` e comparativo de economia (%) na compressão.
- [x] **Ajustes de UX, Documentação & Licenciamento Pós-Fase 4:**
  - `README.md` completo e pronto para portfólio no GitHub + arquivo oficial `LICENSE` (**GNU AGPL v3.0**) + créditos na tela `Sobre`.
  - Janela principal abre **maximizada por padrão** (`app.py`: `window.showMaximized()`) com propriedade dinâmica `windowMaximized` corrigida para borda/ícone *Restaurar*.
  - `ModernColorPickerDialog` (`src/dv_pdf_suite/ui/dialogs/color_picker_dialog.py`) substituindo o `QColorDialog` nativo antigo + indicador circular corrigido nos `QRadioButton`.
- [x] **Qualidade Validada:** `uv run ruff check .` sem erros e `uv run pytest` com **41 testes passando** (incluindo `tests/test_phase4_tools.py`).

---

## 2. Decisões Arquiteturais e de Produto Registradas

- **Identidade Visual Aprovada pelo Usuário:**
  - Cor de destaque oficial: **Vermelho PDF Elegante (`#E11D48`)**.
  - Ícone oficial: **Emblema DV Rubi Limpo** (gradiente rubi `#F43F5E → #E11D48 → #881337`, folha arredondada com canto dobrado translúcido, monograma `DV` branco e barra inferior) — aplicado no app (`make_app_logo_pixmap` / `make_app_window_icon`) e no `img/pdf.ico` multi-resolução.
  - Tipografia da marca: **Estilo D** (`DV-PDF` em negrito + `Suite` regular/sutil + badge `v2.0`).
  - Tema inicial padrão: seguir o tema do Windows automaticamente (`ThemeMode.AUTO`), com alternância livre entre Claro e Escuro salva automaticamente.
  - Foco absoluto em interface limpa, moderna e muito fácil para o usuário final.
- **Leveza:** `PySide6-Essentials` (evita ~165 MB do WebEngine), `QListView` virtualizado (pinta apenas os cards visíveis na tela), cache LRU limitado a 180 MB.
- **PyMuPDF 2.2:** Usar sempre `import pymupdf` (nunca `import fitz`).
- **Licença Oficial:** **GNU AGPL v3.0** (`LICENSE` na raiz + `pyproject.toml` + `README.md` + `AboutDialog`), 100% compatível com `PyMuPDF` (AGPL-3.0) e `PySide6` (LGPL-3.0).

---

## 3. Próximo Passo Exato (Fase 5 e Fase 6)

Ao retomar o trabalho (neste ou em um novo chat), seguir para a próxima entrega:

1. **Fase 5 — Polimento, Performance Extreme & Empacotamento Windows (`.exe`):**
   - Testes E2E/stress com PDFs grandes (500+ páginas) validando rolagem, cache LRU e tempo de inicialização (< 1,5s);
   - Revisão de atalhos globais, acessibilidade e High-DPI (125%, 150%, 200%);
   - Configuração e build do executável standalone Windows (`.exe`) via `PyInstaller` com ícone oficial `img/pdf.ico`.
2. **Fase 6 — Recursos Avançados (v2.1+):**
   - Busca de texto dentro dos documentos carregados com salto direto para a página;
   - Assinatura visual, recorte de margens (*Crop*) e OCR local opcional.

---

## 4. Bloqueios / Observações

- Nenhum bloqueio. O aplicativo está pronto para uso diário imediato via `uv run python main.py`.
