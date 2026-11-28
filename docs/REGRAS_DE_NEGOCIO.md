# Documento de Regras de Negócio — DV-PDF Suite

**Versão do Documento:** 1.0  
**Data:** 28/11/2026  
**Responsável:** David Alves  
**Status:** Base Oficial para Desenvolvimento da v2.0

---

## 1. Visão do Produto

O **DV-PDF Suite** é uma aplicação desktop moderna, leve, rápida e 100% offline para visualização, organização e manipulação completa de documentos PDF.

Seu objetivo é unir a **simplicidade e beleza** de aplicativos modernos com a **potência e agilidade** de uma suíte profissional de PDF — sem anúncios, sem limites de upload na nuvem, sem assinaturas e sem lentidão.

### Pilares Fundamentais
1. **Visual Moderno, Limpo e Agradável:** Interface minimalista, bem espaçada, ícones vetoriais nítidos, suporte a Tema Claro e Tema Escuro.
2. **Leveza e Agilidade:** Inicialização rápida, baixo consumo de RAM, rolagem fluida mesmo em documentos com centenas de páginas.
3. **Manipulação Visual por Miniaturas:** O usuário vê exatamente cada página do(s) documento(s) como miniaturas interativas para selecionar, excluir, reordenar, rotacionar, duplicar e extrair com total confiança.
4. **Segurança e Privacidade Total:** 100% local/offline; nenhum documento é enviado para servidores externos.
5. **Confiabilidade:** Operações não-destrutivas na área de trabalho, Undo/Redo e gravação atômica de arquivos.

---

## 2. Conceitos de Domínio

Para permitir edição instantânea, leve e reversível, o DV-PDF Suite trabalha com o modelo de **Área de Trabalho Virtual (Workspace)**:

- **Documento Fonte (`SourceDocument`):** Um arquivo PDF (ou imagem convertida) carregado em modo somente leitura. Mantém referência ao caminho no disco, quantidade de páginas, metadados e status de proteção por senha.
- **Página Virtual (`PageItem`):** Representa uma página exibida na grade de miniaturas. Contém:
  - `id`: identificador único na sessão;
  - `source_id`: referência ao `SourceDocument` (ou `BLANK` para página em branco);
  - `source_page_index`: índice 0-based da página no documento original;
  - `rotation`: rotação adicional aplicada pelo usuário (`0`, `90`, `180`, `270`);
  - `source_label`: nome amigável do arquivo de origem + número original da página.
- **Área de Trabalho (`DocumentWorkspace`):** Lista ordenada de `PageItem`s com pilha completa de **Desfazer/Refazer (Undo/Redo)**. Nenhuma edição altera os arquivos originais no disco até que o usuário execute uma ação explícita de **Salvar / Exportar**.

---

## 3. Regras de Negócio (RN)

### Integridade e Segurança de Arquivos
- **RN-001 (Edição Não-Destrutiva):** Adicionar, reordenar, rotacionar, duplicar ou excluir páginas afeta apenas o `DocumentWorkspace` em memória. Os arquivos originais no disco jamais são modificados automaticamente.
- **RN-002 (Gravação Atômica):** Toda exportação ou salvamento deve ser gravada primeiro em um arquivo temporário (`.tmp`) no mesmo diretório de destino e somente movida para o nome final após escrita bem-sucedida, evitando arquivos corrompidos em caso de erro ou cancelamento.
- **RN-003 (Proteção contra Sobrescrita de Arquivo Aberto):** Se o usuário escolher salvar sobre um arquivo que está atualmente aberto como fonte no Workspace, o sistema deve solicitar confirmação explícita e utilizar escrita em arquivo temporário + fechamento seguro dos handles antes de substituir o original.
- **RN-004 (Extensão Garantida):** Ao salvar um PDF, se o usuário omitir a extensão `.pdf`, o sistema deve adicioná-la automaticamente.
- **RN-005 (Validação de Entrada):** Ao importar arquivos (via botão ou Drag & Drop), o sistema deve validar se o arquivo existe, é legível e é um formato suportado (PDF ou imagem suportada). Arquivos inválidos ou corrompidos não devem travar o app — devem ser reportados de forma clara e amigável, permitindo que os demais arquivos válidos sejam carregados normalmente.
- **RN-006 (PDFs Protegidos por Senha):** Ao detectar um PDF criptografado que exige senha de abertura, o sistema deve exibir um diálogo seguro solicitando a senha. Se o usuário cancelar, apenas aquele arquivo é ignorado; se informar senha incorreta, permite nova tentativa.

### Experiência de Edição e Produtividade
- **RN-007 (Histórico Undo/Redo):** Toda alteração estrutural no Workspace (adicionar páginas, remover, reordenar, rotacionar, duplicar, inserir página em branco) deve ser reversível via `Ctrl+Z` e refazível via `Ctrl+Y` / `Ctrl+Shift+Z`.
- **RN-008 (Alterações Não Salvas):** Ao tentar fechar a aplicação ou limpar o Workspace quando houver alterações pendentes, o sistema deve alertar o usuário para evitar perda acidental de trabalho.
- **RN-009 (Seleção Consistente):** A seleção de páginas na grade deve suportar clique simples, `Ctrl+Clique` (múltipla não contígua), `Shift+Clique` (intervalo), seleção por arrasto (rubber-band), `Ctrl+A` (selecionar tudo), inversão de seleção e atalhos rápidos (Páginas Pares, Páginas Ímpares, Intervalo personalizado como `1-3, 5, 10-12`).
- **RN-010 (Progresso Real e Cancelamento):** Qualquer operação em lote (abertura de PDFs grandes, exportação, compressão, conversão para imagens) deve exibir barra de progresso com percentual real e botão de cancelamento que interrompa a tarefa de forma limpa.

### Performance, Memória e Privacidade
- **RN-011 (Renderização Sob Demanda e Cache LRU):** Miniaturas devem ser renderizadas em threads em segundo plano (`QThreadPool`) sob demanda (priorizando páginas visíveis na viewport) e armazenadas em cache LRU com limite de memória configurável, garantindo fluidez mesmo em documentos com 500+ páginas.
- **RN-012 (Privacidade 100% Offline):** O aplicativo não faz upload de documentos, não exige conta/login e não envia telemetria.
- **RN-013 (Preservação de Qualidade por Padrão):** Mesclagem, extração, reordenação e rotação sem compressão explícita devem preservar a qualidade vetorial e textual original dos PDFs (sem rasterizar páginas).
- **RN-014 (Limpeza de Recursos Temporários):** Todos os handles de arquivos abertos e temporários criados durante a sessão devem ser encerrados e removidos corretamente ao fechar documentos ou sair do app.
- **RN-015 (Preferências Persistentes):** Tema escolhido (Claro/Escuro/Sistema), tamanho das miniaturas, último diretório acessado e tamanho/posição da janela devem ser lembrados entre sessões.

---

## 4. Requisitos Funcionais (RF)

### Módulo 1 — Área de Trabalho Visual (Miniaturas) [CORE]
- **RF-01.1:** Abrir um ou múltiplos PDFs via botão, menu, `Ctrl+O` ou **Drag & Drop** direto na janela (inclusive arrastando arquivos para uma posição específica entre páginas).
- **RF-01.2:** Exibir todas as páginas como cartões modernos de miniaturas com: número sequencial atual, indicação discreta do arquivo/página de origem, badge de rotação e ações rápidas ao passar o mouse (*hover*: visualizar, rotacionar, excluir).
- **RF-01.3:** Controle deslizante (slider) de tamanho das miniaturas (Pequeno, Médio, Grande, Extra Grande) + `Ctrl + Scroll`.
- **RF-01.4:** Reordenar uma ou múltiplas páginas selecionadas via **Drag & Drop** na grade (e também por atalhos/botões).
- **RF-01.5:** Excluir páginas selecionadas (`Delete`), duplicar páginas (`Ctrl+D`), inverter ordem, ordenar por arquivo e inserir página em branco (A4/Carta/igual à página vizinha).
- **RF-01.6:** Menu de contexto (botão direito) rico sobre as miniaturas com todas as ações rápidas.
- **RF-01.7:** Barra lateral opcional (recolhível) listando os arquivos carregados na sessão (com contagem de páginas, tamanho em MB e ação para remover todas as páginas daquele arquivo ou adicionar mais).

### Módulo 2 — Visualizador / Preview Rápido
- **RF-02.1:** Duplo clique em uma miniatura ou pressionar `Espaço` abre o visualizador rápido em alta resolução.
- **RF-02.2:** Suporte a zoom fluido (`Ctrl+Scroll`, ajustar à largura, ajustar à página, 100%), navegação entre páginas (setas/scroll) e rotação rápida durante a visualização.

### Módulo 3 — Mesclar, Dividir e Extrair
- **RF-03.1 (Exportar / Mesclar Workspace):** Salvar todo o Workspace atual em um único PDF na ordem e rotação exatas das miniaturas, com opção de criar marcadores (*bookmarks*) automáticos por documento de origem.
- **RF-03.2 (Extrair Selecionadas):** Salvar apenas as páginas selecionadas em um novo PDF (com opção de mantê-las ou removê-las do Workspace atual).
- **RF-03.3 (Dividir PDF):**
  - Dividir por intervalos personalizados (ex.: `1-3, 4-7, 8-10`);
  - Dividir a cada `N` páginas;
  - Dividir cada página em um PDF separado;
  - Dividir por tamanho máximo aproximado (ex.: máx. 5 MB por parte).

### Módulo 4 — Rotação e Organização de Página
- **RF-04.1:** Rotacionar páginas selecionadas em 90° horário, 90° anti-horário ou 180°, atualizando imediatamente a miniatura.
- **RF-04.2:** Padronizar tamanho de página na exportação (opcional: manter original ou ajustar para A4/Carta).

### Módulo 5 — Compressão e Otimização
- **RF-05.1:** Comprimir PDF com perfis claros:
  - **Leve (Alta Qualidade):** limpeza estrutural, deduplicação e compressão sem perda de streams (`deflate`/garbage collection);
  - **Equilibrado (Recomendado):** reamostragem inteligente de imagens (ex.: 150 DPI, JPEG qualidade 75%) + limpeza estrutural;
  - **Máxima Compressão (Web/E-mail):** imagens em 96–110 DPI, qualidade reduzida + remoção de metadados opcionais.
- **RF-05.2:** Exibir comparativo antes/depois (tamanho original vs. tamanho final e percentual economizado).

### Módulo 6 — Conversão Imagens ↔ PDF
- **RF-06.1 (Imagens → PDF):** Permitir arrastar ou importar imagens (`PNG`, `JPG/JPEG`, `WEBP`, `BMP`, `TIFF`) diretamente para a grade como páginas, com ajuste automático de margens/orientação.
- **RF-06.2 (PDF → Imagens):** Exportar todas ou as páginas selecionadas como `PNG` ou `JPEG` em uma pasta escolhida, com seleção de DPI (`72`, `150`, `300`) e padrão de nomenclatura.

### Módulo 7 — Segurança e Proteção
- **RF-07.1 (Proteger PDF):** Criptografar PDF na exportação com AES-256, definindo senha de abertura (usuário) e/ou senha de proprietário com controle de permissões (impressão, cópia de texto, modificação).
- **RF-07.2 (Desbloquear PDF):** Remover proteção de senha de um PDF mediante autenticação com a senha válida do usuário.

### Módulo 8 — Marca d'Água e Numeração de Páginas
- **RF-08.1 (Marca d'Água):** Aplicar texto (ex.: "CONFIDENCIAL", "RASCUNHO") ou imagem/logo sobre páginas selecionadas ou todas, configurando opacidade, rotação, tamanho, cor e posição (centro/cantos/mosaico).
- **RF-08.2 (Numeração de Páginas):** Inserir numeração configurável (ex.: `1`, `1 / 10`, `Página 1 de 10`), posição (cabeçalho/rodapé — esquerda/centro/direita), página inicial e fonte/tamanho.

### Módulo 9 — Metadados e Inspeção
- **RF-09.1:** Visualizar e editar propriedades do PDF (Título, Autor, Assunto, Palavras-chave, Criador) e exibir informações técnicas (versão PDF, nº de páginas, tamanho, criptografia).
- **RF-09.2:** Botão "Limpar Metadados" para remoção rápida de dados pessoais antes de compartilhar.

### Módulo 10 — Recursos Avançados (Fases Futuras)
- **RF-10.1:** Busca de texto dentro dos documentos carregados com salto direto para a página.
- **RF-10.2:** Inserção de assinatura visual (imagem PNG transparente ou desenho livre) e carimbos rápidos.
- **RF-10.3:** OCR local opcional (integração com Tesseract) para tornar PDFs escaneados pesquisáveis.
- **RF-10.4:** Recorte visual de margens (*Crop*) e comparação visual lado a lado entre dois PDFs.

---

## 5. Requisitos Não-Funcionais (RNF)

| Código | Categoria | Meta |
|---|---|---|
| **RNF-01** | Inicialização | Abrir a janela principal pronta para uso em **< 1,5 segundo**. |
| **RNF-02** | Fluidez UI | Rolagem da grade de miniaturas sem engasgos mesmo com **500+ páginas**. |
| **RNF-03** | Consumo de RAM | Cache de miniaturas limitado (ex.: ~150–250 MB máx. configurável), liberando páginas fora da janela recente. |
| **RNF-04** | Estética | Visual moderno nível aplicativo nativo Windows 11 / macOS, com bordas arredondadas sutis, micro-interações em hover/seleção, zero elementos pixelados e suporte completo a High-DPI (125%, 150%, 200%). |
| **RNF-05** | Acessibilidade / Atalhos | Navegação por teclado completa e atalhos intuitivos (`Ctrl+O`, `Ctrl+S`, `Ctrl+Z`, `Ctrl+Y`, `Delete`, `Espaço`, `Ctrl+A`, `Ctrl+R`). |
| **RNF-06** | Manutenibilidade | Separação estrita `core/` (sem Qt) vs `ui/`, código tipado, formatado com `ruff` e cobertura de testes automatizados no motor PDF (`pytest`). |
| **RNF-07** | Distribuição | Gerável como executável Windows standalone (`.exe`) e/ou instalador limpo. |

---

## 6. Roadmap de Entrega por Fases

- **Fase 0 — Fundação & Governança (Concluída):** Limpeza PyCharm, setup VS Code, migração `pip` → `uv`, análise do legado, `AGENTS.md`, `REGRAS_DE_NEGOCIO.md`, `STATUS.md`.
- **Fase 1 — Arquitetura Base & Design System:** Estrutura `src/dv_pdf_suite/`, sistema de temas Claro/Escuro (QSS moderno), biblioteca de ícones SVG limpos, sistema de configurações persistentes e logging.
- **Fase 2 — Motor PDF + Grade Visual de Miniaturas (MVP Poderoso):** `DocumentWorkspace` não-destrutivo + Undo/Redo, renderização assíncrona com cache LRU via PyMuPDF, grade de miniaturas com zoom, Drag & Drop (arquivos e reordenação de páginas), seleção avançada, exclusão, duplicação, rotação, página em branco, painel de arquivos e Exportar/Mesclar atômico.
- **Fase 3 — Preview Rápido + Dividir, Extrair & Imagens ↔ PDF:** Leitor/preview de alta nitidez (`Espaço`/duplo clique), ferramenta completa de Divisão/Extração, importação de imagens na grade e exportação de páginas para PNG/JPG.
- **Fase 4 — Compressão, Segurança, Marca d'Água, Numeração & Metadados:** Perfis de compressão com comparativo de ganho, criptografia AES-256 e desbloqueio, marca d'água/numeração configuráveis e editor/limpador de metadados.
- **Fase 5 — Polimento, Performance Extreme & Empacotamento:** Testes E2E/stress com PDFs grandes (500+ páginas), ajustes de High-DPI, atalhos globais, tela Sobre moderna e build `.exe` otimizado.
- **Fase 6 — Recursos Avançados (v2.1+):** Busca de texto, assinatura visual, recorte de páginas e OCR local opcional.
