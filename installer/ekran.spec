# PyInstaller tanımı: build.ps1 çalıştırır (elle: pyinstaller installer\ekran.spec)
# Çıktı: dist\ekran\ (ekran.exe = tepsi uygulaması, ekran-cli.exe = komut satırı)
# ruff: noqa
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "build", "ekran.ico")

# PySide6 kurulumunda gelen ama kullanılmayan büyük modüller
EXCLUDES = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
    "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets", "PySide6.QtSvg", "PySide6.QtXml", "PySide6.QtBluetooth",
    "PySide6.QtPositioning", "PySide6.QtSerialPort", "PySide6.QtSensors",
    "tkinter", "unittest", "pydoc", "test",
]


def analysis(script):
    return Analysis(
        [os.path.join(ROOT, "installer", script)],
        pathex=[os.path.join(ROOT, "src")],
        excludes=EXCLUDES,
        datas=[(os.path.join(ROOT, "src", "ekran", "data", "projects.json"), "ekran/data")],
        noarchive=False,
    )


gui = analysis("run_gui.py")
cli = analysis("run_cli.py")

gui_exe = EXE(
    PYZ(gui.pure), gui.scripts, [],
    exclude_binaries=True, name="ekran", console=False, icon=ICON,
    version=os.path.join(ROOT, "build", "version_info.txt"),
)
cli_exe = EXE(
    PYZ(cli.pure), cli.scripts, [],
    exclude_binaries=True, name="ekran-cli", console=True, icon=ICON,
    version=os.path.join(ROOT, "build", "version_info.txt"),
)

coll = COLLECT(
    gui_exe, gui.binaries, gui.datas,
    cli_exe, cli.binaries, cli.datas,
    name="ekran",
)
