# -*- mode: python ; coding: utf-8 -*-
"""TaskTimer 4.0 DEV onedir. Build on the target OS; Windows x64 is pending QA."""
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

root=Path(SPECPATH)
packages=['AI','tabs','unified_v4','mini_players_v4']
packages += sorted(p.name for p in root.glob('visual_*_v4') if (p/'__init__.py').is_file())
hidden=[]
for package in packages:
    hidden += collect_submodules(package,filter=lambda name: '.tests' not in name and 'копия' not in name)
data=[(str(root/'assets'),'assets'),(str(root/'mini_players_v4/assets'),'mini_players_v4/assets'),
      (str(root/'unified_v4/assets'),'unified_v4/assets'),
      (str(root/'TaskTimer.ico'),'.'),(str(root/'logo.png'),'.'),
      (str(root/'tasktimer-v4-runtime.json'),'.')]
for package in packages:
    artwork=root/package/'assets'
    if package.startswith('visual_') and artwork.is_dir():
        data.append((str(artwork),package+'/assets'))
data.append((str(root/'unified_v4/update_installer.ps1'),'unified_v4'))
for package in ('certifi','botocore','boto3'):
    data += collect_data_files(package,include_py_files=False)
# Optional local model server is never downloaded or made mandatory at build.
# Include only explicitly supplied native runtime files, not model/user data.
binaries=[]
if (root/'runtime').is_dir():
    for file in (root/'runtime').iterdir():
        if file.is_file() and file.suffix.lower() in ('.dll','.exe'):
            binaries.append((str(file),'runtime'))
a=Analysis([str(root/'run_tasktimer_v4.py')],pathex=[str(root)],binaries=binaries,datas=data,
    hiddenimports=sorted(set(hidden+['openpyxl']+(['pyttsx3.drivers.sapi5','pythoncom','win32com.client'] if sys.platform=='win32' else []))),hookspath=[],hooksconfig={},runtime_hooks=[],
    excludes=['pytest','tests'],noarchive=False,optimize=0)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='TaskTimer',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    disable_windowed_traceback=False,argv_emulation=False,target_arch=None,
    codesign_identity=None,entitlements_file=None,icon=str(root/'unified_v4/assets/TaskTimer4.ico'))
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='TaskTimer')
