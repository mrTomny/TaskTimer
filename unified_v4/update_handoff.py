"""Standalone stdlib helper, copied outside the application before replacement."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import importlib.util

def wait_parent(pid):
    if os.name!='nt':raise RuntimeError('Windows update helper required')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
    kernel.OpenProcess.restype=ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong]
    kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=kernel.OpenProcess(0x00100000,False,pid)
    if not handle:
        if ctypes.get_last_error()==87:return
        raise OSError('Cannot wait for TaskTimer process')
    try:
        if kernel.WaitForSingleObject(handle,300000)!=0:raise TimeoutError('TaskTimer is still running; update cancelled')
    finally:kernel.CloseHandle(handle)

def run_source(plan):
    spec=importlib.util.spec_from_file_location('tasktimer_verified_patch',plan['engine'])
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    patch=module.Patch(plan['package'],plan['root']);journal=None
    try:
        journal=patch.install()
        previous=os.environ.get('QT_QPA_PLATFORM')
        try:
            os.environ['QT_QPA_PLATFORM']='offscreen';patch.test(journal.name)
        finally:
            if previous is None:os.environ.pop('QT_QPA_PLATFORM',None)
            else:os.environ['QT_QPA_PLATFORM']=previous
        patch.launch(journal.name)
    except BaseException:
        if journal is not None:patch.rollback(journal.name)
        subprocess.Popen(plan['restart'],cwd=plan['root'])
        raise

def main():
    plan_path=Path(sys.argv[1]);plan=json.loads(plan_path.read_text('utf-8'))
    receipt=plan_path.parent/'result.json'
    try:
        wait_parent(plan['pid']);run_source(plan)
        result={'ok':True,'text':'Обновление установлено и проверено.'}
    except Exception as exc:result={'ok':False,'text':'Обновление не установлено: '+str(exc)}
    receipt.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    return 0 if result['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
