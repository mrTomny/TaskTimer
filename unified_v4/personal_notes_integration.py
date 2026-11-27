"""Approved personal-notes V4 view backed by TaskTimer's existing TEST notes.

No direct DB access: the existing controller read API and Qt action signals
remain the only persistence interface. The standalone visual demo is unchanged.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text

from unified_v4.runtime import dev_root_allowed

from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QLabel, QTextEdit, QMenu

from tabs.events import events
from tabs.notes import LinkableTextEdit
from tabs.utils import get_app_dir
from visual_personal_notes_v4.demo_model import DemoNote, normalized_title
from visual_personal_notes_v4.window import PersonalNotesVisualWindow


class ExistingNotesAdapter:
    """Live TEST profile notes exposed via the visual preview's small model API."""

    def __init__(self, get_notes):
        self._get_notes = get_notes
        self._notes = {}
        self._dirty = {}
        self.local_change = False
        self.reload()

    def reload(self):
        notes = {}
        for note_id, title, content in self._get_notes() or ():
            key = int(note_id)
            notes[key] = DemoNote(key, str(title), str(content or ''), 'дата недоступна')
        # Editing in progress must survive a signal from another part of TaskTimer.
        for key, content in list(self._dirty.items()):
            if key in notes:
                notes[key].content = content
            else:
                self._dirty.pop(key, None)
        self._notes = notes

    def all(self):
        return list(self._notes.values())

    def get(self, key):
        return self._notes.get(key)

    def search(self, query):
        query = ' '.join(query.casefold().split())
        return [n for n in self.all() if query in (n.title + ' ' + n.content).casefold()]

    def flush(self):
        if not self._dirty:
            return True
        # One update per changed note. Avoid the extra per-keystroke writes.
        pending = dict(self._dirty)
        for key, content in pending.items():
            if key not in self._notes:
                self._dirty.pop(key, None)
                continue
            events.action_update_note_content.emit(key, content)
            # The legacy DB handler logs write errors instead of raising.
            # Verify persistence before clearing any unsaved text.
            saved = {int(nid): body for nid, _, body in (self._get_notes() or ())}
            if saved.get(key) == content:
                self._dirty.pop(key, None)
        return not self._dirty

    def create(self, title='Новая заметка', content='', timestamp='Сейчас'):
        if not self.flush():
            raise RuntimeError("Несохранённые изменения: действие остановлено")
        title = normalized_title(title)
        if not title:
            raise ValueError('Название заметки не может быть пустым')
        before = set(self._notes)
        self.local_change = True
        try:
            events.action_add_note.emit(title, content)
            self.reload()
        finally:
            self.local_change = False
        added = set(self._notes) - before
        if not added:
            raise RuntimeError('Новая заметка не сохранена в текущем профиле')
        return self._notes[max(added)]

    def rename(self, key, title):
        title = normalized_title(title)
        if not title:
            raise ValueError('Название заметки не может быть пустым')
        if key not in self._notes:
            raise KeyError(key)
        if not self.flush():
            raise RuntimeError("Несохранённые изменения: действие остановлено")
        if title == self._notes[key].title:
            return self._notes[key]
        self.local_change = True
        try:
            events.action_update_note_title.emit(key, title)
            self.reload()
        finally:
            self.local_change = False
        if key not in self._notes or self._notes[key].title != title:
            raise RuntimeError('Не удалось сохранить название заметки')
        return self._notes[key]

    def edit(self, key, content):
        if key not in self._notes:
            raise KeyError(key)
        self._notes[key].content = content
        self._notes[key].updated = 'Сейчас'
        self._dirty[key] = content
        return self._notes[key]

    def delete(self, key):
        if not self.flush():
            raise RuntimeError("Несохранённые изменения: действие остановлено")
        if key not in self._notes:
            return
        self.local_change = True
        try:
            events.action_delete_note.emit(key)
            self.reload()
        finally:
            self.local_change = False
        if key in self._notes:
            raise RuntimeError('Не удалось удалить заметку; запись сохранена в списке')


class PersonalNotesUnifiedV4(PersonalNotesVisualWindow):
    """The approved notes design, with the existing TEST notes backend."""

    def __init__(self, controller):
        # The existing unified launcher MUST validate --test and the profile
        # before constructing the page. Do not allow this adapter in production.
        from .profile_mode import working,check_directory
        if working():check_directory(get_app_dir())
        if not dev_root_allowed(Path(__file__).resolve().parents[1]) or (not working() and Path(get_app_dir()).name != 'TaskTimer_TestSandbox'):
            raise RuntimeError('Personal Notes V4 live adapter requires TaskTimer-4-DEV TEST profile')
        self._live_ready = False
        super().__init__(state='empty')
        self.model = ExistingNotesAdapter(controller.get_notes)
        self._autosave = QTimer(self)
        self._autosave.setSingleShot(True)
        self._autosave.setInterval(1000)
        self._autosave.timeout.connect(self.flush_pending)

        # Use exactly the existing note editor behavior for Ctrl+click links.
        old_editor = self.text_edit
        host = old_editor.parentWidget()
        editor = LinkableTextEdit(host)
        editor.setObjectName('notesText')
        editor.setStyleSheet('QTextEdit#notesText {font-size:13px;}')
        editor.setPlaceholderText('Начните писать личную заметку…')
        editor.setAcceptRichText(False)
        editor.textChanged.connect(self._on_text_changed)
        host.layout().replaceWidget(old_editor, editor)
        old_editor.hide()
        old_editor.deleteLater()
        self.text_edit = editor

        self.setWindowFlags(Qt.WindowType.Widget)
        # These shortcuts must NOT fire when another Unified page is active.
        for shortcut in self._shortcuts:
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.setMinimumSize(0, 0)
        self.titlebar.hide()  # Unified V4 owns the ONE shared title bar.
        self.grip.hide()      # Unified V4 owns window resizing.
        self.setWindowTitle(ui_text('TaskTimer 4.0 — Личные заметки · TEST MODE'))
        self.add_button.setToolTip(ui_text('Создать заметку в тестовом профиле · Ctrl+N'))
        self.delete_button.setToolTip(ui_text('Удалить выбранную заметку из тестового профиля'))
        self.notes_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.notes_list.customContextMenuRequested.connect(self._notes_context_menu)
        for label in self.findChildren(QLabel):
            text = label.text()
            replacements = {
                'ЛИЧНЫЙ БЛОКНОТ / VISUAL FIRST': 'ЛИЧНЫЙ БЛОКНОТ / TEST MODE',
                'VISUAL DEMO': 'TEST MODE',
                'Все записи — ДЕМО. Поиск работает по заголовку и тексту.':
                    'Личные заметки тестового профиля. Поиск по заголовку и тексту.',
                'Удалить выбранную заметку? Действие касается только ДЕМО.':
                    'Удалить выбранную заметку из тестового профиля?',
                '●  VISUAL DEMO · записи хранятся только в памяти':
                    '●  TEST MODE · автосохранение в изолированный профиль',
            }
            if text in replacements:
                label.setText(ui_text(replacements[text]))
        self.text_edit.setToolTip(ui_text('Ctrl+клик по ссылке открывает адрес; текст сохраняется в тестовом профиле.'))
        # QTabBar has no clear() method (only QTabWidget does).
        # Block change signals while dropping any demo tabs; then restore
        # the real notes from the isolated TEST profile.
        previous_signal_state = self.tabs.blockSignals(True)
        try:
            while self.tabs.count():
                self.tabs.removeTab(self.tabs.count() - 1)
        finally:
            self.tabs.blockSignals(previous_signal_state)
        self.active_key = None
        self._live_ready = True
        self._refresh_list()
        if self.model.all():
            self._open_note(self.model.all()[0].key)
        else:
            self._show_empty()
        self.demo_status.setText(ui_text('●  TEST MODE · заметки изолированного профиля'))
        events.notes_changed.connect(self._on_notes_changed)
        events.note_content_updated.connect(self._on_external_content_updated)

    def _activate(self, key):
        if getattr(self, '_live_ready', False) and key != self.active_key:
            if self.rename_active() is False or self.flush_pending() is False:
                return False
        super()._activate(key)
        if getattr(self, '_live_ready', False):
            self.updated_label.setText('Дата изменения не предоставлена хранилищем')
            self.demo_status.setText(ui_text('●  TEST MODE · изменения сохраняются автоматически'))
        return True

    def _show_empty(self):
        super()._show_empty()
        if getattr(self, '_live_ready', False):
            self.demo_status.setText(ui_text('●  TEST MODE · создайте личную заметку'))

    def create_note(self):
        if not getattr(self, '_live_ready', False):
            return super().create_note()
        try:
            super().create_note()
        except (RuntimeError, OSError) as exc:
            self.demo_status.setText(f'●  Не удалось создать заметку: {exc}')
            return
        self.demo_status.setText(ui_text('●  TEST MODE · заметка создана в тестовом профиле'))

    def delete_confirmed(self):
        if not getattr(self, '_live_ready', False):
            return super().delete_confirmed()
        key = self.pending_delete
        if key is None or self.model.get(key) is None:
            self.cancel_delete()
            return False
        try:
            self.model.delete(key)
        except (RuntimeError, OSError) as exc:
            self.demo_status.setText('●  Не удалось удалить заметку: ' + str(exc))
            return False
        self.cancel_delete()
        index = self._tab_index(key)
        was_active = key == self.active_key
        self.tabs.blockSignals(True)
        try:
            if index >= 0:
                self.tabs.removeTab(index)
        finally:
            self.tabs.blockSignals(False)
        if was_active:
            self.active_key = None
            self._activate_remaining_tab()
        self._refresh_list()
        self.demo_status.setText(ui_text('●  TEST MODE · заметка удалена. Доступна общая отмена изменения.'))
        return True

    def ask_delete(self, key=None):
        # QPushButton.clicked passes a boolean, not a note identifier.
        if isinstance(key, bool):
            key = None
        key = self.active_key if key is None else key
        if key is None or self.model.get(key) is None:
            return
        if self.rename_active() is False or self._open_note(key) is False or self.flush_pending() is False:
            return
        super().ask_delete(key)
        prompt = self.confirm.findChild(QLabel, 'notesWarnText')
        prompt.setText(f'Удалить заметку «{self.model.get(key).title}»?')

    def _notes_context_menu(self, position):
        item = self.notes_list.itemAt(position)
        if item is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        from .secondary_ui import V4_MENU_STYLE
        menu = QMenu(self.notes_list)
        menu.setStyleSheet(V4_MENU_STYLE)
        open_action = menu.addAction('Открыть')
        delete_action = menu.addAction('Удалить…')
        chosen = menu.exec(self.notes_list.viewport().mapToGlobal(position))
        if chosen is open_action:
            self._open_note(key)
        elif chosen is delete_action:
            self.ask_delete(key)

    def _activate_remaining_tab(self):
        if self.tabs.count():
            index = max(0, self.tabs.currentIndex())
            self._activate(self.tabs.tabData(index))
        else:
            self._show_empty()

    def _on_tab_close(self, index):
        if not getattr(self, '_live_ready', False):
            return super()._on_tab_close(index)
        if not 0 <= index < self.tabs.count():
            return
        if self.rename_active() is False or self.flush_pending() is False:
            return
        key = self.tabs.tabData(index)
        self.cancel_delete()
        self.tabs.blockSignals(True)
        try:
            self.tabs.removeTab(index)
        finally:
            self.tabs.blockSignals(False)
        if key == self.active_key:
            self.active_key = None
            self._activate_remaining_tab()
        self._refresh_list()
        self.demo_status.setText(ui_text('●  TEST MODE · вкладка закрыта; заметка осталась в «Моих заметках»'))

    def _on_tab_changed(self, index):
        previous = self.active_key
        if index >= 0 and self._activate(self.tabs.tabData(index)) is False:
            self.tabs.blockSignals(True)
            try:
                self.tabs.setCurrentIndex(self._tab_index(previous))
            finally:
                self.tabs.blockSignals(False)

    def _open_note(self, key):
        if not getattr(self, '_live_ready', False):
            return super()._open_note(key)
        note = self.model.get(key)
        if note is None or (key != self.active_key and (self.rename_active() is False or self.flush_pending() is False)):
            return False
        self.tabs.blockSignals(True)
        try:
            index = self._tab_index(key)
            if index < 0:
                index = self.tabs.addTab(note.title)
                self.tabs.setTabData(index, key)
            self.tabs.setTabToolTip(index, note.title + '\nЗакрыть вкладку — заметка останется в списке')
            self.tabs.setCurrentIndex(index)
        finally:
            self.tabs.blockSignals(False)
        return self._activate(key)

    def rename_active(self):
        if not getattr(self, '_live_ready', False):
            return super().rename_active()
        if self.active_key is None or self._loading_editor:
            return True
        note = self.model.get(self.active_key)
        if note is None:
            return
        try:
            changed = self.model.rename(self.active_key, self.title_edit.text())
        except ValueError as exc:
            self.title_edit.setText(note.title)
            self.demo_status.setText('●  Название не сохранено: ' + str(exc))
            return False
        except (RuntimeError, OSError) as exc:
            self.demo_status.setText('●  Название пока не сохранено: ' + str(exc))
            return False
        index = self._tab_index(self.active_key)
        if index >= 0:
            self.tabs.setTabText(index, changed.title)
            self.tabs.setTabToolTip(index, changed.title)
        self._refresh_list()
        return True

    def _on_text_changed(self):
        super()._on_text_changed()
        if getattr(self, '_live_ready', False) and self.active_key is not None:
            self._autosave.start()
            self.demo_status.setText(ui_text('●  TEST MODE · автосохранение через 1 секунду'))

    def _mark_saved(self):
        if getattr(self, '_live_ready', False):
            self.flush_pending()
        else:
            super()._mark_saved()

    def flush_pending(self):
        if not getattr(self, '_live_ready', False):
            return True
        self._autosave.stop()
        saved = self.model.flush()
        self.demo_status.setText(ui_text(
            '●  TEST MODE · сохранено в тестовом профиле' if saved else
            '●  ВНИМАНИЕ · изменения пока не сохранены; не закрывайте приложение'
        ))
        return saved

    def _on_notes_changed(self):
        if not self._live_ready or self.model.local_change:
            return
        self.model.reload()
        # Preserve the typed text, cursor and the selected note on reload.
        current = self.active_key
        self.tabs.blockSignals(True)
        try:
            for i in range(self.tabs.count() - 1, -1, -1):
                key = self.tabs.tabData(i)
                note = self.model.get(key)
                if note is None:
                    self.tabs.removeTab(i)
                else:
                    self.tabs.setTabText(i, note.title)
        finally:
            self.tabs.blockSignals(False)
        self._refresh_list()
        if current is not None and self.model.get(current) is None:
            self._activate_remaining_tab()

    def _on_external_content_updated(self, key, content):
        if not self._live_ready or key not in self.model._notes or key in self.model._dirty:
            return
        note = self.model._notes[key]
        note.content = content
        if key == self.active_key and not self.text_edit.hasFocus():
            self._loading_editor = True
            self.text_edit.setPlainText(content)
            self._loading_editor = False
            self._update_count(content)
        self._refresh_list()

    def closeEvent(self, event):
        if self.flush_pending() is False:
            event.ignore()
            return
        super().closeEvent(event)
