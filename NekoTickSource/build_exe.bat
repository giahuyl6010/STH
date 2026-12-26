@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/2] Kiem tra / cai dat PyInstaller, pywebview, pystray, pillow va mutagen...
python -m pip install --upgrade pyinstaller pywebview pystray pillow mutagen
echo [2/2] Dang dong goi NekoTick.exe...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --name "NekoTick" ^
  --icon "liquid_ui\neko-tick.ico" ^
  --version-file "version_info.txt" ^
  --add-data "liquid_ui;liquid_ui" ^
  --hidden-import "pystray._win32" ^
  --hidden-import "webview.platforms.edgechromium" ^
  --hidden-import "mutagen" ^
  study_helper_liquid.py
echo.
echo Hoan tat! Tep chay nam tai: dist\NekoTick\NekoTick.exe
echo De tao 1 file Setup duy nhat: mo NekoTick.iss bang Inno Setup Compiler va bam Compile.
pause
