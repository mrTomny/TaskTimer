"""TOMNY LABS MiniPlayer V4 — compact, approved-design-aligned floating demos.

No TaskTimer services, database, credentials or cloud are loaded here.
Demo controls change only in-memory labels. Decorative hero imagery is extracted
from the approved 2026-11-08 concept board and is NOT a live timer rendering.
"""
from __future__ import annotations
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QColor, QPainter, QFont, QPen, QCursor, QAction
from PyQt6.QtWidgets import QWidget, QPushButton, QLineEdit, QMenu
from .demo_model import timer_demo, athena_demo
from .art_v2 import (AMETHYST, COPPER, WHITE, MUTED, pen, text, rounded,
                     glass_panel, hero, progress, equalizer, wave, athena_panel,
                     athena_portrait)


class FloatingMiniWindow(QWidget):
    """One shared window policy; each design draws its own independent surface."""
    window_kind = 'Мини-плеер'
    compact_size = (160,180)
    expanded_size = (440,174)
    design = 'crystal'

    def __init__(self, compact=False):
        super().__init__(None)
        self._compact=bool(compact)
        self._pinned=False
        self._demo_state='Пауза'
        self._drag_origin=None
        self._hovering=False
        self.header=self  # Frameless, whole window is the drag surface.
        self._controls=[]
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — ' + self.window_kind + ' · VISUAL DEMO')
        self.setFixedSize(*(self.compact_size if self._compact else self.expanded_size))
        self.setToolTip('VISUAL DEMO — не подключён к таймеру, базе или облаку')
        self._make_controls()
        self._relayout()

    def _button(self, name, caption, tooltip, callback, active=True):
        b=QPushButton(caption,self)
        b.setObjectName(name);b.setToolTip(tooltip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setEnabled(active)
        b.clicked.connect(callback)
        b.setStyleSheet('''
          QPushButton {font: 600 12px "Segoe UI";color:#F6EBFC;background:rgba(37,29,48,220);
             border:1px solid #806B85;border-radius:8px;padding:0;}
          QPushButton:hover {background:#5A3B6C;border-color:#D6A4FF;}
          QPushButton:pressed {background:#A55FC7;}
          QPushButton:disabled {color:#7B7184;background:#282431;border-color:#493E52;}
          QPushButton#play {color:#FFE0AA;border-color:#AA7447;background:#4B302A;}
          QPushButton#pause {color:#FFD5A3;border-color:#D99866;background:#6A3926;}
          QPushButton#athenaAction {color:#E6CEFF;border-color:#8D5BBD;background:#39214C;}
        ''')
        self._controls.append(b)
        return b

    def _make_controls(self):
        self.pin=self._button('pin','◇','Поверх всех окон',self.toggle_pin)
        self.toggle=self._button('mode','↗','Компактный / развёрнутый режим',self.toggle_mode)
        self.close_button=self._button('close','×','Закрыть окно',self.close)
        self.play=self._button('play','▶','Демо: запустить визуальное состояние',lambda:self.set_demo_state('В работе'))
        self.pause=self._button('pause','Ⅱ','Демо: поставить на паузу',lambda:self.set_demo_state('Пауза'))
        self.stop=self._button('stop','■','Демо: остановить',lambda:self.set_demo_state('Остановлен'))
        self.open_app=self._button('disabled','↗','Подключим после визуальной приёмки',lambda:None,False)

    def _relayout(self):
        w,h=self.width(),self.height()
        if self._compact:
            # Minimal chrome, controls stay available on hover or right click.
            for b in (self.pin,self.stop,self.pause,self.open_app):b.hide()
            self.play.setGeometry(w//2-15,h//2-15,30,30)
            self.play.show()
            self.toggle.setGeometry(w-30,h-31,23,23)
            self.close_button.setGeometry(w-30,7,23,23)
            self.pin.setGeometry(w-58,7,23,23)
            self.pin.setVisible(self._hovering)
            self.toggle.setVisible(self._hovering)
            self.close_button.setVisible(self._hovering)
            self.play.setStyleSheet('QPushButton { background:transparent; border:0; color:transparent; }')
        else:
            for b in (self.play,self.pause,self.stop,self.open_app,self.pin,self.toggle,self.close_button):b.show()
            self.play.setStyleSheet('')
            self.play.setStyleSheet('''QPushButton {font: 600 12px "Segoe UI";color:#FFE0AA;
              background:#4B302A;border:1px solid #AA7447;border-radius:8px;padding:0;}
              QPushButton:hover {background:#7B4C32;border-color:#FFBC83;}''')
            self.pin.setGeometry(w-87,18,23,23)
            self.toggle.setGeometry(w-61,18,23,23)
            self.close_button.setGeometry(w-35,18,23,23)
            self.play.setGeometry(174,h-49,27,27)
            self.pause.setGeometry(205,h-49,27,27)
            self.stop.setGeometry(236,h-49,27,27)
            self.open_app.setGeometry(w-47,h-49,28,27)
        self.toggle.setText('↗' if self._compact else '↙')
        self._refresh()

    def toggle_pin(self):
        self._pinned=not self._pinned
        old=self.pos()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,self._pinned)
        self.show();self.move(old)
        self.pin.setText('◆' if self._pinned else '◇')
        self.pin.setToolTip('Убрать закрепление' if self._pinned else 'Поверх всех окон')

    def toggle_mode(self):
        old=self.pos()
        self._compact=not self._compact
        self.setFixedSize(*(self.compact_size if self._compact else self.expanded_size))
        self._relayout()
        self.move(old)
        self.update()

    def set_demo_state(self,state):
        self._demo_state=state
        self._refresh()
        self.update()

    def _refresh(self):
        self.pause.setEnabled(self._demo_state=='В работе')
        self.play.setEnabled(self._demo_state!='В работе')
        self.stop.setEnabled(self._demo_state!='Остановлен')
        if self._compact:
            self.play.setText('Ⅱ' if self._demo_state=='В работе' else '▶')
            try:self.play.clicked.disconnect()
            except TypeError:pass
            self.play.clicked.connect(self._toggle_demo)
        else:
            self.play.setText('▶')
            try:self.play.clicked.disconnect()
            except TypeError:pass
            self.play.clicked.connect(lambda:self.set_demo_state('В работе'))
        if self._compact:
            self.play.setEnabled(True)

    def _toggle_demo(self):
        self.set_demo_state('Пауза' if self._demo_state=='В работе' else 'В работе')

    def enterEvent(self,event):
        self._hovering=True
        if self._compact:
            for b in (self.pin,self.toggle,self.close_button):b.show()
        super().enterEvent(event)

    def leaveEvent(self,event):
        self._hovering=False
        if self._compact:
            for b in (self.pin,self.toggle,self.close_button):b.hide()
        super().leaveEvent(event)

    def contextMenuEvent(self,event):
        menu=QMenu(self)
        a=menu.addAction('Развернуть' if self._compact else 'Свернуть');a.triggered.connect(self.toggle_mode)
        b=menu.addAction('Снять закрепление' if self._pinned else 'Поверх окон');b.triggered.connect(self.toggle_pin)
        menu.addSeparator();c=menu.addAction('Закрыть');c.triggered.connect(self.close)
        menu.exec(event.globalPos())

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self._drag_origin=event.globalPosition().toPoint()-self.frameGeometry().topLeft()
            event.accept()
        else:super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint()-self._drag_origin)
            event.accept()
        else:super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        self._drag_origin=None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:self.toggle_mode()
        else:super().mouseDoubleClickEvent(event)

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._compact:self.paint_compact(p)
        else:self.paint_expanded(p)
        p.end()

    def paint_compact(self,p):
        w,h=self.width(),self.height()
        # True transparent silhouettes, rather than rectangular windows.
        hero(p,self.design,3,1,w-7,h-6)
        # Art is sourced from approved demo concept. Time printed on concept is demo-only.
        text(p,9,h-28,w-18,15,'ДЕМО · '+self._demo_state,9,'#C6B4CE',QFont.Weight.Bold,
             Qt.AlignmentFlag.AlignCenter)

    def paint_expanded(self,p):
        w,h=self.width(),self.height();data=timer_demo()
        glass_panel(p,w,h,self.design)
        if self.design=='crystal':
            hero(p,self.design,10,5,145,h-10)
            accent='#D68FFF'
        elif self.design=='vinyl':
            hero(p,self.design,15,8,148,h-15)
            accent='#F3A15C'
        else:
            hero(p,self.design,13,7,151,h-15)
            accent='#F0A361'
        text(p,174,22,w-276,19,data.title,13,WHITE,QFont.Weight.DemiBold)
        text(p,174,47,190,31,data.remaining,25,accent,QFont.Weight.Bold)
        text(p,174,81,153,17,'до окончания',10,MUTED)
        text(p,w-132,50,97,14,'Затрачено '+data.spent,10,MUTED)
        text(p,w-132,66,97,14,'Срок '+data.deadline,10,MUTED)
        if self.design=='vinyl':equalizer(p,178,100,w-215,19)
        else:progress(p,174,106,w-218,accent)
        text(p,w-40,100,32,14,str(data.progress)+'%',10,WHITE,QFont.Weight.Bold)
        text(p,270,h-48,125,25,'ДЕМО · '+self._demo_state,10,MUTED)
        text(p,173,h-19,w-194,12,'Время не отсчитывается',9,'#9D91AD')


class CrystalMiniPlayerWindow(FloatingMiniWindow):
    window_kind='Кристалл'
    design='crystal'
    compact_size=(166,198)
    expanded_size=(443,166)


class VinylMiniPlayerWindow(FloatingMiniWindow):
    window_kind='Винил'
    design='vinyl'
    compact_size=(165,184)
    expanded_size=(449,169)


class ChronographMiniPlayerWindow(FloatingMiniWindow):
    window_kind='Хронограф'
    design='chronograph'
    compact_size=(169,183)
    expanded_size=(460,171)


class AthenaMiniWindow(FloatingMiniWindow):
    window_kind='Мини-плеер Хроны'
    design='athena'
    compact_size=(282,78)
    expanded_size=(452,265)

    def __init__(self,compact=False):
        self._demo_answer='На сегодня 8 задач · выполнено 3 · срочных 2'
        super().__init__(compact)
        for b in (self.play,self.pause,self.stop,self.open_app):b.hide()
        self.quick=self._button('athenaAction','Задачи на сегодня','Локальный демонстрационный ответ',self._show_tasks)
        self.quick2=self._button('athenaAction','Диалог','Демонстрация диалога',self._show_dialog)
        self.prompt=QLineEdit(self)
        self.prompt.setPlaceholderText('Спросите Хрону...')
        self.prompt.setToolTip('Только демонстрация — запрос не отправляется в модель')
        self.prompt.setStyleSheet('''QLineEdit{background:#21162F;color:#F8E7FF;
            border:1px solid #8957AE;border-radius:9px;padding:2px 9px;
            font: 11px "Segoe UI";}''')
        self.prompt.returnPressed.connect(self._show_prompt)
        self._relayout()

    def _relayout(self):
        super()._relayout()
        for b in (self.play,self.pause,self.stop,self.open_app):b.hide()
        if not hasattr(self,'prompt'):return
        if self._compact:
            self.quick.hide();self.quick2.hide();self.prompt.hide()
            self.close_button.setGeometry(self.width()-28,3,20,20)
            self.pin.setGeometry(self.width()-51,3,20,20)
            self.toggle.setGeometry(self.width()-74,3,20,20)
        else:
            w,h=self.width(),self.height()
            self.quick.setGeometry(152,166,126,26)
            self.quick2.setGeometry(282,166,75,26)
            self.prompt.setGeometry(152,204,w-170,34)
            self.quick.show();self.quick2.show();self.prompt.show()
            self.pin.setGeometry(w-85,15,22,22)
            self.toggle.setGeometry(w-60,15,22,22)
            self.close_button.setGeometry(w-35,15,22,22)

    def _show_tasks(self):
        self._demo_answer='На сегодня 8 задач · выполнено 3 · срочных 2'
        self.update()

    def _show_dialog(self):
        self._demo_answer='Демо-диалог: модель не подключена'
        self.update()

    def _show_prompt(self):
        if self.prompt.text().strip():
            self._demo_answer='Демо-ответ: 8 задач, ближайший срок 15:00'
            self.update()

    def paint_compact(self,p):
        w,h=self.width(),self.height()
        athena_panel(p,w,h)
        athena_portrait(p,(14,12,54,54))
        text(p,80,13,111,22,'Хрона',15,'#F8EAFF',QFont.Weight.Bold)
        text(p,80,38,128,18,'● Готова · ДЕМО',10,'#C29EEB')
        wave(p,194,45,47,14)
        text(p,246,35,28,26,'✦',19,'#DB9DFF',QFont.Weight.Bold)

    def paint_expanded(self,p):
        w,h=self.width(),self.height()
        athena_panel(p,w,h)
        athena_portrait(p,(16,44,122,172))
        text(p,152,20,178,25,'Хрона',18,'#F8EAFF',QFont.Weight.Bold)
        text(p,152,43,231,18,'● Локальная · визуальный режим',10,'#C9AADF')
        wave(p,248,22,51,15)
        rounded(p,(150,72,w-169,82),'#261A38','#69467E',9)
        text(p,163,80,173,18,'Сегодня: 8 задач',13,'#E6D3FC',QFont.Weight.Bold)
        text(p,163,104,180,14,'Выполнено: 3   ·   Срочных: 2',10,'#E0C3FF')
        text(p,163,127,196,14,'Ближайший срок: 15:00',10,'#BFA5DD')
        text(p,20,h-41,w-41,15,self._demo_answer,10,'#D6B6F0')
        text(p,24,h-20,195,13,'VISUAL DEMO · без подключения ИИ',9,'#AA8CBF')


def create_all_windows(compact:bool=False):
    return [CrystalMiniPlayerWindow(compact),VinylMiniPlayerWindow(compact),
            ChronographMiniPlayerWindow(compact),AthenaMiniWindow(compact)]
