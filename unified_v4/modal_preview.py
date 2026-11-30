"""Non-persistent visual smoke preview for the three V4 modals.

No application host, profile or task repository is loaded here. The values are
local demo data. Use: python -m unified_v4.modal_preview close|contract|expired
"""
from __future__ import annotations
import sys
from datetime import datetime
from types import SimpleNamespace
from PyQt6.QtWidgets import QApplication, QDialog
from .modals import V4CloseDialog, V4TaskDialog, V4ExpiredDialog


def main():
    mode=sys.argv[1].lower() if len(sys.argv)>1 else 'close'
    app=QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    if mode=='close':
        modal=V4CloseDialog(tray_available=True,unfinished=True)
    elif mode=='contract':
        modal=V4TaskDialog(title='Новый контракт',tz_offset=3,get_templates_cb=lambda: [])
    elif mode=='expired':
        task=SimpleNamespace(task='ДЕМО — Проверить базу',client='Снабинструмент',
                             deadline=datetime(2026,11,6,17,52))
        modal=V4ExpiredDialog(task)
    else:
        raise SystemExit('Expected close, contract or expired')
    modal.setWindowTitle('TaskTimer 4.0 — MODAL VISUAL PREVIEW (только демоданные)')
    modal.exec()
    return 0

if __name__=='__main__':
    raise SystemExit(main())
