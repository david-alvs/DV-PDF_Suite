# Status do Projeto & Handover — DV-PDF Suite

> **Para IAs iniciando um novo chat:** Leia `AGENTS.md` e este documento antes de agir. Aqui está o ponto exato onde paramos.

**Última atualização:** 01/01/2027  
**Fase atual:** **v2.1.1 — Correção da Pasta Padrão (`Documentos`) e Abertura Nativa do Toast (`SHOpenFolderAndSelectItems`) CONCLUÍDAS!** (Compatível com atualização leve em patch `.zip` sobre a base `v2.1.0`) → Prontos para disparar tag `v2.1.1` no GitHub Actions e seguir para **Fase 6 (Busca de Texto, Assinatura Visual, Recorte & OCR)**.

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

### Fase 5 — Polimento, Performance Extreme & Empacotamento Windows (`.exe`) — v2.0.0
- [x] **Performance Extreme no Motor PDF (`src/dv_pdf_suite/core/pdf_engine.py`, `core/pdf_tools.py`):**
  - **Pool LRU thread-safe de handles PyMuPDF (`_PdfHandlePool`)** por `(thread_id, path)` com validação automática de `mtime_ns`/`size` e liberação garantida via `PdfEngine.release_cached_handles(...)` antes de gravações atômicas (RN-003) e no encerramento/remoção de documentos (RN-014).
  - **Inserção contígua em blocos `O(N)` (`PdfEngine.append_workspace_pages_batch`)** substituindo inserções página a página `O(N²)` em `export_pages`, `split_pdf` e `_build_workspace_doc` (com fallback automático página-a-página resiliente para PDFs malformados) — reduzindo a exportação de 520 páginas de **~37s para < 0,5s**!
- [x] **Grade Virtualizada, Cache LRU & High-DPI (`workers/thumbnail_worker.py`, `ui/widgets/thumbnail_grid.py`, `ui/icons/svg_icons.py`, `app.py`, `ui/dialogs/splash_screen.py`):**
  - `ThumbnailManager` com `_pixmap_cache` em `OrderedDict` LRU verdadeiro, prioridade crescente (LIFO efetivo para páginas visíveis após rolagem rápida) e bucket quantizado até `640px` para telas 4K / High-DPI 150%–200%.
  - Índice reverso **O(1)** (`_key_to_rows`) em `ThumbnailListModel._on_thumbnail_ready` para 500–2000+ páginas.
  - Hover incremental por retângulo (`_update_hover_state`) repintando apenas os cartões afetados + ghost de drag-and-drop consciente de `devicePixelRatioF()`.
  - Cache em memória de ícones SVG (`render_svg_pixmap`), `AppUserModelID` no Windows (`DavidAlves.DVPDFSuite.2`) para ícone oficial na barra de tarefas e `SplashScreen` otimizado (~550ms).
- [x] **Atalhos Globais, Acessibilidade & Tela Sobre (`ui/main_window.py`, `ui/dialogs/shortcuts_dialog.py`, `ui/dialogs/about_dialog.py`):**
  - Novos atalhos: `Ctrl+Shift+R` (`-90°`), `Ctrl+I` (inverter seleção), `Ctrl+B` (painel lateral, com correção de `isHidden()`), `Ctrl++`/`Ctrl+=`/`Ctrl+-`/`Ctrl+0` (zoom), `Enter` (preview) e **`F1`** abrindo o novo **`ShortcutsDialog`** frameless moderno.
  - `AboutDialog` atualizado para **v2.0.0** com botão direto `Atalhos (F1)` + `setAccessibleName(...)` nos botões de ícone.
- [x] **Testes E2E de Stress (`tests/test_phase5_performance_and_polish.py`):**
  - Stress completo com **PDF real de 520 páginas** validando tempo de carga, pool de handles, limite de RAM do LRU, sobrescrita atômica no Windows, exportação + divisão em blocos, inicialização da `MainWindow` `< 1,5s` e rolagem virtualizada.
  - **45 testes passando** em ~23s + `uv run ruff check .` e `uv run ruff format --check .` limpos.
- [x] **Empacotamento Standalone & Instalador Windows (`.exe`) (`packaging/dv_pdf_suite.spec`, `packaging/installer.iss`, `packaging/build_windows.py`, `packaging/version_info.txt`, `.gitignore`):**
  - Build reproduzível em modo **`installer`** (`dist/DV-PDF_Suite_Setup_v2.0.0.exe`, **73,63 MB** via Inno Setup 6 `lzma2/max`, instala o modo rápido `onedir`, com licença AGPL v3.0, desinstalador nativo e opção *"Abrir com DV-PDF Suite"* no menu de contexto de PDFs), além de **`onedir`** (`dist/DV-PDF_Suite/DV-PDF_Suite.exe`) e **`onefile`** (`dist/DV-PDF_Suite.exe`, 92,8 MB).
  - Executáveis e instalador compilados e validados sem erros.

### Melhorias de UX & Integração Windows (Pós-v2.0.0)
- [x] **Visualizador com Rolagem Contínua (`src/dv_pdf_suite/ui/dialogs/preview_dialog.py`):**
  - Canvas vertical virtualizado (`_ContinuousPagesCanvas`) exibindo todas as páginas em rolagem contínua suave, renderização sob demanda em `QThreadPool` com cache LRU (16 páginas), sincronização automática do indicador `"Página X de Y"` durante o scroll, `Ctrl+Scroll` para zoom fluido (40%–300%) e botões/setas saltando diretamente à página desejada.
- [x] **Atalhos `Ctrl+Shift+Setas` para Rotação (`ui/main_window.py`, `ui/widgets/thumbnail_grid.py`, `ui/dialogs/preview_dialog.py`, `ui/dialogs/shortcuts_dialog.py`, `ui/widgets/selection_bar.py`):**
  - `Ctrl+Shift+→` (`+90°`), `Ctrl+Shift+←` (`-90°`), `Ctrl+Shift+↑` e `Ctrl+Shift+↓` (`180°`) funcionando tanto na grade de miniaturas (sem conflito com seleção do `QListView`) quanto no visualizador contínuo, refletidos no Guia de Atalhos (`F1`).
- [x] **Aero Snap (`Win+Setas`) & Janela Frameless Responsiva (`src/dv_pdf_suite/utils/win32_window.py`, `ui/main_window.py`, `ui/widgets/selection_bar.py`):**
  - Estilos Win32 nativos (`WS_THICKFRAME | WS_CAPTION | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_SYSMENU`) + tratamento de `WM_NCCALCSIZE` (com compensação de bordas ao maximizar em High-DPI) e `WM_NCHITTEST` (`HTCAPTION` / bordas de redimensionamento) + sombra DWM + modo compacto responsivo da barra superior/seleção permitindo dividir a tela com `Win+←`/`Win+→` a partir de `600px`.
- [x] **Ordem de Seleção de Arquivos no Windows (`src/dv_pdf_suite/utils/win32_file_dialog.py`, `ui/main_window.py`):**
  - Diálogo nativo COM `IFileOpenDialog` com `IFileDialogEvents::OnSelectionChange` e `SelectionOrderTracker` rastreando exatamente a ordem cronológica dos cliques (com fallback transparente para `QFileDialog` em outras plataformas).
- [x] **Mesma Instância (IPC) + Menu de Contexto Windows para PDF e Imagens (`src/dv_pdf_suite/utils/single_instance.py`, `utils/windows_integration.py`, `app.py`, `packaging/installer.iss`, `packaging/dv_pdf_suite.spec`):**
  - Ponte IPC local (`QLocalServer`/`QLocalSocket` + `QLockFile` contra race condition + coalescência em lote de 260ms) com flags `--same-instance` e `--new-window`, além de `--register-context-menu` / `--unregister-context-menu`.
  - Submenu cascata `"Abrir com DV-PDF Suite"` em `Software\Classes\*\shell\DVPDFSuite` com `AppliesTo` para **PDF + imagens** (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`) e `MultiSelectModel="Player"`, oferecendo **"Abrir juntos na mesma janela"** e **"Abrir em janelas separadas"** (removendo a entrada antiga exclusiva de `.pdf`).
  - `PySide6.QtNetwork` reabilitado no `packaging/dv_pdf_suite.spec` para empacotamento standalone.
- [x] **Testes Automatizados (`tests/test_ux_improvements.py`):**
  - **50 testes passando** + `uv run ruff check .` e `uv run ruff format --check .` limpos.

### v2.1.0 — Atualização Híbrida via GitHub, Tela de Novidades & Ordenação Natural Windows
- [x] **Ordenação Natural Windows no Drag & Drop e Lotes IPC (`src/dv_pdf_suite/utils/natural_sort.py`, `single_instance.py`, `app.py`, `main_window.py`, `thumbnail_grid.py`):**
  - Usa `StrCmpLogicalW` (Win32) / chave natural multiplataforma em `sort_explorer_batch(...)`, eliminando a rotação cíclica do Explorer no Drag & Drop e a corrida de processos paralelos no menu de contexto `--same-instance`.
- [x] **Motor de Atualização Híbrida via GitHub Releases (`src/dv_pdf_suite/utils/updater.py`, `workers/update_worker.py`, `main.py`):**
  - **Estratégia Híbrida (amigável a antivírus corporativo):** quando só código Python muda e `base_binary_version >= min_base_version`, baixa patch leve `dv_pdf_suite_patch_vX.Y.Z.zip` (~148 KB), valida **SHA-256**, grava em `%LOCALAPPDATA%\DV-PDF Suite\updates\` e reinicia o mesmo `.exe` já aprovado pelo antivírus. Quando mudam DLLs/dependências/instalador, baixa `DV-PDF_Suite_Setup_vX.Y.Z.exe` com aviso amigável e abre o assistente normal do Inno Setup.
  - **Bootstrapper com Rollback Automático (`main.py`):** `_ZipPatchMetaFinder` em `sys.meta_path[0]` (sobrepõe `PyiFrozenImporter`), verificação de `pending_boot.flag` e `mark_patch_boot_healthy()`, com retorno automático à versão base se um patch falhar ao iniciar e limpeza automática se um instalador mais novo for instalado.
- [x] **Tela "Novidades da Versão" & Badge Discreto (`src/dv_pdf_suite/changelog.py`, `ui/dialogs/whats_new_dialog.py`, `ui/dialogs/update_dialog.py`, `ui/dialogs/about_dialog.py`, `ui/main_window.py`, `ui/themes/theme_manager.py`, `utils/settings.py`):**
  - `WhatsNewDialog` exibido na primeira abertura tanto em instalação nova quanto após atualizar (e acessível em **Sobre → Novidades**).
  - Checagem automática silenciosa ao abrir (1x a cada 24h, configurável em **Sobre**) exibindo um *pill* discreto **`Nova versão vX.Y.Z`** no canto da barra inferior + diálogo `UpdateDialog` com notas Markdown e progresso real.
- [x] **Automação de Build & Release (`packaging/build_windows.py`, `.github/workflows/release.yml`, `installer.iss`, `version_info.txt`, `pyproject.toml`, `__init__.py`):**
  - Versão elevada para **`2.1.0`** (`MIN_BASE_BINARY_VERSION = "2.1.0"`).
  - `packaging/build_windows.py` gera automaticamente `dv_pdf_suite_patch_v2.1.0.zip`, `update_manifest.json` e `SHA256SUMS.txt` (incluindo modo ultrarrápido `--mode patch` em `<1s`).
  - Workflow **GitHub Actions** (`.github/workflows/release.yml`) em `windows-latest`: roda `ruff` + `pytest`, valida tag `v*` vs `__version__`, compila `onedir` + Inno Setup 6 + patch `.zip` + `update_manifest.json` + `SHA256SUMS.txt` e publica automaticamente a **GitHub Release** com notas em Markdown.
- [x] **Testes Automatizados (`tests/test_updater_and_natural_order.py`):**
  - **54 testes passando** + `uv run ruff check .` e `uv run ruff format --check .` limpos.

### v2.1.1 — Pasta Padrão `Documentos` & Link do Toast Confiável
- [x] **Pasta Padrão em Documentos (`src/dv_pdf_suite/utils/settings.py`):**
  - `default_documents_directory()` usa `QStandardPaths.DocumentsLocation` (respeitando OneDrive/pastas redirecionadas) como fallback padrão de `AppSettings.last_directory` (mantendo memória da última pasta usada — RN-015).
- [x] **Abertura Precisa da Pasta no Toast (`src/dv_pdf_suite/utils/windows_integration.py`, `ui/main_window.py`, `ui/dialogs/update_dialog.py`):**
  - `reveal_in_file_manager(path)` substitui `explorer /select,` pela API Win32 nativa `SHOpenFolderAndSelectItems` (`SHParseDisplayName` + `SHOpenFolderAndSelectItems` + `ILFree`), funcionando com espaços, vírgulas, parênteses, acentos, OneDrive e caminhos de rede sem redirecionar para outra pasta.
- [x] **Release `v2.1.1` (Compatível com Patch Leve sobre `v2.1.0`):**
  - `MIN_BASE_BINARY_VERSION = "2.1.0"` mantido para entrega instantânea via patch `.zip` (~150 KB) sem nova análise de antivírus + notas em `changelog.py` + **55 testes passando**.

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

## 3. Próximo Passo Exato

Ao retomar o trabalho (neste ou em um novo chat):

1. **Build final da Release v2.1.0:** rodar `uv run python packaging/build_windows.py` para gerar `DV-PDF_Suite_Setup_v2.1.0.exe`, `dv_pdf_suite_patch_v2.1.0.zip`, `update_manifest.json` e `SHA256SUMS.txt` prontos para publicar na GitHub Release `v2.1.0`.
2. **Fase 6 — Recursos Avançados (v2.2+):**
   - Busca de texto dentro dos documentos carregados com destaque e salto direto para a página (RF-10.1);
   - Assinatura visual (PNG transparente / desenho livre) e carimbos rápidos (RF-10.2);
   - Recorte visual de margens (*Crop*) e comparação visual lado a lado (RF-10.4);
   - OCR local opcional (integração com Tesseract) para PDFs escaneados (RF-10.3).

---

## 4. Bloqueios / Observações

- Nenhum bloqueio. O aplicativo está pronto para uso diário imediato via `uv run python main.py`.
