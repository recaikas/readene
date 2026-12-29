@echo off
rem Python 3.12 (64 bit) kurulu bir Windows'ta EXE uretir: dist\YuzGruplayici.exe
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
py -3.12 -m venv .venv || goto hata
.venv\Scripts\python -m pip install -r requirements-dev.txt || goto hata
.venv\Scripts\python modelleri_indir.py || goto hata
.venv\Scripts\python -m pytest -q -n 2 tests || goto hata
.venv\Scripts\python -m PyInstaller --noconfirm YuzGruplayici.spec || goto hata
echo.
echo Hazir: %cd%\dist\YuzGruplayici.exe
pause
exit /b 0
:hata
echo.
echo Derleme tamamlanamadi. Yukaridaki hataya bakin.
pause
exit /b 1
