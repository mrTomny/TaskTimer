"""Athena 4.0 standalone VISUAL FIRST window, no legacy task or AI services.

Every conversation, task reference and generated answer is an explicit local demo.
The approved TaskTimer main/calendar/analytics/settings windows remain untouched.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut, QTextCursor
from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QLineEdit, QTextEdit, QSizeGrip, QSizePolicy, QCheckBox
)
from visual_v4_chrome.titlebar import MainV4TitleBar
from .theme import STYLE
from .demo_model import DemoSession,search_threads
from .widgets import label,NavRail,AthenaAvatar,MessageCard,ContextCard

MARK=Path(__file__).resolve().parent/'assets'/'approved_mark.png'


def vstack(spacing=7):
    lay=QVBoxLayout();lay.setContentsMargins(0,0,0,0);lay.setSpacing(spacing)
    return lay


def small_button(text:str,style:str='ghost',height:int=30):
    b=QPushButton(text);b.setObjectName(style);b.setFixedHeight(height)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class AthenaPromptEdit(QTextEdit):
    """Enter sends, Shift+Enter inserts a line; key does not reach the host/player."""
    send_requested = pyqtSignal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                if not self.isReadOnly():
                    self.send_requested.emit()
                event.accept()
            return
        super().keyPressEvent(event)

class AthenaV4Window(QWidget):
    """Self-contained V4 assistant screen with fully labeled RAM-only controls."""
    def __init__(self,screen_size='compact'):
        super().__init__()
        self.setWindowTitle('TaskTimer 4.0 — Хрона · VISUAL DEMO')
        self.setWindowIcon(QIcon(str(MARK)))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        self.setMinimumSize(860,620)
        self.session=DemoSession()
        self._shared_conversation = None  # Standalone preview remains DEMO.
        self._shared_conversation = None  # Standalone preview remains DEMO.
        self._thread_buttons={}
        self.setStyleSheet(STYLE)

        outer=QVBoxLayout(self);outer.setContentsMargins(5,5,5,5);outer.setSpacing(0)
        self.root=QFrame();self.root.setObjectName('windowRoot');outer.addWidget(self.root)
        column=QVBoxLayout(self.root);column.setContentsMargins(5,5,5,5);column.setSpacing(7)
        self.titlebar=MainV4TitleBar(self,MARK)
        column.addWidget(self.titlebar)

        body=QHBoxLayout();body.setSpacing(8)
        self.rail=NavRail();body.addWidget(self.rail)
        self.sidebar=self._make_sidebar();body.addWidget(self.sidebar)
        self.main=self._make_main();body.addWidget(self.main,1)
        self.context=self._make_context();body.addWidget(self.context)
        column.addLayout(body,1)
        self.footer=self._make_footer();column.addWidget(self.footer)

        self.grip=QSizeGrip(self);self.grip.setFixedSize(15,15)
        self.grip.setStyleSheet('background:transparent;')
        self._shortcuts=[]
        for seq,fn in (('Ctrl+N',self._new_chat),('Ctrl+Return',self._send),
                       ('Ctrl+Enter',self._send),('F11',self.toggle_maximize),
                       ('Ctrl+1',lambda:self.set_size('compact')),
                       ('Ctrl+2',lambda:self.set_size('wide'))):
            shortcut=QShortcut(QKeySequence(seq),self)
            shortcut.activated.connect(fn)
            self._shortcuts.append(shortcut)
        self.resize(1672,941) if screen_size=='wide' else self.resize(1100,720)
        self._refresh_threads()
        self._render_messages()
        self._update_layout()

    def _make_sidebar(self):
        frame=QFrame();frame.setObjectName('conversationList');frame.setFixedWidth(220)
        col=QVBoxLayout(frame);col.setContentsMargins(10,12,10,11);col.setSpacing(8)
        self._sidebar_caption=label('ДИАЛОГИ / VISUAL FIRST','eyebrow')
        col.addWidget(self._sidebar_caption)
        title=QHBoxLayout();title.addWidget(label('История Хроны','sectionHeading'),1)
        new=small_button('+', 'primary',29);new.setFixedWidth(31)
        self._new_chat_button=new
        new.setToolTip('Создать новый локальный демо-диалог (Ctrl+N)')
        new.clicked.connect(self._new_chat);title.addWidget(new)
        col.addLayout(title)
        self.search=QLineEdit();self.search.setFixedHeight(31)
        self.search.setPlaceholderText('Поиск по демо-диалогам…')
        self.search.textChanged.connect(self._refresh_threads)
        col.addWidget(self.search)
        self.thread_list=QScrollArea();self.thread_list.setWidgetResizable(True)
        self.thread_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thread_host=QWidget();self.thread_col=vstack(6)
        self.thread_host.setLayout(self.thread_col)
        self.thread_list.setWidget(self.thread_host)
        col.addWidget(self.thread_list,1)
        notice=QFrame();notice.setObjectName('contextCard')
        note=vstack(5);note.setContentsMargins(9,9,9,9);notice.setLayout(note)
        self._sidebar_demo_heading=label('✧  ВИЗУАЛЬНЫЙ ПРОТОТИП','eyebrow')
        note.addWidget(self._sidebar_demo_heading)
        self._sidebar_demo_note=label('История только в памяти. Модель не подключена.','meta',True)
        note.addWidget(self._sidebar_demo_note)
        col.addWidget(notice)
        return frame

    def _make_main(self):
        frame=QFrame();frame.setObjectName('conversationMain')
        col=QVBoxLayout(frame);col.setContentsMargins(9,9,9,8);col.setSpacing(8)
        hero=QFrame();hero.setObjectName('hero');hero.setFixedHeight(91)
        hrow=QHBoxLayout(hero);hrow.setContentsMargins(13,8,12,9);hrow.setSpacing(11)
        hrow.addWidget(AthenaAvatar(49))
        description=vstack(1)
        description.addWidget(label('ХРОНА / TOMNY LABS','eyebrow'))
        description.addWidget(label('Хрона','heroTitle'))
        self._hero_description=label('Помощник TaskTimer · интерактивный визуальный макет','meta')
        description.addWidget(self._hero_description)
        hrow.addLayout(description,1)
        actions=vstack(5)
        demo=label('●  МОДЕЛЬ НЕ ПОДКЛЮЧЕНА','eyebrow')
        self._model_indicator=demo
        demo.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        actions.addWidget(demo)
        self.context_button=small_button('Контекст ▸','chip')
        self.context_button.setToolTip('Показать или скрыть контекст задачи')
        self.context_button.clicked.connect(self.toggle_context)
        actions.addWidget(self.context_button)
        hrow.addLayout(actions)
        col.addWidget(hero)

        top=QHBoxLayout();top.setContentsMargins(2,0,2,0)
        self.thread_title=label('Задачи на сегодня','sectionHeading')
        top.addWidget(self.thread_title,1)
        self._thread_subtitle=label('ЛОКАЛЬНЫЕ ДЕМО-ДАННЫЕ','eyebrow')
        top.addWidget(self._thread_subtitle)
        col.addLayout(top)

        self.chat_area=QScrollArea();self.chat_area.setWidgetResizable(True)
        self.chat_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_host=QWidget();self.chat_col=vstack(7)
        self.chat_col.setContentsMargins(3,3,7,4)
        self.chat_host.setLayout(self.chat_col)
        self._chat_follow_end=True
        self.chat_area.verticalScrollBar().rangeChanged.connect(self._chat_range_changed)
        self.chat_area.setWidget(self.chat_host)
        col.addWidget(self.chat_area,1)

        suggestions=QFrame();suggestions.setObjectName('suggestionBar')
        sugrow=QHBoxLayout(suggestions);sugrow.setContentsMargins(0,0,0,0);sugrow.setSpacing(5)
        for caption,question in (
            ('✧ Задачи сегодня','Покажи задачи на сегодня'),
            ('◇ Проверь риски','Какие риски требуют проверки?'),
            ('☷ Следующие шаги','Предложи следующие шаги'),
        ):
            button=small_button(caption,'chip',30)
            button.setToolTip('Подставить пример запроса; отправка вручную')
            button.clicked.connect(lambda checked=False,s=question:self._set_prompt(s))
            sugrow.addWidget(button)
        sugrow.addStretch(1)
        col.addWidget(suggestions)

        composer=QFrame();composer.setObjectName('composer');composer.setFixedHeight(96)
        ccol=QVBoxLayout(composer);ccol.setContentsMargins(9,8,9,7);ccol.setSpacing(5)
        self._prompt_heading=label('ЗАПРОС К ХРОНЕ · ДЕМО','eyebrow')
        ccol.addWidget(self._prompt_heading)
        crow=QHBoxLayout();crow.setSpacing(8)
        self._composer_actions = crow
        self.input=AthenaPromptEdit();self.input.setAcceptRichText(False)
        self.input.send_requested.connect(self._send)
        self.input.setPlaceholderText('Спроси Хрону о задачах, заметках или следующих шагах…')
        self.input.setFixedHeight(56)
        self.input.setAccessibleName('Демонстрационный запрос к Хроне')
        crow.addWidget(self.input,1)
        self.send_button=small_button('Отправить ↗','primary',40)
        self.send_button.setMinimumWidth(106)
        self.send_button.setToolTip('Показать детерминированный демо-ответ (Ctrl+Enter)')
        self.send_button.clicked.connect(self._send)
        crow.addWidget(self.send_button)
        ccol.addLayout(crow)
        col.addWidget(composer)
        return frame

    def _make_context(self):
        frame=QFrame();frame.setObjectName('contextPanel');frame.setFixedWidth(224)
        col=QVBoxLayout(frame);col.setContentsMargins(11,12,11,10);col.setSpacing(8)
        col.addWidget(label('КОНТЕКСТ / VISUAL FIRST','eyebrow'))
        col.addWidget(label('Выбранная задача','sectionHeading'))
        col.addWidget(ContextCard('ДЕМО — Регламентные задания',
                                 'Клиент: Системы\nСтатус: в работе\nСрок: 03.11.2026 · 17:52','copper'))
        col.addWidget(label('БЫСТРЫЙ ОБЗОР','eyebrow'))
        col.addWidget(ContextCard('Что уже известно',
                                 '• Проверка расписания\n• Контроль ошибок\n• Запись результата'))
        col.addWidget(label('ПОДСКАЗКИ','eyebrow'))
        for name,query in (
            ('Обзор на сегодня','Покажи задачи на сегодня'),
            ('Проверить риски','Какие риски требуют проверки?'),
            ('Предложить шаги','Предложи следующие шаги'),
        ):
            b=small_button(name,'chip',31)
            b.setToolTip('Подставить демонстрационный запрос в поле ввода')
            b.clicked.connect(lambda checked=False,q=query:self._set_prompt(q))
            col.addWidget(b)
        col.addStretch(1)
        box=QFrame();box.setObjectName('contextCard')
        note=vstack(5);note.setContentsMargins(9,9,9,9);box.setLayout(note)
        note.addWidget(label('● БЕЗ ДОСТУПА К ДАННЫМ','eyebrow'))
        note.addWidget(label('Задача, история и ответы вымышленные. Действия недоступны.','meta',True))
        col.addWidget(box)
        return frame

    def _make_footer(self):
        f=QFrame();f.setObjectName('footer');f.setFixedHeight(25)
        lay=QHBoxLayout(f);lay.setContentsMargins(9,1,9,1);lay.setSpacing(9)
        lay.addWidget(label('✧','violet'))
        self._footer_status=label('ХРОНА 4.0 · VISUAL FIRST · БЕЗ ПОДКЛЮЧЕНИЯ К МОДЕЛИ И БАЗЕ','tiny')
        lay.addWidget(self._footer_status)
        lay.addStretch(1)
        self.footer_brand=label('TOMNY LABS / ХРОНА V4','tiny')
        lay.addWidget(self.footer_brand)
        return f

    def _clear(self,layout):
        while layout.count():
            item=layout.takeAt(0)
            w=item.widget()
            if w is not None:
                w.hide();w.setParent(None);w.deleteLater()
            elif item.layout():
                # Nothing nested is inserted directly in the list layouts.
                item.layout().deleteLater()

    def _refresh_threads(self,*_):
        if not hasattr(self,'thread_col'):return
        self._clear(self.thread_col)
        self._thread_buttons={}
        query = self.search.text().strip().casefold()
        if self._shared_conversation is not None:
            found = [key for key, thread in self.session.threads.items()
                     if not query or any(query in msg.text.casefold() for msg in thread.messages)]
        else:
            found=search_threads(self.session.threads,self.search.text())
        if not found:
            self.thread_col.addWidget(label('Диалоги не найдены','meta',True))
        for key in found:
            t=self.session.threads[key]
            selected=(key==self.session.selected)
            btn=small_button(t.title,'threadSelected' if selected else 'thread',48)
            btn.setToolTip(t.caption if self._shared_conversation else t.caption+' · демонстрационная история')
            btn.clicked.connect(lambda checked=False,k=key:self._select_chat(k))
            self.thread_col.addWidget(btn)
            self._thread_buttons[key]=btn
        self.thread_col.addStretch(1)
        if self._shared_conversation is not None:
            self._render_messages()

    def _chat_range_changed(self,minimum,maximum):
        if self._chat_follow_end:
            self.chat_area.verticalScrollBar().setValue(maximum)

    def showEvent(self,event):
        super().showEvent(event)
        self._chat_follow_end=True
        QTimer.singleShot(0,self._finish_chat_layout)

    def _finish_chat_layout(self):
        self.chat_col.activate()
        self.chat_area.verticalScrollBar().setValue(self.chat_area.verticalScrollBar().maximum())
        if self.isVisible():self._chat_follow_end=False

    def _render_messages(self):
        self._chat_follow_end=True
        self._clear(self.chat_col)
        current=self.session.current
        self.thread_title.setText(current.title)
        query = self.search.text().strip().casefold() if self._shared_conversation is not None else ''
        messages = [msg for msg in current.messages if not query or query in msg.text.casefold()]
        if query:
            self.thread_title.setText(f'Найдено сообщений: {len(messages)}')
        for msg in messages:
            self.chat_col.addWidget(MessageCard(msg.role,msg.text,msg.time, live=bool(self._shared_conversation)))
        if self._shared_conversation is not None and hasattr(self._shared_conversation,'action_hint'):
            text, commands = self._shared_conversation.action_hint()
            if text:
                box=QFrame();col=QVBoxLayout(box);col.addWidget(label(text,'meta',True))
                for command in commands:
                    button=small_button(command,'chip',32)
                    button.clicked.connect(lambda checked=False,value=command:self._shared_conversation.submit(value))
                    col.addWidget(button)
                self.chat_col.addWidget(box)
        if self._shared_conversation is not None:
            text, commands = self._shared_conversation.model_hint()
            if text:
                box=QFrame();col=QVBoxLayout(box);col.addWidget(label(text,'meta',True))
                for command in commands:
                    button=small_button(command,'chip',32)
                    button.clicked.connect(lambda checked=False,value=command:self._shared_conversation.submit(value))
                    col.addWidget(button)
                self.chat_col.addWidget(box)
        self.chat_col.addStretch(1)
        QTimer.singleShot(0,self._finish_chat_layout)

    def _select_chat(self,key):
        self.session.select(key)
        self._refresh_threads()
        self._render_messages()

    def _new_chat(self):
        if self._shared_conversation is not None:
            # One TEST conversation for both surfaces; never clear history on Ctrl+N.
            self.input.setFocus()
            return
        self.session.create_thread()
        self.search.clear()
        self._refresh_threads()
        self._render_messages()
        self.input.setFocus()

    def _set_prompt(self,text):
        self.input.setPlainText(text)
        self.input.setFocus()
        cursor=self.input.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.input.setTextCursor(cursor)

    def _send(self):
        content=self.input.toPlainText().strip()
        if not content:return
        limit = 1500 if self._shared_conversation is not None else 3000
        if len(content)>limit:
            self.input.setToolTip(f'Максимальная длина запроса — {limit} символов')
            return
        if self._shared_conversation is not None:
            if self._shared_conversation.submit(content):
                self.input.clear()
            else:
                self.input.setToolTip(self._shared_conversation.last_error)
            return
        if self.session.send(content):
            self.input.clear()
            self._render_messages()

    def attach_live_conversation(self, bridge):
        """Only the embedded TEST host opts in. No production/demo changes."""
        self._shared_conversation = bridge
        from unified_v4.profile_mode import working,ui_text
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Хрона · TEST MODE'))
        self.session = bridge.session
        self._sidebar_caption.setText('ДИАЛОГ · ОБЩАЯ ИСТОРИЯ')
        self._new_chat_button.hide()
        self.search.setPlaceholderText('Поиск по общей истории…')
        self._hero_description.setText('Локальная Хрона · общий диалог с Хроной')
        self._model_indicator.setText(ui_text('●  ЛОКАЛЬНАЯ МОДЕЛЬ ПО ЗАПРОСУ · TEST'))
        self._thread_subtitle.setText(ui_text('ОБЩАЯ ИСТОРИЯ · TEST'))
        self._prompt_heading.setText(ui_text('ЗАПРОС К ХРОНЕ · TEST'))
        self._footer_status.setText(ui_text('ХРОНА 4.0 · ЕДИНЫЙ ДИАЛОГ · ЛОКАЛЬНО · TEST'))
        self._sidebar_demo_heading.setText('✧  ОБЩАЯ ПЕРЕПИСКА')
        self._sidebar_demo_note.setText(ui_text('Сообщения сохраняются вместе с Хроной в TEST-профиле.'))
        self.input.setAccessibleName('Запрос к локальной Хроне')
        self.send_button.setToolTip('Отправить запрос локальной Хроне (Ctrl+Enter)')
        self.cancel_button = small_button('Отменить', 'chip', 40)
        self.cancel_button.clicked.connect(lambda: bridge.cancel())
        self._composer_actions.addWidget(self.cancel_button)
        self.task_context_check = QCheckBox('Выбранная задача')
        self.task_context_check.setChecked(True)
        self.task_context_check.setToolTip('Передавать локальной модели выбранную задачу, заметки, чек-лист и историю')
        self.task_context_check.toggled.connect(lambda checked: setattr(bridge, 'use_task_context', checked))
        self._composer_actions.addWidget(self.task_context_check)
        self.context.setVisible(False)
        self.context_button.setEnabled(True)
        self.context_button.setToolTip('Показать данные выбранной задачи')
        self._shared_conversation.history_changed.connect(self.refresh_live_history)
        self._shared_conversation.busy_changed.connect(self._refresh_live_busy)
        if working():
            for widget in (self._model_indicator,self._thread_subtitle,self._prompt_heading,self._footer_status,self._sidebar_demo_note):widget.setText(ui_text(widget.text()).replace(' · TEST',' · WORK'))
        self.refresh_live_history()
        self._refresh_live_busy()

    def refresh_live_history(self):
        if self._shared_conversation is None:
            return
        try:
            self.session.refresh()
        except (OSError, ValueError, RuntimeError) as exc:
            self._shared_conversation.last_error = 'История недоступна: ' + str(exc)
            self._refresh_live_busy()
            return
        self._refresh_threads()
        self._render_messages()

    def _refresh_live_busy(self):
        if self._shared_conversation is None:
            return
        busy = self._shared_conversation.busy
        self.send_button.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.input.setReadOnly(busy)
        if self._shared_conversation.last_error:
            self._footer_status.setText(self._shared_conversation.last_error)
        else:
            self._footer_status.setText(
                'ХРОНА 4.0 · ОБРАБОТКА ЗАПРОСА…' if busy
                else ui_text('ХРОНА 4.0 · ОБЩИЙ ДИАЛОГ · TEST · ЗАДАЧИ БЕЗ МОДЕЛИ'))

    def toggle_context(self):
        if self._shared_conversation is not None:
            col = self.context.layout()
            self._clear(col)
            text = self._shared_conversation.task_context()
            if text:
                import json
                data = json.loads(text)
                details = (f"Клиент: {data['client']}\nСтатус: {data['status']}\nСрок: {data['deadline']}"
                           + '\n\nЗаметки: ' + data['notes'][:250]
                           + '\n\nЧек-лист:\n' + '\n'.join(('✓ ' if x['completed'] else '□ ') + x['text'][:70]
                                                          for x in data['checklist'][:4])
                           + '\n\nПоследние события:\n' + '\n'.join(x['action'][:90] for x in data['history'][-2:]))
                col.addWidget(ContextCard(data['task'][:120], details))
            else:
                col.addWidget(ContextCard('Общий вопрос', 'Задача не выбрана.'))
            col.addStretch(1)
        self.session.context_open=not self.session.context_open
        self._update_layout()

    def _update_layout(self):
        if not hasattr(self,'context'):return
        w=self.width()
        visible=self.session.context_open and w>=1035
        self.context.setVisible(visible)
        self.context.setFixedWidth(224 if w<1400 else 285)
        self.sidebar.setFixedWidth(203 if w<1200 else 236)
        self.context_button.setText('Контекст ◂' if visible else 'Контекст ▸')
        self.footer_brand.setVisible(w>=1035)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'grip'):
            self.grip.move(self.width()-19,self.height()-19)
        self._update_layout()

    def toggle_maximize(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def set_size(self,kind):
        self.showNormal()
        self.resize(1672,941) if kind=='wide' else self.resize(1100,720)
        self._update_layout()
