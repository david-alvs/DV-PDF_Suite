"""
Projeto: DV-PDF_Suite
Autor: David Alves
GitHub: https://github.com/david-alvs
"""

from PySide6.QtCore import QThread, Signal
from PyPDF2 import PdfWriter

class MergeWorker(QThread):
    """
    Class responsável por fazer a junção dos PDFs de forma concorrente com a execução principal do programa.
    Permite com que se possa utilizar a GUI do sistema sem travamentos enquanto os arquivos são juntados.
    """

    # Signal emitido quando um erro ocorrer
    error = Signal(str, str)

    # Signal emitido quando o merge for realizado com sucesso
    succeeded = Signal()

    def __init__(self, pdfs: list, merged_pdf_name: tuple):
        super().__init__()
        self._pdfs = pdfs
        self._merged_pdf_name = merged_pdf_name

    def run(self):
        try:
            # Realiza o merge
            merger = PdfWriter()
            file_with_error = ''
            for pdf in self._pdfs:
                file_with_error = pdf
                merger.append(pdf)
            merger.write(self._merged_pdf_name[0])
        except Exception as exp:
            self.error.emit(file_with_error, str(exp))
        else:
            self.succeeded.emit()
        finally:
            merger.close()
