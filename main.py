"""
Projeto: DV-PDF_Suite
Autor: David Alves
GitHub: https://github.com/david-alvs
"""

# Gerar executavel -> pyinstaller --onefile -w main.py --name 'GCP - PDF Merger' -i 'img/pdf.ico'
# py -m venv venv | depois para ativar o venv -> venv\Scripts\activate
# pip freeze > requirements.txt
# pip install -r requirements.txt --upgrade
# pip install --upgrade package_name
# Novo nome DV - PDF Suite


import sys
from PySide6.QtWidgets import QApplication
from main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)

    main_window = MainWindow()
    main_window.show()

    sys.exit(app.exec())
