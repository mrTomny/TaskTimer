from PyQt6.QtWidgets import QDialog,QFormLayout,QLineEdit,QComboBox,QHBoxLayout,QCheckBox
from .modals import setup_modal,action,label
from .cloud_backup import TestCloudConfig


class CloudAccountDialog(QDialog):
    def __init__(self,config=None,parent=None):
        super().__init__(parent);body=setup_modal(self,'Подключение TEST-облака','link',560,540)
        body.addWidget(label('Выбери отдельное тестовое окружение. Подключение не отправляет и не заменяет базу.','v4Hint'))
        form=QFormLayout();self.provider=QComboBox();self.provider.addItems(['Supabase','Yandex'])
        self.mode=QComboBox()
        for text,key in [('Проверить device token','connect'),('Создать подключение','create'),('Подключиться по коду','join'),('Восстановить доступ','recover')]:self.mode.addItem(text,key)
        self.endpoint=QLineEdit(config.endpoint if config else '');self.endpoint.setPlaceholderText('https://...')
        self.account=QLineEdit(config.account_label if config else '')
        self.bucket=QLineEdit(config.bucket_name if config else '')
        self.token=QLineEdit(config.device_token if config else '');self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.code=QLineEdit();self.code.setEchoMode(QLineEdit.EchoMode.Password)
        if config:self.provider.setCurrentIndex(0 if config.provider=='supabase' else 1)
        for title,widget in [('Провайдер',self.provider),('Действие',self.mode),('HTTPS-адрес сервера',self.endpoint),('Название аккаунта',self.account),('TEST-бакет Yandex',self.bucket),('Device token',self.token),('Код сопряжения / восстановления',self.code)]:form.addRow(title,widget)
        body.addLayout(form)
        self.test_confirm=QCheckBox('Подтверждаю: это отдельное TEST-окружение');body.addWidget(self.test_confirm)
        self.error=label('','v4Hint');self.error.setWordWrap(True);body.addWidget(self.error)
        row=QHBoxLayout();row.addWidget(action('Отмена',self.reject));row.addWidget(action('Продолжить',self.validate,'v4Primary'));body.addLayout(row)
        self.mode.currentIndexChanged.connect(self.refresh);self.provider.currentIndexChanged.connect(self.refresh);self.refresh()
    def refresh(self):
        mode=self.mode.currentData();self.token.setEnabled(mode=='connect');self.code.setEnabled(mode in ('join','recover'));self.bucket.setEnabled(self.provider.currentIndex()==1)
    def validate(self):
        try:
            if not self.test_confirm.isChecked():raise ValueError('Подтверди TEST-окружение')
            mode=self.mode.currentData()
            if mode in ('join','recover') and not self.code.text().strip():raise ValueError('Введи код')
            self.config=TestCloudConfig('supabase' if self.provider.currentIndex()==0 else 'yandex',self.endpoint.text().strip(),self.account.text().strip(),self.token.text().strip() if mode=='connect' else 'unbound-device-token',bucket_name=self.bucket.text().strip() if self.provider.currentIndex()==1 else '')
            self.operation=mode;self.connection_code=self.code.text().strip();self.accept()
        except ValueError as exc:self.error.setText(str(exc))
        except Exception:self.error.setText('Проверь адрес, название аккаунта, TEST-бакет и токен.')
