"""Settings view of the shared background V4 updater."""
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QFrame,QVBoxLayout,QHBoxLayout,QPushButton
from visual_settings_v4.widgets import label
from .auto_updates import updates
from .update_core import select_release

class ReleaseSettingsV4(QFrame):
    def __init__(self,host):
        super().__init__();self.host=host;self.service=updates(host);self.setObjectName('settingRow')
        col=QVBoxLayout(self);col.addWidget(label('Обновления TaskTimer','settingName'))
        self.status=label('','tiny',True);col.addWidget(self.status)
        self.last_status=label('','tiny',True);col.addWidget(self.last_status)
        row=QHBoxLayout();self.check_button=QPushButton('Проверить обновления')
        self.install_button=QPushButton('Установить обновление');self.open_button=QPushButton('Открыть выпуск')
        for button in (self.check_button,self.install_button,self.open_button):button.setObjectName('quiet');row.addWidget(button)
        col.addLayout(row)
        self.cancel_button=QPushButton('Отменить загрузку');self.cancel_button.setObjectName('quiet');col.addWidget(self.cancel_button)
        self.check_button.clicked.connect(lambda:self.service.check(True));self.install_button.clicked.connect(self.service.offer)
        self.open_button.clicked.connect(self.open_release)
        self.cancel_button.clicked.connect(lambda:self.service.jobs.cancel('update-download'))
        self.service.changed.connect(self.refresh);self.refresh()
    def check(self):self.service.check(True)
    def refresh(self):
        s=self.service;busy=bool(s.pending) or any(k in s.jobs.workers for k in ('updates','update-download'))
        self.status.setText(s.text);self.check_button.setEnabled(not busy)
        self.last_status.setText(s.last_result);self.last_status.setVisible(bool(s.last_result))
        self.install_button.setEnabled(not busy and not self.host.is_test_mode and bool(s.release.get('asset')))
        self.open_button.setEnabled(bool(s.release.get('url')))
        self.cancel_button.setVisible('update-download' in s.jobs.workers)
    def open_release(self):
        url=self.service.release.get('url')
        if url:QDesktopServices.openUrl(QUrl(url))
