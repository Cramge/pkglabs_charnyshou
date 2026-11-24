a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[("results/benchmark.json", "results"), ("results/benchmark.csv", "results")],
    hiddenimports=["PIL.ImageTk", "PIL.PngImagePlugin"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="RasterLab",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
app = COLLECT(
    exe, a.binaries, a.datas,
    strip=False,
    upx=False,
    name="RasterLab",
)
