"""All reference cloud actions in the current Data and Backup design."""
from PyQt6.QtWidgets import QFrame,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QCheckBox,QInputDialog,QMessageBox,QLineEdit
from visual_settings_v4.widgets import label
from .settings_jobs import settings_jobs
from .settings_live_access import read_test_settings,save_test_setting
from .cloud_account import connect_account,save_account
from .work_cloud import WorkCloudConfig,defaults,get_session,sessions


class WorkCloudActionsV4(QFrame):
    def __init__(self,host):
        super().__init__();self.host=host;self.jobs=settings_jobs(host);self.setObjectName('settingRow')
        col=QVBoxLayout(self);col.addWidget(label('TaskTimer Cloud','settingName'))
        self.provider=QComboBox();self.provider.addItem('Yandex','yandex');self.provider.addItem('Supabase','supabase')
        self.provider.setCurrentIndex(max(0,self.provider.findData(read_test_settings(host).get('tasktimer_cloud_provider','supabase'))));col.addWidget(self.provider)
        self.status=label('','tiny',True);col.addWidget(self.status);self.buttons=[]
        for actions in ((('Создать синхронизацию','create'),('Подключиться по коду','join')),(('Создать код восстановления','recovery'),('Восстановить доступ','recover')),(('Загрузить данные','upload'),('Скачать данные','restore'))):
            row=QHBoxLayout()
            for title,key in actions:
                button=QPushButton(title);button.setObjectName('quiet');button.clicked.connect(lambda checked=False,k=key:self.act(k));row.addWidget(button);self.buttons.append((button,key))
            col.addLayout(row)
        check=QPushButton('Проверить подключение');check.setObjectName('quiet');check.clicked.connect(lambda:self.act('status'));col.addWidget(check);self.buttons.append((check,'status'))
        self.auto=QCheckBox('Автоматически делать бэкап при выходе');self.auto.setChecked(read_test_settings(host).get('v4_cloud_backup_on_exit',False));col.addWidget(self.auto)
        self.auto.toggled.connect(self.toggle_auto)
        self.provider.currentIndexChanged.connect(self.change_provider);self.jobs.changed.connect(self.refresh);self.refresh()
    def toggle_auto(self,value):
        try:save_test_setting(self.host,'v4_cloud_backup_on_exit',value)
        except (OSError,ValueError,RuntimeError):
            self.auto.blockSignals(True);self.auto.setChecked(not value);self.auto.blockSignals(False)
            self.status.setText('Не удалось сохранить настройку автокопии.')
    def change_provider(self):
        try:save_test_setting(self.host,'tasktimer_cloud_provider',self.provider.currentData())
        except (OSError,ValueError,RuntimeError):self.status.setText('Не удалось сохранить провайдера.');return
        self.refresh()
    def _busy(self):
        return bool({'cloud_live','cloud_exit','backup','cloud_transfer','v4_auto_backup'} & self.jobs.workers.keys())
    def refresh(self):
        busy=self._busy();binding_readable=True
        self.provider.setEnabled(not busy);self.auto.setEnabled(not busy)
        try:session=get_session(self.host,self.provider.currentData());text='Привязка не найдена.' if session is None else 'Привязка найдена · '+session.config.account_label+'. Статус сервера проверяется по кнопке.'
        except Exception:
            session=None;binding_readable=False
            text='Не удалось прочитать сохранённую привязку. Создание и подключение по коду заблокированы; можно восстановить доступ.'
        for button,key in self.buttons:
            if key in ('create','join'):
                available=binding_readable and session is None
                button.setToolTip('У выбранного провайдера уже есть привязка' if session is not None else
                                  '' if binding_readable else 'Сначала нужно проверить или восстановить сохранённую привязку')
            else:available=key=='recover' or session is not None
            button.setEnabled(not busy and available)
        if 'cloud_live' in self.jobs.status:text+='\n'+str(self.jobs.results.get('cloud_live',self.jobs.status['cloud_live']))
        self.status.setText(text)
    def act(self,key):
        provider=self.provider.currentData();code=''
        if self._busy():return
        if key in ('create','join'):
            try:bound=get_session(self.host,provider)
            except Exception:
                self.status.setText('Не удалось прочитать сохранённую привязку. Повторное подключение заблокировано.')
                return
            if bound is not None:
                self.refresh()
                return
        if key in ('join','recover'):
            code,ok=QInputDialog.getText(self,'TaskTimer Cloud','Введи код:',QLineEdit.EchoMode.Password)
            if not ok or not code.strip():return
        if QMessageBox.question(self,'TaskTimer Cloud',{'create':'Создать новую синхронизацию и заменить локальную привязку?','join':'Подключить устройство по коду?','recover':'Восстановить доступ и заменить локальную привязку?','recovery':'Создать код восстановления доступа?','upload':'Загрузить рабочие данные в выбранное облако?','restore':'Скачать данные? После проверки они заменят текущие при перезапуске со страховочной копией.','status':'Проверить подключение к серверу?'}[key]+'\nПровайдер: '+provider,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        ws=getattr(self.host,'_v4_crystal_workspace',None)
        if ws and (ws.screens['home'].flush_notes() is False or ws.screens['notes'].flush_pending() is False):return
        def operation(worker):
            worker.check_cancel()
            if key in ('create','join','recover'):
                if key in ('create','join') and get_session(self.host,provider) is not None:
                    raise ValueError('У выбранного провайдера уже есть привязка; повторное подключение остановлено.')
                endpoint,bucket=defaults(provider)
                config=WorkCloudConfig(provider,endpoint,'TaskTimer PC','unbound-device-token',bucket_name=bucket)
                session,pairing=connect_account(self.host,config,key,code.strip())
                sessions(self.host)[provider]=session
                try:save_account(self.host,session.config);saved=''
                except Exception:saved=' Не удалось сохранить привязку на диске; она действует до закрытия приложения.'
                return 'Подключено.'+(' Код для другого устройства: '+pairing if pairing else '')+saved
            session=get_session(self.host,provider)
            if session is None:raise ValueError('Нет привязки')
            session.connect(approved=True)
            if key=='status':return 'Сервер подтвердил подключение устройства.'
            if key=='upload':return 'Сервер подтвердил копию '+str(session.upload(approved=True)['backup_id'])
            if key=='restore':session.stage_download(approved=True);return 'Копия проверена. Перезапусти TaskTimer для восстановления.'
            client=session.client_factory(session.config,self.host.db_file,self.host.settings_file)
            result=client.create_recovery_code('TaskTimer PC')
            if not result.get('recovery_code'):raise ValueError('Код не получен')
            return 'Сохрани код восстановления: '+str(result['recovery_code'])
        self.jobs.start('cloud_live',operation)
