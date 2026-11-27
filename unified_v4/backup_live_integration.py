"""Verified full TEST profile backups, with legacy snapshot restore compatibility."""
from PyQt6.QtWidgets import QFrame,QHBoxLayout,QVBoxLayout,QPushButton,QInputDialog,QMessageBox
from visual_settings_v4.widgets import label as _label
from .profile_mode import working,ui_text

def label(text,*args,**kwargs):return _label(ui_text(text.replace('TEST: ' , 'Профиль: ') if working() else text),*args,**kwargs)
from . import full_backup
from .backup_live_access import list_test_backups,stage_test_restore
from .settings_jobs import settings_jobs

class BackupActionsV4(QFrame):
    def __init__(self,host):
        super().__init__();self._host=host;self.jobs=settings_jobs(host);self.setObjectName('settingRow')
        col=QVBoxLayout(self);col.addWidget(label('Полная локальная копия','settingName'))
        col.addWidget(label('TEST: задачи, журнал Undo, заметки, чек-листы, настройки, переписка Хроны и скриншоты. Модели, логи и ключ подключения устройства исключены.','tiny',True))
        row=QHBoxLayout();self.create_button=QPushButton('Создать копию');self.restore_button=QPushButton('Восстановить…')
        for b in (self.create_button,self.restore_button):b.setObjectName('quiet');row.addWidget(b)
        col.addLayout(row);self.status=label('Восстановление после перезапуска; текущие данные сохраняются перед заменой.','tiny',True);col.addWidget(self.status)
        self.create_button.clicked.connect(self._create);self.restore_button.clicked.connect(self._choose_restore)
        self.jobs.changed.connect(self.refresh);self.refresh()
    def refresh(self):
        busy=bool({'backup','v4_auto_backup','cloud_transfer','cloud_live','cloud_exit'} & self.jobs.workers.keys())
        self.create_button.setEnabled(not busy);self.restore_button.setEnabled(not busy)
        if 'backup' in self.jobs.status:self.status.setText(str(self.jobs.results.get('backup',self.jobs.status['backup'])))
    def flush(self):
        ws=getattr(self._host,'_v4_crystal_workspace',None)
        return ws is None or (ws.screens['home'].flush_notes() is not False and ws.screens['notes'].flush_pending() is not False)
    def _create(self):
        if not self.flush():return
        self.jobs.start('backup',lambda worker:'Создана и проверена полная копия: '+full_backup.create(self._host))
    def _choose_restore(self):
        try:available=full_backup.list_backups(self._host)+list_test_backups(self._host)
        except (OSError,ValueError,RuntimeError) as exc:
            QMessageBox.warning(self,'Резервные копии',str(exc));return
        if not available:QMessageBox.information(self,'Резервные копии','Сначала создай копию.');return
        name,ok=QInputDialog.getItem(self,'Восстановление профиля','FULL — полный профиль; V4 — прежняя копия задач и настроек:',available,0,False)
        if not ok or not name:return
        answer=QMessageBox.warning(self,'Подтвердить восстановление профиля','При следующем запуске данные выбранного профиля будут восстановлены из '+name+'. Перед заменой сохранится защитная копия. Продолжить?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer!=QMessageBox.StandardButton.Yes or not self.flush():return
        def operation(worker):
            (full_backup.stage if name.startswith('FULL-') else stage_test_restore)(self._host,name)
            return 'Копия проверена. Перезапусти TaskTimer DEV для восстановления.'
        self.jobs.start('backup',operation)
