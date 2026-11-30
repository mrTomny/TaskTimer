"""Explicit TEST account setup, recovery and snapshot operations."""
from PyQt6.QtWidgets import QFrame,QVBoxLayout,QHBoxLayout,QPushButton,QFileDialog,QMessageBox,QDialog
from visual_settings_v4.widgets import label
from .cloud_backup import TestCloudConfig,TestCloudSession
from .settings_jobs import settings_jobs
from .cloud_account import connect_account,save_account,load_account


class CloudBackupActionsV4(QFrame):
    def __init__(self,host):
        super().__init__();self.host=host;self.jobs=settings_jobs(host);self.setObjectName('settingRow')
        self._load_warning=''
        if getattr(host,'_v4_test_cloud_session',None) is None:
            try:
                config=load_account(host)
                if config:host._v4_test_cloud_session=TestCloudSession(host,config)
            except Exception:self._load_warning='Сохранённое подключение недоступно. Настрой его заново.'
        col=QVBoxLayout(self);col.addWidget(label('TaskTimer Cloud · TEST','settingName'))
        col.addWidget(label('Yandex / Supabase. Резервные снимки базы и настроек; подключение устройства не запускает передачу базы.','tiny',True))
        self.status=label('','tiny',True);col.addWidget(self.status)
        row=QHBoxLayout();self.connect_button=QPushButton('Подключить / настроить');self.import_button=QPushButton('Импорт JSON')
        for b in (self.connect_button,self.import_button):b.setObjectName('quiet');row.addWidget(b)
        col.addLayout(row);row=QHBoxLayout()
        self.upload_button=QPushButton('Загрузить копию');self.restore_button=QPushButton('Восстановить…');self.recovery_button=QPushButton('Код восстановления')
        for b in (self.upload_button,self.restore_button,self.recovery_button):b.setObjectName('quiet');row.addWidget(b)
        col.addLayout(row)
        self.connect_button.clicked.connect(self._connect);self.import_button.clicked.connect(self._import)
        self.upload_button.clicked.connect(lambda:self._operate('upload'));self.restore_button.clicked.connect(lambda:self._operate('restore'))
        self.recovery_button.clicked.connect(lambda:self._operate('recovery'))
        self.jobs.changed.connect(self._refresh);self._refresh()
    def _refresh(self):
        account=self.jobs.results.get('cloud_account')
        if account:self.host._v4_test_cloud_session=account['session']
        session=getattr(self.host,'_v4_test_cloud_session',None)
        busy=any(k in self.jobs.workers for k in ('cloud_account','cloud_transfer','backup','v4_auto_backup'))
        ready=session is not None and session.identity is not None
        self.connect_button.setEnabled(not busy);self.import_button.setEnabled(not busy)
        for b in (self.upload_button,self.restore_button,self.recovery_button):b.setEnabled(ready and not busy)
        text=self._load_warning or 'Аккаунт не подключён.'
        if session:
            text=session.config.provider+' · '+session.config.account_label+'\n'+session.config.endpoint+'\n'+('Подключение подтверждено.' if ready else 'Подключение сохранено. Проверь его кнопкой «Подключить / настроить».')
        for key in ('cloud_account','cloud_transfer'):
            if key in self.jobs.workers or (key in self.jobs.status and key not in self.jobs.results):text+='\n'+self.jobs.status[key]
        if account:
            if account.get('pairing_code'):text+='\nКод для другого устройства: '+account['pairing_code']
            if not account.get('saved'):text+='\nСохранить доступ не удалось; подключение действует в текущем сеансе.'
        result=self.jobs.results.get('cloud_transfer')
        if result:text+='\n'+str(result)
        self.status.setText(text)
    def _confirm(self,session,operation):
        actions={'connect':'Обратиться к серверу для подключения устройства','upload':'Записать резервную копию в облако','restore':'Скачать копию и назначить замену TEST-базы после перезапуска','recovery':'Создать код восстановления доступа'}
        return QMessageBox.warning(self,'Подтверждение TEST-облака',actions[operation]+'?\nПрофиль данных: '+('TEST' if self.host.is_test_mode else 'РАБОЧИЙ TaskTimer')+'\n\n'+session.config.account_label+'\n'+session.config.endpoint+'\n\nПодтверди, что это отдельное TEST-окружение.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
    def _connect(self):
        from .cloud_account_dialog import CloudAccountDialog
        current=getattr(self.host,'_v4_test_cloud_session',None)
        dialog=CloudAccountDialog(current.config if current else None,self)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        self._start_account(dialog.config,dialog.operation,dialog.connection_code)
    def _import(self):
        path,_=QFileDialog.getOpenFileName(self,'Импорт TEST-подключения','','JSON (*.json)')
        if not path:return
        try:config=TestCloudConfig.from_file(path)
        except Exception:QMessageBox.warning(self,'Подключение','Конфигурация не прошла проверку.');return
        self._start_account(config,'connect','')
    def _start_account(self,config,operation,code):
        session=TestCloudSession(self.host,config)
        if not self._confirm(session,'connect'):return
        self.jobs.results.pop('cloud_transfer',None);self.jobs.status.pop('cloud_transfer',None)
        host=self.host
        def work(worker):
            connected,pairing=connect_account(host,config,operation,code)
            saved=True
            try:save_account(host,connected.config)
            except Exception:saved=False
            return {'session':connected,'pairing_code':pairing,'saved':saved}
        self.jobs.start('cloud_account',work)
    def _operate(self,operation):
        session=getattr(self.host,'_v4_test_cloud_session',None)
        if session is None or session.identity is None:return
        for ws in getattr(self.host,'workspaces',[]):
            if hasattr(ws,'screens') and (ws.screens['home'].flush_notes() is False or ws.screens['notes'].flush_pending() is False):
                QMessageBox.warning(self,'Облачная операция','Сначала сохрани текущий текст.');return
        if not self._confirm(session,operation):return
        def work(worker):
            if operation=='upload':return 'Сервер подтвердил копию '+str(session.upload(approved=True)['backup_id'])
            if operation=='restore':
                session.stage_download(approved=True);return 'Копия проверена. Восстановление выполнится после полного перезапуска DEV; будет создана страховочная копия.'
            client=session.client_factory(session.config,self.host.db_file,self.host.settings_file)
            result=client.create_recovery_code('TaskTimer 4 DEV')
            code=result.get('recovery_code')
            if not code:raise ValueError('Recovery code not returned')
            return 'Сохрани код восстановления в надёжном месте: '+str(code)
        self.jobs.start('cloud_transfer',work)
