"""Exceções de domínio do motor PDF."""

from __future__ import annotations


class PdfError(Exception):
    """Erro base para operações em documentos PDF ou imagens."""


class UnsupportedFileError(PdfError):
    """Arquivo não suportado ou não encontrado."""


class CorruptedPdfError(PdfError):
    """Arquivo PDF ou imagem corrompida/ilegível."""


class PasswordRequiredError(PdfError):
    """PDF protegido por senha de abertura."""


class InvalidPasswordError(PdfError):
    """Senha fornecida para o PDF está incorreta."""
