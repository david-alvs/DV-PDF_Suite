"""
Projeto: DV-PDF_Suite
Autor: David Alves
GitHub: https://github.com/david-alvs
"""

from pathlib import Path
from PySide6 import QtGui
from PySide6.QtCore import QSize, Slot, QMimeDatabase
from PySide6.QtGui import Qt, QIcon
from PySide6.QtWidgets import QMainWindow, QWidget, QTableWidget, QVBoxLayout, QHBoxLayout, QHeaderView, \
    QFrame, QFileDialog, QTableWidgetItem, QMessageBox, QToolButton, QStatusBar, QAbstractItemView

from merge_worker import MergeWorker
from progress_bar import ProgressBar
import resources.resource_rc

# Comando para compilar resource -> pyside6-rcc resource.qrc -o resource_rc.py
# Comando para gerar executavel -> pyinstaller -F -w main.py -n 'GCP - PDF Merger' -i 'img/pdf.ico'

class MainWindow(QMainWindow):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.versao = 'Versão: 1.2.0 - 64 bits'
        self.pdfs = []
        self.mergeWorker = None
        self.statusBar = None
        self.widget_principal = None
        self.v_layout = None
        self.menu_widget = None
        self.h_layout = None
        self.add_button = None
        self.remove_button = None
        self.f_separador_01 = None
        self.up_button = None
        self.down_button = None
        self.f_separador_02 = None
        self.merge_button = None
        self.about_button = None
        self.tabela_widget = None
        self.progressBar = None

        self.setupUi()

    def setupUi(self):
        self.setWindowIcon(QtGui.QIcon(':/img/pdf-row.png'))
        self.setWindowTitle(f'GCP - PDF Merger - {self.versao}')
        self.setMinimumSize(700, 400)
        self.setAcceptDrops(True)
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)

        self.widget_principal = QWidget()

        self.v_layout = QVBoxLayout()

        self.menu_widget = QWidget()
        self.h_layout = QHBoxLayout()
        self.h_layout.setContentsMargins(0, 0, 0, 0)

        self.add_button = QToolButton()
        self.add_button.setText('Adicionar')
        self.add_button.setIcon(QtGui.QIcon(':/img/add.png'))
        self.add_button.setIconSize(QSize(48, 48))
        self.add_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.add_button.setStyleSheet('QToolButton {border: 0px;}')
        self.add_button.setStatusTip("Adicionar PDF à lista")
        self.add_button.clicked.connect(self.add_button_clicked)
        self.h_layout.addWidget(self.add_button)

        self.remove_button = QToolButton()
        self.remove_button.setText('Remover')
        self.remove_button.setIcon(QtGui.QIcon(":/img/remove.png"))
        self.remove_button.setIconSize(QSize(48, 48))
        self.remove_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.remove_button.setStyleSheet('QToolButton {border: 0px;}')
        self.remove_button.setStatusTip("Remover PDF da lista")
        self.remove_button.clicked.connect(self.remove_button_clicked)
        self.h_layout.addWidget(self.remove_button)

        self.f_separador_01 = QFrame()
        self.f_separador_01.setFrameShape(QFrame.Shape.VLine)
        self.f_separador_01.setFrameShadow(QFrame.Shadow.Raised)
        self.h_layout.addWidget(self.f_separador_01)

        self.up_button = QToolButton()
        self.up_button.setText('Pra Cima')
        self.up_button.setIcon(QtGui.QIcon(":/img/up.png"))
        self.up_button.setIconSize(QSize(48, 48))
        self.up_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.up_button.setStyleSheet('QToolButton {border: 0px;}')
        self.up_button.setStatusTip("Mover para cima o PDF selecionado na lista")
        self.up_button.clicked.connect(self.up_button_clicked)
        self.h_layout.addWidget(self.up_button)

        self.down_button = QToolButton()
        self.down_button.setText('Pra Baixo')
        self.down_button.setIcon(QtGui.QIcon(":/img/down.png"))
        self.down_button.setIconSize(QSize(48, 48))
        self.down_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.down_button.setStyleSheet('QToolButton {border: 0px;}')
        self.down_button.setStatusTip("Mover para baixo o PDF selecionado na lista")
        self.down_button.clicked.connect(self.down_button_clicked)
        self.h_layout.addWidget(self.down_button)

        self.f_separador_02 = QFrame()
        self.f_separador_02.setFrameShape(QFrame.Shape.VLine)
        self.f_separador_02.setFrameShadow(QFrame.Shadow.Raised)
        self.h_layout.addWidget(self.f_separador_02)

        self.merge_button = QToolButton()
        self.merge_button.setText('Juntar PDFs')
        self.merge_button.setIcon(QtGui.QIcon(":/img/pdf.png"))
        self.merge_button.setIconSize(QSize(48, 48))
        self.merge_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.merge_button.setStyleSheet('QToolButton {border: 0px;}')
        self.merge_button.setStatusTip("Realizar o merge dos PDFs listados")
        self.merge_button.clicked.connect(self.merge_pdfs_clicked)
        self.h_layout.addWidget(self.merge_button)
        self.h_layout.addStretch()

        self.about_button = QToolButton()
        self.about_button.setText('Sobre')
        self.about_button.setIcon(QtGui.QIcon(":/img/about.png"))
        self.about_button.setIconSize(QSize(48, 48))
        self.about_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.about_button.setStyleSheet('QToolButton {border: 0px;}')
        self.about_button.setStatusTip("Informações sobre o sistema e seu desenvolvedor")
        self.about_button.clicked.connect(self.about_button_clicked)
        self.h_layout.addWidget(self.about_button)

        self.menu_widget.setLayout(self.h_layout)
        self.tabela_widget = QTableWidget()
        self.tabela_widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela_widget.setStyleSheet("""
                    QTableWidget {
                        background-color: white;
                        border: 1px solid white;
                        color: black;
                        font-family: Calibri;
                        font-size: 11px;
                    }

                    QHeaderView::section {
                        background-color: #1088da;
                        border: 1px solid white;
                        color: white;
                        font-family: Calibri;
                        font-size: 13px;
                        font-weight: bold;
                    }

                    QTableWidget QTableCornerButton::section {
                       background-color: #1088da;
                       border: 1px solid white;
                    }
                    """)
        columns = ['Nome do Arquivo',
                   'Caminho do Arquivo']
        self.tabela_widget.setColumnCount(len(columns))
        self.tabela_widget.setHorizontalHeaderLabels(columns)
        self.tabela_widget.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela_widget.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabela_widget.verticalHeader().setVisible(False)

        self.v_layout.addWidget(self.menu_widget)
        self.v_layout.addWidget(self.tabela_widget)

        self.widget_principal.setLayout(self.v_layout)
        self.setCentralWidget(self.widget_principal)

    @Slot()
    def add_button_clicked(self):
        dialog = QFileDialog(self)
        #dialog.setDirectory('C:')
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        dialog.setNameFilter("Arquivo PDF (*.pdf)")
        dialog.setViewMode(QFileDialog.ViewMode.List)

        if dialog.exec():
            self.add_pdfs(dialog.selectedFiles())

    def add_pdfs(self, pdfs):
        self.pdfs.extend(pdfs)
        numrows = len(self.pdfs)
        self.tabela_widget.setRowCount(numrows)
        icon_pdf_row = QIcon(':/img/pdf-row.png')

        row = 0
        for f in self.pdfs:
            self.tabela_widget.setItem(row, 0, QTableWidgetItem(str(Path(f).name)))
            self.tabela_widget.item(row, 0).setIcon(icon_pdf_row)
            self.tabela_widget.setItem(row, 1, QTableWidgetItem(str(Path(f))))
            row += 1

    @Slot()
    def remove_button_clicked(self):
        model_indexes = self.tabela_widget.selectedIndexes()
        count = 0
        for model_index in model_indexes:
            if count == 0:
                self.tabela_widget.removeRow(model_index.row())
            else:
                self.tabela_widget.removeRow(model_index.row() - count)
            count += 1

        self.update_pdfs_list()

    @Slot()
    def up_button_clicked(self):
        model_indexes = self.tabela_widget.selectedIndexes()

        for model_index in model_indexes:
            row = model_index.row()
            if row != 0:
                # Obtêm os dados da linha que está abaixo
                name_item_down = self.tabela_widget.takeItem(row, 0)
                path_item_down = self.tabela_widget.takeItem(row, 1)

                # Obtêm os dados da linha que está acima
                name_item_up = self.tabela_widget.takeItem(row - 1, 0)
                path_item_up = self.tabela_widget.takeItem(row - 1, 1)

                # Seta a linha de baixo para cima
                self.tabela_widget.setItem(row - 1, 0, name_item_down)
                self.tabela_widget.setItem(row - 1, 1, path_item_down)

                # Seta a linha de cima para baixo
                self.tabela_widget.setItem(row, 0, name_item_up)
                self.tabela_widget.setItem(row, 1, path_item_up)

                # Seleciona a linha que foi pra cima
                self.tabela_widget.selectRow(row - 1)
                self.tabela_widget.setCurrentIndex(self.tabela_widget.currentIndex())

        self.update_pdfs_list()

    @Slot()
    def down_button_clicked(self):
        model_indexes = self.tabela_widget.selectedIndexes()
        qtd_rows = self.tabela_widget.rowCount()

        for model_index in model_indexes:
            row = model_index.row()
            if row < (qtd_rows - 1):
                # Obtêm os dados da linha que está acima
                name_item_up = self.tabela_widget.takeItem(row, 0)
                path_item_up = self.tabela_widget.takeItem(row, 1)

                # Obtêm os dados da linha que está abaixo
                name_item_down = self.tabela_widget.takeItem(row + 1, 0)
                path_item_down = self.tabela_widget.takeItem(row + 1, 1)

                # Seta a linha de cima para baixo
                self.tabela_widget.setItem(row + 1, 0, name_item_up)
                self.tabela_widget.setItem(row + 1, 1, path_item_up)

                # Seta a linha de baixo para cima
                self.tabela_widget.setItem(row, 0, name_item_down)
                self.tabela_widget.setItem(row, 1, path_item_down)

                # Seleciona a linha que foi pra cima
                self.tabela_widget.selectRow(row + 1)
                self.tabela_widget.setCurrentIndex(self.tabela_widget.currentIndex())

        self.update_pdfs_list()

    @Slot()
    def merge_pdfs_clicked(self):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle(self.windowTitle())
        msg.setWindowIcon(self.windowIcon())
        qtd_files = self.tabela_widget.rowCount()

        if qtd_files > 1:
            merged_pdf_name = QFileDialog.getSaveFileName(self, 'Salvar PDF', filter='Arquivo PDF (*.pdf)')
            if merged_pdf_name[0].strip() == '':
                self.merge_button.setDisabled(False)
                return

            # ------------------- MERGE WORKER (THREAD)----------------------- #
            self.add_button.setEnabled(False)
            self.remove_button.setEnabled(False)
            self.up_button.setEnabled(False)
            self.down_button.setEnabled(False)
            self.merge_button.setEnabled(False)

            self.progressBar = ProgressBar(self, minimum=0, maximum=0, textVisible=False, objectName="BlueProgressBar")
            self.statusBar.addPermanentWidget(self.progressBar,1)

            self.mergeWorker = MergeWorker(self.pdfs, merged_pdf_name)
            self.mergeWorker.succeeded.connect(self.merge_succeeded)
            self.mergeWorker.error.connect(self.merge_error)
            self.mergeWorker.finished.connect(self.merge_finished)
            self.mergeWorker.start()
            # ---------------------------------------------------------------- #

        elif qtd_files == 1:
            msg.setText('Adicione mais um arquivo!')
        elif qtd_files == 0:
            msg.setText('Adicione primeiro os arquivos a serem juntados!')

        if msg.text():
            msg.exec()

    def merge_error(self, file_with_error, msg_error):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Critical)
        msg.setWindowTitle(self.windowTitle())
        msg.setWindowIcon(self.windowIcon())
        msg.setText(f'Ao tentar realizar a junção, um erro inesperado ocorreu.\n\n'
                    f'A possível causa do erro pode ter sido o arquivo: {file_with_error}\n\n'
                    f'Mensagem de Erro: {msg_error}\n\n'
                    f'Dica: Tente realizar a junção novamente sem incluir o arquivo informado acima, excluindo-o da lista.\n\n'
                    f'Favor, reporte o ocorrido ao desenvolvedor do sistema.')
        msg.exec()

    def merge_succeeded(self):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle(self.windowTitle())
        msg.setWindowIcon(self.windowIcon())
        msg.setText('Operação realizada com sucesso!')
        msg.exec()

    def merge_finished(self):
        self.add_button.setEnabled(True)
        self.remove_button.setEnabled(True)
        self.up_button.setEnabled(True)
        self.down_button.setEnabled(True)
        self.merge_button.setEnabled(True)
        self.statusBar.removeWidget(self.progressBar)
        del self.mergeWorker
        del self.progressBar

    def update_pdfs_list(self):
        self.pdfs = []
        for row in range(self.tabela_widget.rowCount()):
            self.pdfs.append(self.tabela_widget.item(row, 1).text())

    def dragEnterEvent(self, event):
        if self.find_pdf(event.mimeData()):
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self.find_pdf(event.mimeData()):
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = self.find_pdf(event.mimeData())
        if urls:
            files = []
            for url in urls:
                files.append(url.toLocalFile())
            self.add_pdfs(files)
            event.accept()
        else:
            event.ignore()

    def find_pdf(self, mime_data):
        urls = []
        db = QMimeDatabase()
        for url in mime_data.urls():
            mime_type = db.mimeTypeForUrl(url)
            if mime_type.name() == "application/pdf":
                urls.append(url)
        return urls

    def about_button_clicked(self):
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle(self.windowTitle())
        msg.setWindowIcon(self.windowIcon())
        msg.setText(f"""
            <h2>GCP - PDF Merger</h2>
            <p>Desenvolvedor: David Alves</p>
            <p>GitHub: <a href='https://github.com/david-alvs'>david-alvs</a></p>
            <p>{self.versao} (05/02/2023)</p>
            """)
        msg.exec()
