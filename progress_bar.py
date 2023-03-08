"""
Projeto: DV-PDF_Suite
Autor: David Alves
GitHub: https://github.com/david-alvs
"""

from random import randint
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QProgressBar

class ProgressBar(QProgressBar):
    """
    Classe responsável pela barra de progresso do sistema.
    """

    style_sheet = '''
    #BlueProgressBar {
        min-height: 12px;
        max-height: 12px;
        border-radius: 6px;
    }
    #BlueProgressBar::chunk {
        border-radius: 6px;
        background-color: #1088da;
    }
    '''

    def __init__(self, *args, **kwargs):
        super(ProgressBar, self).__init__(*args, **kwargs)
        self.setStyleSheet(ProgressBar.style_sheet)
        self.setValue(0)
        if self.minimum() != self.maximum():
            self.timer = QTimer(self, timeout=self.onTimeout)
            self.timer.start(randint(1, 3) * 1000)

    def onTimeout(self):
        if self.value() >= 100:
            self.timer.stop()
            self.timer.deleteLater()
            del self.timer
            return
        self.setValue(self.value() + 1)
