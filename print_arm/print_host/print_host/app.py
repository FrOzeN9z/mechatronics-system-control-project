from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main() -> int:
    app = QApplication([])
    app.setApplicationName("Print Host")
    w = MainWindow()
    w.show()
    return app.exec()
