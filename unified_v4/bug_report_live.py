"""Reviewable local bug report: actual basic runtime info, no sending/log upload."""
from __future__ import annotations
import platform
from pathlib import Path
import os
import tempfile
from PyQt6.QtCore import Qt,QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QLabel,QPushButton,QFileDialog,QMessageBox
from visual_bugreport_v4.window import BugReportVisualPreview,LocalReportPreview
from visual_bugreport_v4.demo_data import DemoSystemInfo,format_issue


def safe_system_info():
    from .profile_mode import ui_text
    return DemoSystemInfo(ui_text('TaskTimer 4.0 DEV · TEST'),platform.system()+' '+platform.release(),platform.machine())


class LiveReportPreview(LocalReportPreview):
    def __init__(self,text,parent):
        super().__init__(text,parent)
        from .profile_mode import ui_text
        from visual_v4_chrome.close_button import V4ChromeCloseButton
        for label in self.findChildren(QLabel):
            if label.objectName()=='demoBadge':label.setText(ui_text('TEST MODE'))
        for button in self.findChildren(V4ChromeCloseButton):button.setToolTip('Закрыть отчёт')
        footer=self.body.itemAt(self.body.count()-1).layout()
        button=QPushButton('Сохранить .md');button.setObjectName('primary')
        button.clicked.connect(self.save_local);footer.insertWidget(max(0,footer.count()-1),button)
        issue=QPushButton('Черновик на GitHub');issue.setObjectName('quiet');issue.clicked.connect(self.open_issue)
        footer.insertWidget(max(0,footer.count()-1),issue)

    def open_issue(self):
        if QMessageBox.question(self,'Отчёт об ошибке','Открыть текст отчёта в форме GitHub? Проверь, что описание не содержит личных данных или ключей. Публикацию ты подтвердишь отдельно на GitHub.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        from urllib.parse import urlencode
        text=self.report.toPlainText()
        if len(text)>6000:
            QMessageBox.warning(self,'Отчёт','Для ссылки GitHub отчёт слишком длинный. Сохрани его в файл и приложи вручную.');return
        QDesktopServices.openUrl(QUrl('https://github.com/mrTomny/TaskTimer/issues/new?'+urlencode({'title':'TaskTimer 4.0 DEV: ошибка','body':text})))

    def save_local(self):
        name,_=QFileDialog.getSaveFileName(self,'Сохранить локальный отчёт','TaskTimer_bug_report.md','Markdown (*.md)')
        if not name:return
        target=Path(name)
        if not target.suffix:target=target.with_suffix('.md')
        if target.suffix.lower()!='.md':
            QMessageBox.warning(self,'Отчёт','Выбери расширение .md');return
        fd,tmp=tempfile.mkstemp(prefix='.tt4-bug-',dir=target.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:
                stream.write(self.report.toPlainText());stream.flush();os.fsync(stream.fileno())
            os.replace(tmp,target)
        except OSError as exc:QMessageBox.warning(self,'Отчёт',str(exc))
        finally:
            if os.path.exists(tmp):os.unlink(tmp)


class LiveBugReport(BugReportVisualPreview):
    def __init__(self,parent):
        super().__init__()
        self.setParent(parent,Qt.WindowType.Dialog|Qt.WindowType.FramelessWindowHint)
        self.system=safe_system_info()
        self.desc_input.clear()
        self.prepare_button.setText('Подготовить отчёт')
        from visual_v4_chrome.close_button import V4ChromeCloseButton
        for button in self.findChildren(V4ChromeCloseButton):button.setToolTip('Закрыть сообщение об ошибке')
        for button in self.findChildren(QPushButton):
            if button.text()=='Пример':button.hide()
        for label,value in zip(self.findChildren(QLabel,'sysValue'),(self.system.app_version,self.system.platform,self.system.architecture)):
            label.setText(value)
        for label in self.findChildren(QLabel):
            if label.objectName()=='demoBadge':
                from .profile_mode import ui_text
                label.setText(ui_text('TEST MODE'))
            elif label.objectName()=='safety':label.setText('Только версия программы, ОС и архитектура. Задачи, настройки, токены и логи не включаются.')
            elif label.objectName()=='hint':label.setText('● Локальный отчёт · отправка и буфер обмена не используются')
            elif 'локальный визуальный прототип' in label.text():label.setText('Описание проблемы и базовая техническая информация')

    def show_preview(self):
        description=self.desc_input.toPlainText().strip()
        if description:
            self.preview=LiveReportPreview(format_issue(description,self.system),self)
            self.preview.exec()
