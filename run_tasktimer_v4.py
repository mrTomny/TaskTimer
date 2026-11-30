"""--test selects the sandbox; normal launch uses APPDATA/TaskTimer."""
import traceback
import sys
from pathlib import Path
from unified_v4.launcher import main

if __name__ == '__main__':
    try:
        result = main()
        raise SystemExit(result)
    except Exception as exc:
        traceback.print_exc()
        if '--smoke-test' not in sys.argv and (Path(sys.executable).stem.lower()=='pythonw' or getattr(sys,'frozen',False)):
            try:
                from PyQt6.QtWidgets import QApplication,QMessageBox
            except ImportError:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,str(exc),'TaskTimer — запуск остановлен',0x10)
            else:
                app=QApplication.instance() or QApplication(sys.argv)
                QMessageBox.critical(None,'TaskTimer — запуск остановлен',str(exc))
        raise SystemExit(1)
