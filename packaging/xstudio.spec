# PyInstaller recipe. Run from the project root: pyinstaller packaging/xstudio.spec
import re
from pathlib import Path

root = Path(SPECPATH).parent
version = re.search(r'__version__ = "([\d.]+)"', (root / "xstudio/__init__.py").read_text()).group(1)
parts = tuple(int(x) for x in version.split(".")) + (0,)
info = root / "packaging/version_info.txt"
info.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={parts}, prodvers={parts}),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('FileDescription', 'XStudio'), StringStruct('ProductName', 'XStudio'),
    StringStruct('CompanyName', 'XStudio contributors'), StringStruct('LegalCopyright', 'MIT License'),
    StringStruct('OriginalFilename', 'XStudio.exe'),
    StringStruct('FileVersion', '{version}'), StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""")

a = Analysis([str(root / "run.py")], pathex=[str(root)],
             datas=[(str(root / "xstudio/assets"), "xstudio/assets")],
             excludes=["tkinter", "unittest", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="XStudio", console=False, upx=False,
          icon=str(root / "packaging/xstudio.ico"), version=str(info))
COLLECT(exe, a.binaries, a.datas, upx=False, name="XStudio")
