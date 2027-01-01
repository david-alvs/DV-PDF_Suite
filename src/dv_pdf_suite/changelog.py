"""Registro estruturado de novidades por versão para a tela 'O que mudou' (100% offline)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChangeHighlight:
    """Um destaque individual exibido na janela de novidades da versão."""

    tag: str  # "Novo", "Melhoria", "Correção"
    title: str
    description: str


@dataclass(frozen=True, slots=True)
class ReleaseNotesEntry:
    """Notas de lançamento de uma versão do DV-PDF Suite."""

    version: str
    date: str
    headline: str
    highlights: tuple[ChangeHighlight, ...]


RELEASE_HISTORY: tuple[ReleaseNotesEntry, ...] = (
    ReleaseNotesEntry(
        version="2.1.1",
        date="01/01/2027",
        headline="Pasta padrão em Documentos e link 'Abrir pasta' do Toast 100% confiável",
        highlights=(
            ChangeHighlight(
                tag="Correção",
                title="Botão 'Abrir pasta' do Toast sempre abre o arquivo exato salvo",
                description=(
                    "Substituído o comando 'explorer /select,' pela API nativa do Windows Shell "
                    "(SHOpenFolderAndSelectItems), funcionando com espaços, vírgulas, acentos, "
                    "parênteses, OneDrive e pastas de rede sem redirecionar para outro local."
                ),
            ),
            ChangeHighlight(
                tag="Melhoria",
                title="Diretório inicial padrão em Documentos",
                description=(
                    "Ao clicar em 'Escolher Arquivos...' pela primeira vez (ou se a última pasta "
                    "não existir mais), o diálogo abre diretamente na pasta Documentos oficial do "
                    "usuário, mantendo a lembrança da última pasta usada."
                ),
            ),
        ),
    ),
    ReleaseNotesEntry(
        version="2.1.0",
        date="01/12/2026",
        headline="Visualizador contínuo, Aero Snap, menu para imagens e atualizações inteligentes",
        highlights=(
            ChangeHighlight(
                tag="Novo",
                title="Visualização com rolagem contínua",
                description=(
                    "Role livremente por todas as páginas no visualizador rápido sem precisar "
                    "clicar em 'Próxima página', com zoom Ctrl+Scroll e renderização sob demanda."
                ),
            ),
            ChangeHighlight(
                tag="Novo",
                title="Rotação rápida com Ctrl + Shift + Setas",
                description=(
                    "Use Ctrl+Shift+→ (+90°), Ctrl+Shift+← (-90°) e Ctrl+Shift+↑/↓ (180°) "
                    "tanto na grade de miniaturas quanto no modo de visualização."
                ),
            ),
            ChangeHighlight(
                tag="Novo",
                title="Menu de contexto para PDFs e imagens (mesma janela ou separadas)",
                description=(
                    "Clique com o botão direito em PDFs, PNG, JPG, WEBP, BMP ou TIFF e escolha "
                    "'Abrir juntos na mesma janela' ou 'Abrir em janelas separadas'."
                ),
            ),
            ChangeHighlight(
                tag="Novo",
                title="Atualizações inteligentes via GitHub + tela de novidades",
                description=(
                    "Verificação discreta no canto da janela com atualizações rápidas em patch "
                    "leve (sem reativar análise de antivírus no trabalho) e rollback automático."
                ),
            ),
            ChangeHighlight(
                tag="Melhoria",
                title="Dividir tela com Windows + Setas (Aero Snap)",
                description=(
                    "A janela frameless agora suporta encaixe nativo em meia tela e cantos do "
                    "Windows com barra superior responsiva."
                ),
            ),
            ChangeHighlight(
                tag="Melhoria",
                title="Ordem de seleção preservada e ordenação natural",
                description=(
                    "O botão 'Adicionar' respeita a ordem exata em que você clica nos arquivos; "
                    "arrastar ou abrir lotes pelo Explorer segue a ordenação natural do Windows."
                ),
            ),
        ),
    ),
    ReleaseNotesEntry(
        version="2.0.0",
        date="28/11/2026",
        headline="Nova arquitetura v2.0 — Grade virtualizada, ferramentas completas e 100% offline",
        highlights=(
            ChangeHighlight(
                tag="Novo",
                title="Grade visual interativa para 500+ páginas",
                description=(
                    "Reordene páginas arrastando ao vivo, selecione por intervalo ou paridade, "
                    "duplique, exclua e desfaça/refaça ações sem alterar os arquivos originais."
                ),
            ),
            ChangeHighlight(
                tag="Novo",
                title="Dividir, comprimir, proteger AES-256, marca d'água e numeração",
                description=(
                    "Suíte completa em um único app leve com temas Claro e Escuro, exportação "
                    "para PNG/JPEG, edição/limpeza de metadados e gravação atômica segura."
                ),
            ),
        ),
    ),
)


def get_release_notes(version: str) -> ReleaseNotesEntry:
    """Retorna as notas da versão solicitada (ou a entrada mais recente como fallback)."""
    clean = version.strip().lstrip("vV")
    for entry in RELEASE_HISTORY:
        if entry.version == clean:
            return entry
    return RELEASE_HISTORY[0]


def format_release_notes_markdown(version: str) -> str:
    """Formata as notas da versão em Markdown limpo para publicar na GitHub Release."""
    entry = get_release_notes(version)
    lines = [f"## DV-PDF Suite v{entry.version} — {entry.headline}", ""]
    for item in entry.highlights:
        lines.append(f"- **[{item.tag}] {item.title}:** {item.description}")
    return "\n".join(lines)
