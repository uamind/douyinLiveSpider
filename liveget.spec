# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[('.venv/lib/python3.11/site-packages/py_mini_racer/libmini_racer.dylib', '.')],
    datas=[('logo', 'logo'), ('sign.js', '.'), ('.venv/lib/python3.11/site-packages/py_mini_racer/icudtl.dat', '.'), ('.venv/lib/python3.11/site-packages/py_mini_racer/snapshot_blob.bin', '.')],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='liveget',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['logo/icon.icns'],
)
app = BUNDLE(
    exe,
    name='liveget.app',
    icon='./logo/icon.icns',
    bundle_identifier=None,
)
