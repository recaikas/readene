# PyInstaller yapılandırması:  pyinstaller KopyaTemizleyici.spec
import re

a = Analysis(
    ["main.py"],
    datas=[("assets/icon.ico", "assets")],
    hiddenimports=["pillow_heif"],
    excludes=["tkinter", "numpy", "unittest", "pydoc", "pytest", "PySide6.QtQml", "PySide6.QtQuick"],
)

# Kullanılmayan büyük Qt parçaları: yazılımsal OpenGL, PDF, QML, sanal klavye, diğer diller.
unused = re.compile(
    r"opengl32sw|Qt6(Pdf|Qml|Quick|VirtualKeyboard|OpenGL(?!Widgets))|qtvirtualkeyboard|qpdf|"
    r"translations[\\/](?!qtbase_tr)|_avif",
    re.IGNORECASE,
)
a.binaries = [item for item in a.binaries if not unused.search(item[0])]
a.datas = [item for item in a.datas if not unused.search(item[0])]

exe = EXE(
    PYZ(a.pure),
    a.scripts,
    a.binaries,
    a.datas,
    name="KopyaTemizleyici",
    icon="assets/icon.ico",
    version="version_info.txt",
    console=False,
    upx=False,  # UPX sıkıştırması antivirüs uyarılarını artırır
)
