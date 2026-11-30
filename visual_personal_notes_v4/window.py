"""Independent, purely visual TaskTimer 4.0 personal-notes workspace.

No TaskTimer import, database, profile, filesystem write, or cloud access.
The approved chrome and asset are read-only UI resources.
"""
from __future__ import annotations
import re
from pathlib import Path
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QLineEdit, QPushButton, QListWidget,
    QListWidgetItem, QTextEdit, QTabBar, QVBoxLayout, QHBoxLayout,
    QSizeGrip, QAbstractItemView,
)
from visual_v4_chrome.titlebar import MainV4TitleBar
from .demo_model import DemoNotes, DemoNote, seed_for_state, snippet, count_words
from .theme import STYLE

APPROVED_MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def lbl(text, role='notesSub', *, wrap=False):
    x = QLabel(str(text))
    x.setObjectName(role)
    x.setWordWrap(wrap)
    return x


def btn(text, role='notesPlain', tooltip=None):
    x = QPushButton(text)
    x.setObjectName(role)
    x.setCursor(Qt.CursorShape.PointingHandCursor)
    if tooltip:
        x.setToolTip(tooltip)
    return x


class SafeDemoTextEdit(QTextEdit):
    """Plain text editor; Ctrl-click URL never launches an external program in demo."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptRichText(False)
        self.setToolTip('Только текст. Данные хранятся в памяти до закрытия окна.')

    def insertFromMimeData(self, source):
        if source.hasText():
            self.insertPlainText(source.text())
        else:
            super().insertFromMimeData(source)

    def mouseReleaseEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            cursor = self.cursorForPosition(event.pos())
            block = cursor.block().text()
            for match in re.finditer(r'(?:https?://|www\.)\S+', block):
                if match.start() <= cursor.positionInBlock() <= match.end():
                    self.setToolTip('VISUAL DEMO: ссылка не открывается. В реальном NotesManager работает Ctrl + клик.')
                    break
        super().mouseReleaseEvent(event)


class PersonalNotesVisualWindow(QWidget):
    """Local RAM-only personal-notes demo; separate from task-bound notes."""
    def __init__(self, state='default', wide=False):
        super().__init__()
        self.model = seed_for_state(state)
        self.active_key = None
        self.pending_delete = None
        self._refreshing = False
        self._loading_editor = False
        self._shortcuts = []
        self.setObjectName('notesPreviewRoot')
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle('TaskTimer 4.0 — Личные заметки · VISUAL DEMO')
        if APPROVED_MARK.exists():
            self.setWindowIcon(QIcon(str(APPROVED_MARK)))
        self.setStyleSheet(STYLE)
        self.setMinimumSize(950, 545)
        self.resize(1420, 840) if wide else self.resize(1050, 700)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(0)
        shell = QFrame()
        shell.setObjectName('notesShell')
        outer.addWidget(shell)
        inner = QVBoxLayout(shell)
        inner.setContentsMargins(4, 4, 4, 4)
        inner.setSpacing(7)
        self.titlebar = MainV4TitleBar(self, APPROVED_MARK)
        inner.addWidget(self.titlebar)

        hero = QFrame()
        hero.setObjectName('notesHero')
        hero.setFixedHeight(80)
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(16, 8, 14, 8)
        titlecol = QVBoxLayout()
        titlecol.setSpacing(3)
        titlecol.addWidget(lbl('ЛИЧНЫЙ БЛОКНОТ / VISUAL FIRST', 'notesEyebrow'))
        titlecol.addWidget(lbl('Личные заметки', 'notesHeadline'))
        titlecol.addWidget(lbl('Свободные записи отдельно от задач и таймеров', 'notesSub'))
        hl.addLayout(titlecol, 1)
        hl.addWidget(lbl('VISUAL DEMO', 'notesBadge'))
        inner.addWidget(hero)

        body = QWidget()
        body.setObjectName('notesBody')
        row = QHBoxLayout(body)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        sidebar = QFrame()
        sidebar.setObjectName('notesSidebar')
        sidebar.setMinimumWidth(210)
        sidebar.setMaximumWidth(300)
        sidebar.setFixedWidth(263)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(11, 12, 11, 10)
        side.setSpacing(8)
        s_top = QHBoxLayout()
        s_top.addWidget(lbl('МОИ ЗАМЕТКИ', 'notesEyebrow'), 1)
        self.notes_count = lbl('', 'notesMuted')
        s_top.addWidget(self.notes_count)
        side.addLayout(s_top)
        self.search = QLineEdit()
        self.search.setObjectName('notesSearch')
        self.search.setPlaceholderText('Поиск по заметкам…')
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName('Поиск личных заметок')
        self.search.textChanged.connect(self._refresh_list)
        side.addWidget(self.search)
        self.add_button = btn('+  Новая заметка', 'notesCopper', 'Создать демонстрационную личную заметку · Ctrl+N')
        self.add_button.clicked.connect(self.create_note)
        side.addWidget(self.add_button)
        self.notes_list = QListWidget()
        self.notes_list.setObjectName('notesList')
        self.notes_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.notes_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.notes_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.notes_list.currentItemChanged.connect(self._on_list_selected)
        side.addWidget(self.notes_list, 1)
        side.addWidget(lbl('Все записи — ДЕМО. Поиск работает по заголовку и тексту.', 'notesMuted', wrap=True))
        row.addWidget(sidebar)

        editor_panel = QFrame()
        editor_panel.setObjectName('notesEditorPanel')
        editor_area = QVBoxLayout(editor_panel)
        editor_area.setContentsMargins(12, 10, 12, 10)
        editor_area.setSpacing(8)
        t_row = QHBoxLayout()
        t_row.setSpacing(8)
        t_row.addWidget(lbl('ОТКРЫТЫЕ ВКЛАДКИ', 'notesEyebrow'))
        t_row.addStretch(1)
        t_row.addWidget(lbl('F2 — переименовать', 'notesMuted'))
        editor_area.addLayout(t_row)
        self.tabs = QTabBar()
        self.tabs.setObjectName('notesTabs')
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabCloseRequested.connect(self._on_tab_close)
        editor_area.addWidget(self.tabs)

        heading = QHBoxLayout()
        heading.setSpacing(7)
        self.title_edit = QLineEdit()
        self.title_edit.setObjectName('notesTitle')
        self.title_edit.setPlaceholderText('Название заметки')
        self.title_edit.setAccessibleName('Название личной заметки')
        self.title_edit.editingFinished.connect(self.rename_active)
        heading.addWidget(self.title_edit, 1)
        self.delete_button = btn('Удалить', 'notesDanger', 'Удалить текущую заметку · ДЕМО')
        self.delete_button.clicked.connect(self.ask_delete)
        heading.addWidget(self.delete_button)
        editor_area.addLayout(heading)

        desc = QHBoxLayout()
        desc.addWidget(lbl('СОДЕРЖИМОЕ ЗАМЕТКИ', 'notesEyebrow'), 1)
        self.updated_label = lbl('', 'notesMuted')
        desc.addWidget(self.updated_label)
        editor_area.addLayout(desc)

        self.text_edit = SafeDemoTextEdit()
        self.text_edit.setObjectName('notesText')
        self.text_edit.setPlaceholderText('Начните писать личную заметку…')
        self.text_edit.textChanged.connect(self._on_text_changed)
        editor_area.addWidget(self.text_edit, 1)

        self.confirm = QFrame()
        self.confirm.setObjectName('notesWarning')
        cr = QHBoxLayout(self.confirm)
        cr.setContentsMargins(10, 6, 10, 6)
        cr.setSpacing(7)
        cr.addWidget(lbl('Удалить выбранную заметку? Действие касается только ДЕМО.', 'notesWarnText', wrap=True), 1)
        cancel_delete = btn('Отмена')
        cancel_delete.clicked.connect(self.cancel_delete)
        cr.addWidget(cancel_delete)
        confirm_delete = btn('Удалить', 'notesDanger')
        confirm_delete.clicked.connect(self.delete_confirmed)
        cr.addWidget(confirm_delete)
        editor_area.addWidget(self.confirm)
        self.confirm.hide()

        status = QHBoxLayout()
        status.addWidget(lbl('●  РЕДАКТОР ЛИЧНЫХ ЗАМЕТОК', 'notesEyebrow'), 0)
        self.length_label = lbl('0 слов · 0 символов', 'notesMuted')
        status.addStretch(1)
        status.addWidget(self.length_label)
        editor_area.addLayout(status)
        row.addWidget(editor_panel, 1)
        inner.addWidget(body, 1)

        footer = QFrame()
        footer.setObjectName('notesStatusBar')
        f = QHBoxLayout(footer)
        f.setContentsMargins(10, 2, 10, 2)
        self.demo_status = lbl('●  VISUAL DEMO · записи хранятся только в памяти', 'notesMuted')
        f.addWidget(self.demo_status, 1)
        f.addWidget(lbl('TOMNY LABS  /  PERSONAL NOTES V4', 'notesMuted'))
        inner.addWidget(footer)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(15, 15)
        self.grip.setStyleSheet('background:transparent;')
        self._register_shortcuts()
        self._refresh_list()
        if self.model.all():
            self._open_note(self.model.all()[0].key)
            if len(self.model.all()) > 1:
                self._open_note(self.model.all()[1].key)
                self._open_note(self.model.all()[0].key)
        else:
            self._show_empty()

    def _register_shortcuts(self):
        for key, cb in (('Ctrl+N', self.create_note), ('Ctrl+F', self.search.setFocus),
                        ('Ctrl+S', self._mark_saved), ('F2', self._focus_title)):
            short = QShortcut(QKeySequence(key), self)
            short.activated.connect(cb)
            self._shortcuts.append(short)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'grip'):
            self.grip.move(self.width() - 19, self.height() - 19)

    def _focus_title(self):
        self.title_edit.setFocus()
        self.title_edit.selectAll()

    def _mark_saved(self):
        self.demo_status.setText('●  ДЕМО · текст уже сохранён в памяти; файлов не создано')

    def _refresh_list(self, *args):
        if not hasattr(self, 'notes_list'):
            return
        self._refreshing = True
        self.notes_list.blockSignals(True)
        try:
            self.notes_list.clear()
            visible = self.model.search(self.search.text())
            for note in visible:
                item = QListWidgetItem(f'{note.title}\n{snippet(note.content, 45)}')
                item.setData(Qt.ItemDataRole.UserRole, note.key)
                item.setToolTip(f'{note.title}\n\n{snippet(note.content, 180)}')
                item.setSizeHint(QSize(100, 61))
                self.notes_list.addItem(item)
                if note.key == self.active_key:
                    self.notes_list.setCurrentItem(item)
            self.notes_count.setText(f'{len(visible)} / {len(self.model.all())}')
        finally:
            self.notes_list.blockSignals(False)
            self._refreshing = False

    def _on_list_selected(self, current, previous):
        if self._refreshing or current is None:
            return
        key = current.data(Qt.ItemDataRole.UserRole)
        if key is not None:
            self._open_note(int(key))

    def _tab_index(self, key):
        for i in range(self.tabs.count()):
            if self.tabs.tabData(i) == key:
                return i
        return -1

    def _open_note(self, key):
        note = self.model.get(key)
        if note is None:
            return
        index = self._tab_index(key)
        if index < 0:
            index = self.tabs.addTab(note.title)
            self.tabs.setTabData(index, key)
            self.tabs.setTabToolTip(index, note.title + '\nДЕМО — закрытие вкладки предлагает удалить заметку')
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(index)
        self.tabs.blockSignals(False)
        self._activate(key)

    def _on_tab_changed(self, index):
        if index >= 0:
            self._activate(self.tabs.tabData(index))

    def _activate(self, key):
        note = self.model.get(key)
        if note is None:
            self._show_empty()
            return
        if self.pending_delete is not None:
            self.cancel_delete()
        self.active_key = key
        self._loading_editor = True
        self.title_edit.setText(note.title)
        self.text_edit.setPlainText(note.content)
        self._loading_editor = False
        self.title_edit.setEnabled(True)
        self.text_edit.setEnabled(True)
        self.delete_button.setEnabled(True)
        self.updated_label.setText('Изменено: ' + note.updated)
        self._update_count(note.content)
        self._refresh_list()
        self.demo_status.setText('●  VISUAL DEMO · все изменения хранятся только в памяти')

    def _show_empty(self):
        self.active_key = None
        self._loading_editor = True
        self.title_edit.clear()
        self.text_edit.clear()
        self._loading_editor = False
        self.title_edit.setEnabled(False)
        self.text_edit.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.updated_label.setText('Нет выбранной заметки')
        self._update_count('')
        self.demo_status.setText('●  ДЕМО · создайте заметку кнопкой слева или Ctrl+N')

    def _update_count(self, content):
        self.length_label.setText(f'{count_words(content)} слов · {len(content)} символов')

    def create_note(self):
        note = self.model.create()
        self.search.clear()
        self._refresh_list()
        self._open_note(note.key)
        self._focus_title()
        self.demo_status.setText('●  Создана новая ДЕМО-заметка (без записи на диск)')

    def rename_active(self):
        if self.active_key is None or self._loading_editor:
            return
        original = self.model.get(self.active_key)
        if original is None:
            return
        title = self.title_edit.text()
        try:
            self.model.rename(self.active_key, title)
        except ValueError:
            self.title_edit.setText(original.title)
            self.demo_status.setText('●  Название не может быть пустым')
            return
        index = self._tab_index(self.active_key)
        if index >= 0:
            self.tabs.setTabText(index, original.title)
            self.tabs.setTabToolTip(index, original.title)
        self._refresh_list()

    def _on_text_changed(self):
        if self._loading_editor or self.active_key is None:
            return
        text = self.text_edit.toPlainText()
        self.model.edit(self.active_key, text)
        self.updated_label.setText('Изменено: Сейчас')
        self._update_count(text)
        self._refresh_list()
        self.demo_status.setText('●  ДЕМО · изменения сохранены только в оперативной памяти')

    def ask_delete(self, key=None):
        key = key if key is not None else self.active_key
        if key is not None and self.model.get(key):
            self.pending_delete = key
            self.confirm.show()

    def _on_tab_close(self, index):
        key = self.tabs.tabData(index)
        if key is not None:
            self.ask_delete(key)

    def cancel_delete(self):
        self.pending_delete = None
        self.confirm.hide()

    def delete_confirmed(self):
        key = self.pending_delete
        if key is None or self.model.get(key) is None:
            self.cancel_delete()
            return
        self.cancel_delete()
        index = self._tab_index(key)
        if index >= 0:
            self.tabs.blockSignals(True)
            self.tabs.removeTab(index)
            self.tabs.blockSignals(False)
        self.model.delete(key)
        self.active_key = None
        if self.tabs.count():
            i = max(0, min(index if index >= 0 else 0, self.tabs.count() - 1))
            self.tabs.setCurrentIndex(i)
            self._activate(self.tabs.tabData(i))
        elif self.model.all():
            self._open_note(self.model.all()[0].key)
        else:
            self._show_empty()
        self._refresh_list()
        self.demo_status.setText('●  ДЕМО-заметка удалена только из памяти')
