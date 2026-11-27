"""Verify and inspect the selected local Athena model explicitly."""
import hashlib
from pathlib import Path
from PyQt6.QtWidgets import QFrame,QVBoxLayout,QHBoxLayout,QPushButton
from visual_settings_v4.widgets import label
from .settings_jobs import settings_jobs
from .settings_live_access import read_test_settings,check_test_settings_access,SettingsAccessError


def verify_model(path,expected,worker):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block:=stream.read(4*1024*1024):worker.check_cancel();digest.update(block)
    if digest.hexdigest()!=expected:raise ValueError('Model checksum mismatch')
    return 'Модель проверена по SHA-256.'


class ModelSetupV4(QFrame):
    def __init__(self,host):
        super().__init__();self.host=host;check_test_settings_access(host)
        self.jobs=settings_jobs(host);self.setObjectName('settingRow')
        col=QVBoxLayout(self);col.addWidget(label('Локальная модель Хроны','settingName'))
        self.status=label('','tiny',True);col.addWidget(self.status)
        row=QHBoxLayout();self.verify=QPushButton('Проверить файл');self.cancel=QPushButton('Отменить')
        for button in (self.verify,self.cancel):button.setObjectName('quiet');row.addWidget(button)
        col.addLayout(row);self.verify.clicked.connect(self.check)
        self.cancel.clicked.connect(lambda:self.jobs.cancel('model'))
        self.jobs.changed.connect(self.refresh);self.refresh()
    def refresh(self):
        from tabs.services import ModelDownloadService
        from AI.core.local_classifier import LlamaServerManager
        try:self.profile=read_test_settings(self.host).get('athena_local_profile','full')
        except (SettingsAccessError,OSError,ValueError):
            self.status.setText('Настройки недоступны. Повтори чтение настроек.')
            self.verify.setEnabled(False);self.cancel.hide();return
        service=ModelDownloadService(self.host.app_dir);found=service.is_model_installed(self.profile)
        try:LlamaServerManager._find_executable();server='llama-server найден.'
        except FileNotFoundError:server='Не найден runtime/llama-server.exe.'
        text=('Файл модели найден. Для проверки целостности нажми «Проверить файл».' if found else 'Модели пока нет. Хрона предложит скачать её в диалоге.')+' '+server
        if 'model' in self.jobs.status:text+='\n'+str(self.jobs.results.get('model',self.jobs.status['model']))
        self.status.setText(text);busy='model' in self.jobs.workers
        self.verify.setEnabled(not busy and found);self.cancel.setVisible(busy)
    def check(self):
        from tabs.services import ModelDownloadService
        service=ModelDownloadService(self.host.app_dir);profile=self.profile
        self.jobs.start('model',lambda worker:verify_model(service.get_model_path(profile),service.MODELS[profile]['sha256'],worker))
