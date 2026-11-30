"""Standalone V4 Athena history window. No persistence, service imports or API access."""
from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtGui import QPixmap, QIcon
from PyQt6.QtWidgets import (
    QDialog, QWidget, QFrame, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QScrollArea, QButtonGroup, QSizePolicy
)
from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_model import get_demo, filter_messages
from .theme import stylesheet
from pathlib import Path


class AthenaHistoryVisualDialog(QDialog):
    def __init__(self, state='standard', parent=None):
        super().__init__(parent)
        self.setWindowTitle('TaskTimer 4.0 — История диалогов Хроны · ДЕМО')
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(490, 390)
        self.resize(576, 474)
        self._drag_offset = None
        self._all = get_demo(state)
        self._role = 'Все'
        self._build()
        self._refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        self.shell = QWidget(self)
        self.shell.setObjectName('historyRoot')
        self.shell.setStyleSheet(stylesheet())
        root.addWidget(self.shell)
        outer = QVBoxLayout(self.shell)
        outer.setContentsMargins(1,1,1,1)
        outer.setSpacing(0)

        bar = QFrame(self.shell); bar.setObjectName('titleBar'); bar.setFixedHeight(40)
        top = QHBoxLayout(bar); top.setContentsMargins(10,1,8,1); top.setSpacing(8)
        logo = QLabel()
        mark_path = Path(__file__).resolve().parents[1] / 'visual_prototype_v4/assets/approved_mark.png'
        if mark_path.exists():
            pix = QPixmap(str(mark_path))
            logo.setPixmap(pix.scaled(25,25,Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.setWindowIcon(QIcon(str(mark_path)))
        top.addWidget(logo)
        title = QLabel('TaskTimer 4.0  |  TOMNY LABS')
        title.setStyleSheet('font-size:12px;font-weight:700;')
        top.addWidget(title);top.addStretch(1)
        close = V4ChromeCloseButton(self.reject, parent=bar)
        close.setFixedSize(27,27)
        top.addWidget(close)
        self.titlebar = bar
        bar.installEventFilter(self)
        outer.addWidget(bar)

        content = QWidget(self.shell)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(13,10,13,10)
        layout.setSpacing(9)
        row = QHBoxLayout()
        texts = QVBoxLayout(); texts.setSpacing(1)
        heading = QLabel('История диалогов Хроны');heading.setObjectName('heading')
        texts.addWidget(heading)
        hint = QLabel('Быстрый просмотр сообщений · локальный визуальный прототип')
        hint.setObjectName('subtle');hint.setStyleSheet('font-size:10px;')
        texts.addWidget(hint)
        row.addLayout(texts,1)
        demo = QLabel('VISUAL DEMO'); demo.setObjectName('pill')
        row.addWidget(demo)
        layout.addLayout(row)

        search_line = QHBoxLayout();search_line.setSpacing(6)
        self.search = QLineEdit(); self.search.setPlaceholderText('Поиск по сообщениям...')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._refresh)
        search_line.addWidget(self.search,1)
        self.buttons = QButtonGroup(self);self.buttons.setExclusive(True)
        for i, name in enumerate(('Все','Вы','Хрона')):
            btn = QPushButton(name);btn.setObjectName('filterButton');btn.setCheckable(True)
            btn.setChecked(i==0)
            self.buttons.addButton(btn, i)
            btn.clicked.connect(lambda checked=False,role=name:self._set_role(role))
            search_line.addWidget(btn)
        layout.addLayout(search_line)

        self.result = QLabel();self.result.setObjectName('subtle')
        self.result.setStyleSheet('font-size:10px;')
        layout.addWidget(self.result)

        self.scroll = QScrollArea();self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.inner = QWidget();self.inner.setObjectName('messageContainer')
        self.messages_layout = QVBoxLayout(self.inner)
        self.messages_layout.setContentsMargins(1,1,3,1); self.messages_layout.setSpacing(7)
        self.scroll.setWidget(self.inner)
        layout.addWidget(self.scroll,1)

        bottom=QHBoxLayout();bottom.setSpacing(7)
        info=QLabel('ДЕМО · Реальная история не загружена и не изменяется')
        info.setObjectName('subtle');info.setStyleSheet('font-size:10px;')
        bottom.addWidget(info,1)
        dismiss=QPushButton('Закрыть');dismiss.setObjectName('dismiss')
        dismiss.clicked.connect(self.accept)
        bottom.addWidget(dismiss)
        layout.addLayout(bottom)
        outer.addWidget(content,1)

    def eventFilter(self, watched, event):
        if watched is self.titlebar:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self.move(event.globalPosition().toPoint() - self._drag_offset)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease:
                self._drag_offset = None
                return True
        return super().eventFilter(watched, event)

    def _set_role(self,role):
        self._role=role
        self._refresh()

    def _refresh(self):
        while self.messages_layout.count():
            item=self.messages_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        matches = filter_messages(self._all,self.search.text(),self._role)
        self.result.setText(f'НАЙДЕНО: {len(matches)}  /  ВСЕГО В ДЕМО: {len(self._all)}')
        if not matches:
            empty=QLabel('Сообщения не найдены' if self._all else 'История пуста')
            empty.setObjectName('subtle')
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(120)
            self.messages_layout.addWidget(empty)
        for message in matches:
            frame=QFrame();frame.setObjectName('messageAthena' if message.role=='Хрона' else 'messageYou')
            cell=QVBoxLayout(frame);cell.setContentsMargins(11,8,11,9);cell.setSpacing(3)
            head=QHBoxLayout()
            author=QLabel(message.role); author.setObjectName('author')
            head.addWidget(author)
            head.addStretch(1)
            clock=QLabel(message.time);clock.setObjectName('subtle')
            head.addWidget(clock)
            cell.addLayout(head)
            body=QLabel(message.text)
            body.setObjectName('messageBody')
            body.setWordWrap(True)
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            cell.addWidget(body)
            self.messages_layout.addWidget(frame)
        self.messages_layout.addStretch(1)
        self.scroll.verticalScrollBar().setValue(0)
