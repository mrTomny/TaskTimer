"""Nonmodal Athena delivery; shares history with the unchanged-size mini-player."""
from __future__ import annotations

from datetime import datetime
import sqlite3
import time

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtWidgets import QApplication,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton

from tabs.events import events
from tabs.logger import log
from tabs.time_service import now
from tabs.utils import NotificationService
from .athena_reminders import ReminderEngine,ReminderCommands,quiet_time
from .settings_live_access import read_test_settings


class AthenaReminderPopup(QFrame):
    def __init__(self,delivery,rows,text):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.delivery=delivery;self.ids=[r['id'] for r in rows]
        self.setObjectName('athenaReminder');self.setWindowTitle('Хрона · Напоминание')
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet('''QFrame#athenaReminder{background:#20172F;border:1px solid #A37AC4;border-radius:12px;}
            QLabel{color:#EEE2FA;background:transparent;border:0;font:10pt 'Segoe UI';}
            QPushButton{background:#51366B;color:#F6E7FF;border:1px solid #9063AF;border-radius:6px;padding:6px;}
            QPushButton:hover{background:#714990;}''')
        col=QVBoxLayout(self);col.setContentsMargins(14,12,14,12)
        title=QHBoxLayout();heading=QLabel('✦ Хрона · Напоминание');title.addWidget(heading,1)
        close=QPushButton('×');close.setAccessibleName('Скрыть окно напоминания');close.setFixedWidth(28)
        close.clicked.connect(self.close);title.addWidget(close);col.addLayout(title)
        label=QLabel(text);label.setTextFormat(Qt.TextFormat.PlainText);label.setWordWrap(True);col.addWidget(label)
        note=QLabel('Давай проверим задачу. Срок и статус я не меняла.');note.setWordWrap(True);col.addWidget(note)
        actions=QHBoxLayout()
        for title,callback in (('Открыть',delivery.open_dialogue),('Через 15 мин',lambda:delivery.act(self.ids,'snooze')),
                               ('Принято',lambda:delivery.act(self.ids,'dismiss'))):
            button=QPushButton(title);button.clicked.connect(callback);actions.addWidget(button)
        col.addLayout(actions)
        screen=QApplication.primaryScreen();area=screen.availableGeometry()
        self.setFixedWidth(min(410,area.width()-24));self.adjustSize()
        self.move(area.right()-self.width()-12,area.bottom()-self.height()-12)
        self.sound_owner=object()
        self._close_timer=QTimer(self);self._close_timer.setSingleShot(True)
        self._close_timer.timeout.connect(self.close);self._close_timer.start(45_000)

    def closeEvent(self,event):
        super().closeEvent(event)
        if event.isAccepted():
            self._close_timer.stop()
            self.delivery.popup_closed(self)


class AthenaReminderDelivery(QObject):
    def __init__(self,host):
        super().__init__(host)
        self.host=host;self.engine=ReminderEngine(host.controller.db_manager)
        self.bridge=host._v4_athena_shared_conversation
        self.commands=ReminderCommands(self.bridge,self.engine,on_action=self.reminder_acted)
        self.popup=None;self.last_error='';self._next_scan=0;self._stopped=False
        events.timer_tick.connect(self.tick)
        app=QApplication.instance()
        if app is not None:app.aboutToQuit.connect(self.shutdown)

    def shutdown(self):
        self._stopped=True
        try:events.timer_tick.disconnect(self.tick)
        except (RuntimeError,TypeError):pass  # Qt may have disconnected a destroyed receiver.
        self.close_popup()

    def close_popup(self):
        if self.popup is not None:self.popup.close()

    def popup_closed(self,popup):
        # The close event covers X, timeout, actions, replacement and shutdown.
        # A delayed close from an old popup cannot silence a newer alert.
        NotificationService.stop_owned_sound(popup.sound_owner)
        if self.popup is popup:self.popup=None
        popup.deleteLater()

    def reminder_acted(self,ids):
        if self.popup is not None and set(ids).intersection(self.popup.ids):
            self.close_popup()

    def tick(self):
        if self._stopped or time.monotonic()<self._next_scan:return
        self._next_scan=time.monotonic()+30
        try:
            values=read_test_settings(self.host);current=now(self.host.tz_offset)
            if self.popup is not None:
                live={r['id'] for r in self.engine.outstanding(self.host.tz_offset,current) if r['state']=='notified'}
                if (not set(self.popup.ids)<=live or quiet_time(current,values)
                        or not values['athena_reminders_enabled']):self.close_popup()
            if self.bridge.busy or QApplication.activeModalWidget() is not None:return
            rows=self.engine.scan(current,self.host.tz_offset,values)
            if rows:self.deliver(rows,current)
            self.last_error=''
        except (sqlite3.Error,OSError,ValueError,RuntimeError) as exc:
            self.last_error='Напоминания Хроны: '+str(exc)
            log.error('Athena reminder delivery failed: %s',type(exc).__name__)
            self.bridge.last_error=self.last_error;self.bridge.busy_changed.emit()

    def deliver(self,rows,current):
        text=self.engine.describe(rows,self.host.tz_offset)
        message=(f'Я проверила сроки задач · {current:%d.%m.%Y %H:%M}.\n\n'+text+'\n\nОткрой «Напоминания Хроны»: можно отложить сигнал или отметить его принятым. '
                 'Статусы и сроки я сама не меняю.')
        # History is durable before marking delivery; a crash cannot silently lose the reminder.
        if not any(item['role']=='athena' and item['text']==message for item in self.bridge.store.read()):
            self.bridge._append('athena',message)
        self.engine.notified(rows,current)
        self.bridge.history_changed.emit()  # Refresh action buttons after persistent state changed.
        self.close_popup()
        compact=self.engine.describe(rows[:2],self.host.tz_offset)
        if len(rows)>2:compact+=f'\n\nЕщё {len(rows)-2} — в общем диалоге.'
        self.popup=AthenaReminderPopup(self,rows,compact);self.popup.show()
        # Muted reminders remain visual. Voice is optional: the legacy voice
        # module has no SpeakerThread API, so this path uses a system signal.
        from .resources import get_resource_path
        sound=getattr(self.host,'sound_type','system')
        if getattr(self.host,'volume_level',100)>0:
            NotificationService.play_sound('system' if sound=='athena_voice' else sound,getattr(self.host,'sound_path',''),loop=False,
                                           base_path=get_resource_path(''),volume=getattr(self.host,'volume_level',100),
                                           owner=self.popup.sound_owner)

    def act(self,ids,action):
        try:
            self.engine.act(ids,action,now(self.host.tz_offset))
            self.reminder_acted(ids);self.bridge.history_changed.emit()
        except (sqlite3.Error,OSError,ValueError) as exc:
            self.last_error='Не удалось сохранить решение по напоминанию: '+str(exc)
            self.bridge.last_error=self.last_error;self.bridge.busy_changed.emit()

    def open_dialogue(self):
        workspace=self.host._v4_crystal_workspace
        if workspace.open_route('athena') is False:return
        self.host.showNormal();self.host.raise_();self.host.activateWindow()
        self.close_popup()
