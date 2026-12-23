@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/2] Kiem tra / cai dat PyInstaller va pywebview...
python -m pip install --upgrade pyinstaller pywebview pystray pillow
echo [2/2] Dang dong goi StudyHelper.exe...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --name "StudyHelper" ^
  --add-data "liquid_ui;liquid_ui" ^
  --hidden-import "pystray._win32" ^
  --hidden-import "webview.platforms.edgechromium" ^
  study_helper_liquid.py
echo.
echo Hoan tat! Tep chay nam tai: dist\StudyHelper\StudyHelper.exe
pause
