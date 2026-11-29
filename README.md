<div align="center">

# DV-PDF Suite

**Suíte desktop moderna, leve, ágil e 100% offline para visualização, organização e manipulação completa de documentos PDF.**

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt%206)-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![PyMuPDF](https://img.shields.io/badge/Motor-PyMuPDF%202.2-E11D48?style=for-the-badge)](https://pymupdf.readthedocs.io/)
[![uv](https://img.shields.io/badge/Package%20Manager-uv-DE5FE9?style=for-the-badge&logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![Offline](https://img.shields.io/badge/Privacidade-100%25%20Offline-10B981?style=for-the-badge)](#privacidade-e-segurança)
[![License: AGPL v3](https://img.shields.io/badge/Licen%C3%A7a-GNU%20AGPL%20v3.0-E11D48?style=for-the-badge)](LICENSE)
[![Tests](https://img.shields.io/badge/Testes-41%20Passando-E11D48?style=for-the-badge&logo=pytest&logoColor=white)](#desenvolvimento-e-qualidade)

</div>

---

## Visão Geral

O **DV-PDF Suite** nasceu para unir a **elegância e simplicidade** de aplicativos nativos modernos (Windows 11 / macOS) com a **potência e velocidade** de uma suíte completa de PDF — **sem anúncios, sem limites de upload na nuvem, sem assinaturas e sem travamentos**.

Toda edição acontece sobre uma **Área de Trabalho Virtual não-destrutiva** com histórico completo de **Desfazer/Refazer (`Ctrl+Z` / `Ctrl+Y`)** e **gravação atômica** (`.tmp` → substituição segura), garantindo que seus arquivos originais jamais sejam corrompidos ou alterados acidentalmente.

---

## Funcionalidades

### Área de Trabalho Visual & Organização
- **Grade de miniaturas interativa (virtualizada):** suporte fluido a centenas de páginas com carregamento sob demanda (*lazy loading*) e cache LRU limitado em memória.
- **Reordenação dinâmica em tempo real:** arraste uma ou várias páginas pela grade com prévia translúcida e reposicionamento instantâneo.
- **Drag & Drop nativo:** arraste PDFs ou imagens (`PNG`, `JPG`, `WEBP`, `BMP`, `TIFF`) direto para a janela ou entre páginas específicas.
- **Edição rápida:** girar (`+90°` / `-90°`), duplicar (`Ctrl+D`), excluir (`Delete`), inserir página em branco A4, inverter ordem e seleção avançada (Todas, Ímpares, Pares, Intervalo personalizado `1-3, 5, 8-10`).
- **Visualizador / Preview rápido (`Espaço` ou duplo clique):** leitura nítida em alta resolução com zoom fluido e rotação rápida.
- **Interface moderna:** janela *frameless* com controles integrados, **Tema Claro e Tema Escuro** (detecção automática do Windows), ícones vetoriais SVG HiDPI e notificações *Toast* com botão **Abrir pasta**.

### Mesclar, Dividir, Extrair & Imagens ↔ PDF
- **Mesclar / Salvar PDF (`Ctrl+S`):** combina todos os arquivos do workspace preservando qualidade vetorial e gerando marcadores (*bookmarks*) automáticos por documento.
- **Extrair selecionadas:** exporta apenas as páginas marcadas para um novo PDF.
- **Dividir PDF (`Ctrl+Shift+S`):** 4 modos — por intervalos personalizados (`1-3, 4-7, 8-10`), a cada `N` páginas, 1 arquivo por página ou por tamanho máximo aproximado (MB), com prévia ao vivo.
- **Exportar páginas como imagens (`Ctrl+E`):** exporta todas ou apenas as selecionadas em **PNG** (sem perda) ou **JPEG** (qualidade configurável) em `72`, `150` ou `300 DPI`.

### Ferramentas Avançadas (Menu **Ferramentas ▾**)
- **Compressão e Otimização:** 3 perfis (**Leve / Alta Qualidade**, **Equilibrado** e **Máxima Compressão / Web**) com reamostragem inteligente de imagens, preservação de textos vetoriais/transparência e comparativo exato de economia (**antes → depois e %**).
- **Segurança AES-256 & Desbloqueio:** criptografa PDFs com **AES-256**, senha de abertura/proprietário e controle granular de permissões (impressão, cópia, anotações, modificação), além de desbloqueio de PDFs já autenticados.
- **Marca d'Água (com prévia ao vivo):** aplica texto vetorial (ex.: `CONFIDENCIAL`, `RASCUNHO`) ou logotipo PNG transparente com controle de opacidade, rotação, tamanho, cor, 6 posições (incluindo **Mosaico**) e camada atrás/sobre o conteúdo.
- **Numeração de Páginas (com prévia ao vivo):** modelos personalizáveis (`Página {n} de {total}`, `{n} / {total}`, `{n}`), 6 posições (cabeçalho/rodapé), número inicial e opção de pular a capa.
- **Metadados & Privacidade:** inspeção técnica (versão PDF, nº de páginas, tamanho, criptografia), edição de propriedades e botão 1-clique **Limpar Metadados** (remove inclusive metadados XMP ocultos).

---

## Atalhos de Teclado

| Atalho | Ação |
|---|---|
| `Ctrl+O` | Adicionar PDFs ou imagens |
| `Ctrl+S` | Salvar / Mesclar PDF final |
| `Ctrl+Shift+S` | Dividir PDF em múltiplos arquivos |
| `Ctrl+E` | Exportar páginas como imagens (PNG/JPEG) |
| `Ctrl+Z` / `Ctrl+Y` | Desfazer / Refazer |
| `Espaço` / `Enter` / Duplo clique | Abrir visualização rápida (Preview) |
| `Ctrl+R` / `Ctrl+Shift+R` | Girar páginas selecionadas em `+90°` / `-90°` |
| `Ctrl+D` | Duplicar páginas selecionadas |
| `Delete` | Excluir páginas selecionadas |
| `Ctrl+A` / `Ctrl+I` / `Esc` | Selecionar todas / Inverter seleção / Limpar seleção |
| `Ctrl + Scroll` / `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Ajustar ou restaurar tamanho das miniaturas |
| `Ctrl+B` | Mostrar ou ocultar painel lateral de arquivos |
| `F1` | Abrir guia interativo de atalhos de teclado |

---

## Instalação e Execução

O projeto utiliza **[uv](https://docs.astral.sh/uv/)** para gerenciamento rápido e determinístico do ambiente Python `3.12+`.

```bash
# 1. Clonar o repositório
git clone https://github.com/david-alvs/DV-PDF_Suite.git
cd DV-PDF_Suite

# 2. Sincronizar ambiente virtual (.venv) e dependências
uv sync

# 3. Executar a aplicação
uv run python main.py
```

---

## Desenvolvimento e Qualidade

```bash
# Executar toda a suíte de testes (core, resiliência, workers e GUI pytest-qt)
uv run pytest -v

# Verificar qualidade de código e formatação (Ruff)
uv run ruff check .
uv run ruff format --check .

# Gerar instalador Windows (Setup .exe) e executáveis via PyInstaller + Inno Setup
uv run python packaging/build_windows.py                   # Instalador Setup (dist/DV-PDF_Suite_Setup_v2.0.0.exe)
uv run python packaging/build_windows.py --mode onedir     # Pasta otimizada de abertura rápida
uv run python packaging/build_windows.py --mode onefile    # Executável único portátil
```

### Arquitetura do Projeto

```text
DV-PDF_Suite/
├── main.py                        # Ponto de entrada enxuto da aplicação
├── pyproject.toml                 # Dependências (uv), pytest e ruff
├── packaging/                     # Spec PyInstaller, script de build e metadados Windows (.exe)
├── docs/
│   ├── REGRAS_DE_NEGOCIO.md       # Regras de negócio, requisitos e roadmap
│   └── STATUS.md                  # Status atual e handover do desenvolvimento
├── src/dv_pdf_suite/
│   ├── core/                      # Motor PDF puro (SEM imports de PySide6)
│   ├── models/                    # Workspace não-destrutivo, PageItem e Undo/Redo
│   ├── workers/                   # QThread/QThreadPool (UI 100% responsiva)
│   ├── ui/                        # MainWindow, diálogos frameless, temas QSS e SVGs
│   └── utils/                     # Configurações persistentes (QSettings) e logging
└── tests/                         # Testes unitários, resiliência e pytest-qt
```

### Stack Tecnológica

| Camada | Biblioteca | Papel | Licença da Biblioteca |
|---|---|---|---|
| Interface Gráfica | `PySide6-Essentials` (Qt 6) | UI nativa moderna, Model/View e QSS Light/Dark | LGPL-3.0 |
| Motor PDF Principal | `PyMuPDF` (`import pymupdf`) | Renderização, edição, divisão, compressão, AES-256, marca d'água | AGPL-3.0 / Comercial |
| Apoio Estrutural | `pypdf` | Apoio estrutural complementar | BSD-3-Clause |
| Imagens | `Pillow` | Conversão e pré-processamento de imagens | MIT-CMU |
| Qualidade | `pytest`, `pytest-qt`, `ruff` | Testes automatizados e linting | MIT |

---

## Roadmap

- [x] **Fase 0 — Fundação & Governança:** Setup `uv` + VS Code, regras de negócio e arquitetura limpa.
- [x] **Fase 1 — Design System:** Tema Claro/Escuro automático, identidade visual Vermelho PDF (`#E11D48`) e ícones vetoriais SVG.
- [x] **Fase 2 — MVP Visual:** Workspace com Undo/Redo, grade virtualizada com cache LRU, drag & drop ao vivo, preview rápido e exportação atômica.
- [x] **Fase 3 — Divisão & Imagens:** Dividir PDF (4 modos) e exportar páginas como PNG/JPEG (`72/150/300 DPI`).
- [x] **Fase 4 — Ferramentas Avançadas:** Compressão com comparativo (%), proteção AES-256/desbloqueio, marca d'água e numeração com prévia ao vivo, metadados e limpeza XMP.
- [x] **Fase 5 — Polimento, Performance Extreme & Build `.exe`:** Pool LRU de handles PyMuPDF, inserção em blocos `O(N)`, lookup `O(1)` na grade, stress tests com 520 páginas, High-DPI, guia de atalhos (`F1`) e executável Windows standalone (`DV-PDF_Suite.exe`).
- [ ] **Fase 6 — Recursos Avançados (v2.1+):** Busca de texto, assinatura visual, recorte de margens e OCR local opcional.

---

## Privacidade e Segurança

- **100% Offline:** Nenhum documento é enviado para servidores externos.
- **Zero Telemetria:** Sem rastreamento, sem anúncios e sem necessidade de login.
- **Operações Seguras:** Gravação atômica via arquivo temporário e proteção contra sobrescrita acidental de arquivos abertos.

---

## Licença

Este projeto é distribuído sob a licença **[GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)** — garantindo conformidade total com o motor `PyMuPDF` (AGPL-3.0) e a interface `PySide6` (LGPL-3.0), mantendo o software livre, transparente e 100% open-source.

Consulte o arquivo [LICENSE](LICENSE) para os termos completos.

---

<div align="center">

Desenvolvido com dedicação por **[David Alves](https://github.com/david-alvs)**

</div>
