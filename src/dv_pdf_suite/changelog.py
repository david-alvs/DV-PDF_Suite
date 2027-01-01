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
        version="2.1.2",
        date="01/01/2027",
        headline="Versão completa na barra superior e textos de atualização mais limpos",
        highlights=(
            ChangeHighlight(
                tag="Melhoria",
                title="Versão completa visível na barra superior",
                description=(
                    "O selo ao lado do nome do aplicativo agora mostra a versão completa "
                    "(ex.: v2.1.2), facilitando conferir imediatamente após uma atualização."
                ),
            ),
            ChangeHighlight(
                tag="Melhoria",
                title="Mensagens de atualização e novidades mais simples",
                description=(
                    "Textos da tela de atualização e do resumo de novidades simplificados "
                    "para uma leitura mais clara e direta."
                ),
            ),
        ),
    ),
    ReleaseNotesEntry(
        version="2.1.1",
        date="01/01/2027",
        headline="Pasta padrão em Documentos e link 'Abrir pasta' mais confiável",
        highlights=(
            ChangeHighlight(
                tag="Correção",
                title="Botão 'Abrir pasta' sempre abre o arquivo exato salvo",
                description=(
                    "Corrigido o atalho das notificações para abrir exatamente a pasta e "
                    "destacar o arquivo salvo, mesmo em pastas com espaços, vírgulas, acentos "
                    "ou no OneDrive."
                ),
            ),
            ChangeHighlight(
                tag="Melhoria",
                title="Diretório inicial padrão em Documentos",
                description=(
                    "Ao escolher arquivos pela primeira vez (ou se a última pasta não existir "
                    "mais), o seletor abre diretamente na pasta Documentos, continuando a "
                    "lembrar a última pasta usada."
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
                title="Atualizações automáticas e tela de novidades",
                description=(
                    "Aviso discreto no canto da janela quando houver uma nova versão disponível, "
                    "com atualização rápida e resumo das novidades ao abrir."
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
