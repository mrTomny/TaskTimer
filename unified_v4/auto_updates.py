"""Host-owned V4 updater; downloads never run in the UI thread."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from PyQt6.QtCore import QObject,QTimer,pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QMessageBox
from . import update_core as core
from .settings_jobs import settings_jobs
from .settings_live_access import read_test_settings

class AutoUpdates(QObject):
    changed=pyqtSignal()
    def __init__(self,host):
        super().__init__(host);self.host=host;self.jobs=settings_jobs(host)
        self.release={};self.text='Проверка при запуске и каждые 2 часа.';self.last_result=''
        self.manual=False;self.notified=set();self._result=None;self._download=None;self.pending=None
        self.timer=QTimer(self);self.timer.setInterval(7200000);self.timer.timeout.connect(self.check)
        self.jobs.changed.connect(self.refresh)
        self.action=QAction('Проверить обновления TaskTimer',self);self.action.triggered.connect(self.offer_or_check)
        tray=getattr(host,'tray_icon',None)
        if tray and tray.contextMenu():tray.contextMenu().addAction(self.action)
    @property
    def source(self):return not getattr(sys,'frozen',False)
    def start(self):
        tray=getattr(self.host,'tray_icon',None)
        if tray and tray.contextMenu() and self.action not in tray.contextMenu().actions():tray.contextMenu().addAction(self.action)
        from .backup_live_access import _profile_for_host
        cache=_profile_for_host(self.host)/'v4-updates'
        if cache.is_dir() and not cache.is_symlink():
            receipts=[p for p in cache.glob('update-*/result.json') if not p.is_symlink() and not p.parent.is_symlink()]
            if receipts:
                latest=max(receipts,key=lambda p:p.stat().st_mtime)
                try:
                    if latest.stat().st_size<65536:self.last_result=str(json.loads(latest.read_text('utf-8-sig'))['text'])
                except (OSError,ValueError,KeyError):self.last_result='Не удалось прочитать результат последнего обновления.'
        if self.host.is_test_mode:
            self.text='TEST: автоматическая проверка и установка отключены.';return
        if os.environ.get('TASKTIMER_DISABLE_AUTO_UPDATE')=='1' or '--smoke-test' in sys.argv:return
        self.timer.start();QTimer.singleShot(5000,self.check)
    def check(self,manual=False):
        if self.pending or any(k in self.jobs.workers for k in ('updates','update-download')):return False
        self.manual=bool(manual);self.release={};self.text='Проверка обновлений…'
        self.jobs.status.pop('update-download',None)
        beta=read_test_settings(self.host).get('beta_channel',False)
        def operation(worker):
            try:return core.fetch_release(beta,core.current_version(),self.source,worker)
            except Exception as exc:return {'text':'Не удалось проверить обновления ('+type(exc).__name__+'). Повторите позже.','url':''}
        return self.jobs.start('updates',operation)
    def refresh(self):
        result=self.jobs.results.get('updates')
        if result is not None and result is not self._result:
            self._result=result;self.release=result;self.text=result['text']
            if result.get('url'):
                self.action.setText('Доступна '+result['version']+' — обновить TaskTimer')
                if result['version'] not in self.notified:
                    self.notified.add(result['version']);tray=getattr(self.host,'tray_icon',None)
                    if tray:tray.showMessage('Обновление TaskTimer',result['text'],msecs=5000)
                if self.manual:QTimer.singleShot(0,self.offer)
        if 'update-download' in self.jobs.workers or 'update-download' in self.jobs.status:self.text=self.jobs.status['update-download']
        plan=self.jobs.results.get('update-download')
        if plan is not None and plan is not self._download:
            self._download=plan;self.pending=plan;QTimer.singleShot(0,self.handoff)
        self.changed.emit()
    def offer_or_check(self):
        if self.release.get('asset'):self.offer()
        else:self.check(True)
    def offer(self):
        if self.host.is_test_mode:
            self.text='Установка обновлений в TEST отключена.';self.changed.emit();return
        if not self.release.get('asset') or self.pending or 'update-download' in self.jobs.workers:return
        if self.release.get('prerelease') and not read_test_settings(self.host).get('beta_channel',False):
            self.text='Канал обновлений изменён. Повторите проверку.';self.changed.emit();return
        reply=QMessageBox.question(self.host,'Обновление TaskTimer',
            'Доступна версия '+self.release['version']+'. Скачать и установить?\n'
            'Будет создана полная резервная копия. После установки TaskTimer перезапустится.',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if reply!=QMessageBox.StandardButton.Yes:return
        workspace=self.host.main_stack.currentWidget()
        if workspace.screens['home'].flush_notes() is False or workspace.screens['notes'].flush_pending() is False:
            self.text='Сначала сохраните текущие заметки.';self.changed.emit();return
        self.host.save_settings();release=self.release.copy();source=self.source
        def operation(worker):
            from .backup_live_access import _profile_for_host
            from .runtime import resource_root
            from . import full_backup
            cache=_profile_for_host(self.host)/'v4-updates'
            if cache.is_symlink() or (hasattr(cache,'is_junction') and cache.is_junction()):raise ValueError('Linked update cache')
            cache.mkdir(exist_ok=True);folder=Path(tempfile.mkdtemp(prefix='update-',dir=cache))
            payload=core.download(release['asset'],folder,worker);worker.check_cancel()
            if source:
                package=core.extract_patch(payload,folder/'extracted');engine=resource_root()/'tools/patch_tool.py'
                core.load_engine(engine).Patch(package,resource_root()).verify(check_idle=False)
                shutil.copy2(engine,folder/'patch_engine.py')
                shutil.copy2(Path(__file__).with_name('update_handoff.py'),folder/'handoff.py')
                plan={'kind':'source','pid':os.getpid(),'root':str(resource_root()),'package':str(package),
                      'engine':str(folder/'patch_engine.py'),'restart':[sys.executable,'-B',str(resource_root()/'run_tasktimer_v4.py')]}
            else:
                if sys.platform!='win32':raise RuntimeError('Windows installer required')
                executable=Path(sys.executable).resolve()
                if executable.name not in ('TaskTimer.exe','TaskTimer4DEV.exe'):raise ValueError('Unexpected V4 executable')
                shutil.copy2(Path(__file__).with_name('update_installer.ps1'),folder/'installer.ps1')
                plan={'kind':'installer','pid':os.getpid(),'root':str(executable.parent),'executable':str(executable),
                      'installer':str(payload),'sha256':release['asset']['sha256']}
            worker.check_cancel();worker.progress.emit('Создание полной резервной копии перед обновлением…')
            plan['backup']=full_backup.create(self.host);worker.check_cancel()
            path=folder/'plan.json';path.write_text(json.dumps(plan,ensure_ascii=False),encoding='utf-8');return str(path)
        self.jobs.start('update-download',operation)
    def handoff(self):
        if not self.pending:return
        if self.jobs.workers:QTimer.singleShot(100,self.handoff);return
        path=Path(self.pending);plan=json.loads(path.read_text('utf-8'))
        try:
            if plan['kind']=='source':command=[sys.executable,'-B',str(path.parent/'handoff.py'),str(path)]
            else:
                system=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
                command=[str(system),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(path.parent/'installer.ps1'),'-Plan',str(path)]
            subprocess.Popen(command,cwd=path.parent,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError as exc:
            self.pending=None;self.text='Не удалось запустить установку: '+str(exc);self.changed.emit();return
        self.timer.stop();self.text='Ожидание завершения TaskTimer и установка…';self.changed.emit()
        self.host.force_quit=True;self.host.close()

def updates(host):
    service=getattr(host,'_v4_auto_updates',None)
    if service is None:service=AutoUpdates(host);host._v4_auto_updates=service
    return service
