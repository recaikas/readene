import multiprocessing
import sys


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "--self-test":
        from kopya.selftest import run

        return run(sys.argv[2], sys.argv[3])

    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    from PySide6.QtWidgets import QApplication

    from kopya import APP_ID, APP_NAME, VERSION
    from kopya.ui import theme
    from kopya.ui.main_window import MainWindow

    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(VERSION)
    QLocale.setDefault(QLocale(QLocale.Language.Turkish))
    translator = QTranslator(app)
    if translator.load("qtbase_tr", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    theme.apply(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    multiprocessing.freeze_support()  # EXE'nin önizleme süreci buradan çalışır
    sys.exit(main())
