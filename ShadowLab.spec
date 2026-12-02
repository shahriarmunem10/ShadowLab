import os
from pathlib import Path

import uv
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH)
uv_bin = uv.find_uv_bin()

datas = [
    (str(root / "assets"), "assets"),
    (str(root / "model_manager" / "catalog.json"), "model_manager"),
    (str(root / "engines" / "workers"), "engines/workers"),
]
datas += collect_data_files("imageio_ffmpeg")

binaries = [(str(uv_bin), ".")]

hiddenimports = []
hiddenimports += collect_submodules("PySide6.QtSvg")
hiddenimports += ["PySide6.QtMultimedia", "PySide6.QtSvg", "pynvml", "psutil", "soundfile", "imageio_ffmpeg"]

icon_path = root / "assets" / "icon.ico"

a = Analysis(
    [str(root / "shadowlab.py")],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ShadowLab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(icon_path) if os.name == "nt" and icon_path.exists() else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ShadowLab",
)
