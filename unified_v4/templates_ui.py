"""Approved template UI hooked to existing events in isolated Unified V4 TEST.

No direct database access and no new business operations: all writes go via
pre-existing events.action_*_template handlers of the TEST TaskTimer controller.
The separate visual_templates_v4 preview remains completely unchanged.
"""
from __future__ import annotations
from unified_v4.profile_mode import ui_text

from unified_v4.runtime import dev_root_allowed

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QPushButton, QDialog

from tabs.events import events
from tabs.utils import get_app_dir
from visual_templates_v4.window import (
    TemplateManagerPreview, TemplateEditPreview, TemplateDeletePreview,
)
from .template_data_adapter import convert_template_rows


def _assert_test_only():
    if not dev_root_allowed(Path(__file__).resolve().parents[1]):
        raise RuntimeError('Templates V4 integration is restricted to TaskTimer-4-DEV.')
    from .profile_mode import working,check_directory
    if working():check_directory(get_app_dir());return
    if Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox':
        raise RuntimeError('Unsafe TaskTimer profile: templates may be edited only in TEST sandbox.')


def _replace_captions(host, replacements):
    """Change only DEMO/TEST badges; retain every approved layout and style."""
    for widget in host.findChildren(QLabel):
        current = widget.text()
        if current in replacements:
            widget.setText(ui_text(replacements[current]))
    from visual_v4_chrome.close_button import V4ChromeCloseButton
    for button in host.findChildren(V4ChromeCloseButton):
        button.setToolTip('Закрыть окно шаблонов')


class V4TemplateEditor(TemplateEditPreview):
    """Approved template editor with TEST-specific captions."""
    def __init__(self, template=None, parent=None):
        super().__init__(template, parent)
        _replace_captions(self, {
            'VISUAL DEMO': 'TEST MODE',
            'Значения изменятся только внутри демонстрационного окна.':
                'Действие применяется к шаблонам тестового профиля TaskTimer.',
        })
        self.error_line.setText(ui_text('Сохранение выполнит существующий обработчик TaskTimer TEST.'))
        self.btn_save.setText('Сохранить')


class V4TemplateDelete(TemplateDeletePreview):
    """Approved confirmation adapted for changes to TEST-only templates."""
    def __init__(self, name, parent=None):
        super().__init__(name, parent)
        _replace_captions(self, {
            'Удалить шаблон из демонстрационного списка?':
                'Удалить шаблон из тестового профиля?',
            f'«{name}» будет удалён только из текущего предпросмотра.\n'
            'Шаблоны TaskTimer и база данных не изменятся.':
                f'«{name}» будет удалён из базы тестового профиля.\n'
                'Действие можно отменить через общую историю Undo.',
        })
        for button in self.findChildren(QPushButton):
            if button.text() == 'Удалить · ДЕМО':
                button.setText('Удалить')


class V4TemplateManagerDialog(TemplateManagerPreview):
    """One approved visual dialog; real operations delegated to existing TEST events."""
    def __init__(self, get_templates_cb, parent=None):
        _assert_test_only()  # Gate before any service query or signal emission.
        if not callable(get_templates_cb):
            raise ValueError('Existing template-read callback is required.')
        self._get_templates_cb = get_templates_cb
        self._owner = parent
        super().__init__()
        # A modal window, no background mutation. Keep frameless visual design.
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.records = convert_template_rows(self._get_templates_cb())
        _replace_captions(self, {
            'Быстрые заготовки для создания задач · только визуальный прототип':
                'Быстрые заготовки для создания задач · тестовый профиль',
            'VISUAL DEMO': 'TEST MODE',
            'Изменения не затрагивают существующие шаблоны':
                'Все операции выполняются только в TaskTimer_TestSandbox',
            'Предпросмотр: здесь не создаются реальные задачи и не запускаются таймеры.':
                'Шаблоны сохраняются через существующие обработчики TEST. Таймеры не запускаются.',
        })
        self.status.setText(ui_text('TEST MODE · данные только из тестового профиля TaskTimer'))
        self.refresh_items()
        events.templates_changed.connect(self._on_templates_changed)
        self.finished.connect(self._disconnect_signal)

    def _disconnect_signal(self, *_):
        try:
            events.templates_changed.disconnect(self._on_templates_changed)
        except (RuntimeError, TypeError):
            pass

    def refresh_items(self, *args, preferred_key=None):
        super().refresh_items(*args, preferred_key=preferred_key)
        self.count_label.setText(ui_text(f'{len(self.records)} шаблонов · TEST'))

    def _on_templates_changed(self):
        _assert_test_only()
        current = self._find_selected()
        self.records = convert_template_rows(self._get_templates_cb())
        self.refresh_items(preferred_key=current.key if current else None)

    def add_template(self):
        _assert_test_only()
        editor = V4TemplateEditor(parent=self)
        if editor.exec() != QDialog.DialogCode.Accepted or editor.result_template is None:
            return
        item = editor.result_template
        events.action_add_template.emit(item.name, item.task, float(item.hours), item.color)
        self.search.clear()
        self._on_templates_changed()
        self.status.setText(ui_text('TEST MODE · шаблон сохранён через существующий обработчик'))

    def edit_template(self):
        _assert_test_only()
        selected = self._find_selected()
        if selected is None:
            return
        editor = V4TemplateEditor(selected, self)
        if editor.exec() != QDialog.DialogCode.Accepted or editor.result_template is None:
            return
        item = editor.result_template
        events.action_edit_template.emit(int(selected.key), item.name, item.task, float(item.hours), item.color)
        self._on_templates_changed()
        self.status.setText(ui_text('TEST MODE · шаблон обновлён через существующий обработчик'))

    def delete_template(self):
        _assert_test_only()
        selected = self._find_selected()
        if selected is None:
            return
        confirmation = V4TemplateDelete(selected.name, self)
        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return
        events.action_delete_template.emit(int(selected.key))
        self._on_templates_changed()
        self.status.setText(ui_text('TEST MODE · шаблон удалён через существующий обработчик'))
