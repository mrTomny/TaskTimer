"""Scheduled verified database/settings snapshots with owned-file retention."""
import json
import time
import os,tempfile
from pathlib import Path
from PyQt6.QtCore import QObject,QTimer,QCoreApplication
from .backup_live_access import create_test_backup,_profile_for_host,_folder,_validate_snapshot,BACKUP_RE,_write_json
from .settings_live_access import read_test_settings
from . import full_backup
from .settings_jobs import settings_jobs


class AutoBackupStatus:
    """Factory keeps the scheduler independent of the settings page lifecycle."""
    @staticmethod
    def widget(host):
        from PyQt6.QtWidgets import QLabel
        from datetime import datetime
        class Status(QLabel):
            def __init__(self):
                super().__init__();self.setWordWrap(True);settings_jobs(host).changed.connect(self.refresh);self.refresh()
            def refresh(self):
                try:
                    index=backup_index(host)
                    last=datetime.fromtimestamp(index['last']).strftime('%d.%m.%Y %H:%M') if index['last'] else 'ещё не создана'
                    jobs=settings_jobs(host);text='Последняя автоматическая копия: '+last+'. Сохранено: '+str(len(index['names']))+'.'
                    if 'v4_auto_backup' in jobs.status:text+='\n'+str(jobs.results.get('v4_auto_backup',jobs.status['v4_auto_backup']))
                    self.setText(text)
                except (ValueError,OSError,RuntimeError):self.setText('Сведения об автоматических копиях недоступны.')
        return Status()


def backup_index(host):
    profile=_profile_for_host(host);path=profile/'v4-auto-backups.json'
    if path.is_symlink():raise OSError('Linked backup index refused')
    if not path.exists():return {'last':0,'names':[]}
    if path.stat().st_size>65536:raise ValueError('Automatic backup index too large')
    value=json.loads(path.read_text('utf-8'))
    if not isinstance(value,dict) or type(value.get('last')) not in (int,float) or not isinstance(value.get('names'),list):raise ValueError('Invalid automatic backup index')
    if any(not isinstance(n,str) or not (BACKUP_RE.fullmatch(n) or (full_backup.FULL_RE.fullmatch(n) and n.startswith('FULL-'+full_backup.base.profile_kind()+'-'))) for n in value['names']):raise ValueError('Invalid automatic backup name')
    return value


def write_index(profile,value):
    path=profile/'v4-auto-backups.json'
    if path.is_symlink():raise OSError('Linked backup index refused')
    fd,tmp=tempfile.mkstemp(prefix='.auto-index-',dir=profile)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(value,stream);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def automatic_snapshot(host,keep,clock=time.time):
    if type(keep) is not int or not 3<=keep<=60:raise ValueError('Invalid retention count')
    profile=_profile_for_host(host);index=backup_index(host)
    name=full_backup.create(host)
    full_backup.validate(full_backup.folder(profile)/name)
    names=list(dict.fromkeys(index['names']+[name]))
    # Persist ownership before pruning; manual/safety snapshots never enter this index.
    write_index(profile,{'last':clock(),'names':names})
    while len(names)>keep:
        oldest=names[0];folder=full_backup.folder(profile) if oldest.startswith('FULL-') else _folder(profile);target=folder/oldest
        if target.exists():
            if oldest.startswith('FULL-'):
                meta=full_backup.validate(target)
                expected=set(meta['files'])|{'manifest.json'}
                actual={p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file() or p.is_symlink()}
                if actual!=expected or any(p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()) for p in target.rglob('*')):raise OSError('Snapshot contains foreign files; retention stopped')
            else:
                _validate_snapshot(target)
                if {p.name for p in target.iterdir()}!={'tasks_test.db','settings_test.json','manifest.json'}:raise OSError('Snapshot contains foreign files; retention stopped')
            # Only the exact verified snapshot directory owned by this scheduler.
            import shutil
            if target.is_symlink() or target.resolve().parent!=folder.resolve():raise OSError('Redirected automatic backup')
            shutil.rmtree(target)
        names.pop(0)
        write_index(profile,{'last':clock(),'names':names})
    return 'Автоматическая копия создана: '+name


class AutomaticBackup(QObject):
    def __init__(self,host):
        super().__init__(host);self.host=host;self.jobs=settings_jobs(host)
        self.timer=QTimer(self);self.timer.setInterval(60000);self.timer.timeout.connect(self.check);self.timer.start()
        self.initial=QTimer(self);self.initial.setSingleShot(True);self.initial.setInterval(2000);self.initial.timeout.connect(self.check);self.initial.start()
        QCoreApplication.instance().aboutToQuit.connect(self.shutdown)
    def shutdown(self):self.timer.stop();self.initial.stop()
    def check(self):
        if {'backup','v4_auto_backup','cloud_transfer','cloud_live','cloud_exit'} & self.jobs.workers.keys():return
        try:
            settings=read_test_settings(self.host)
            from .settings_live_access import _validated_setting
            for key in ('v4_auto_backup','backup_interval_hours','backup_retention_count'):_validated_setting(key,settings[key])
            if not settings.get('v4_auto_backup',True):return
            index=backup_index(self.host)
            elapsed=time.time()-index['last']
            if 0<=elapsed<settings.get('backup_interval_hours',24)*3600:return
            ws=getattr(self.host,'_v4_crystal_workspace',None)
            if ws is not None and (ws.screens['home'].flush_notes() is False or ws.screens['notes'].flush_pending() is False):return
            keep=settings.get('backup_retention_count',14)
            self.jobs.start('v4_auto_backup',lambda worker:automatic_snapshot(self.host,keep))
        except (OSError,ValueError,RuntimeError):
            self.jobs.status['v4_auto_backup']='Автокопирование не выполнено. Проверь настройки и доступность каталога копий.'
            self.jobs.changed.emit()
