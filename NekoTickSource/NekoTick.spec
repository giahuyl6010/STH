# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['study_helper_liquid.py'],
    pathex=[],
    binaries=[],
    datas=[('liquid_ui', 'liquid_ui')],
    hiddenimports=['pystray._win32', 'webview.platforms.edgechromium', 'mutagen'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NekoTick',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt',
    icon=['liquid_ui/neko-tick.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='NekoTick',
)
