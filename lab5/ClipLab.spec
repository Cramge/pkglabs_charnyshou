a = Analysis(['main.py'], pathex=[], binaries=[], datas=[('examples','examples'),('results','results')], hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False, optimize=0)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='ClipLab', debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=False)
app = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='ClipLab')
