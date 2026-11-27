"""Inspector checklist editing through the shared controller and undo journal."""
from copy import deepcopy
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QHBoxLayout
from .modals import setup_modal, action, label


class ChecklistManager(QDialog):
    def __init__(self, task, controller, parent=None):
        super().__init__(parent)
        self.task_id = task.id
        self.controller = controller
        self.expected = task.updated_at.isoformat()
        self.original = deepcopy(task.subtasks)
        body = setup_modal(self, 'Чек-лист задачи', 'check', 520, 440)
        body.addWidget(label('Двойной щелчок — изменить текст. Отметки выполнения сохраняются.', 'v4Hint'))
        self.items = QListWidget()
        for entry in self.original:
            item = QListWidgetItem(entry['text'], self.items)
            item.setData(Qt.ItemDataRole.UserRole, deepcopy(entry))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if entry.get('completed') else Qt.CheckState.Unchecked)
        body.addWidget(self.items, 1)
        self.error = label('', 'v4Hint')
        self.error.setWordWrap(True)
        body.addWidget(self.error)
        buttons = QHBoxLayout()
        buttons.addWidget(action('Переименовать', self.rename))
        buttons.addWidget(action('Убрать пункт', self.remove))
        body.addWidget(action('Удалить весь чек-лист', self.clear_all))
        buttons.addStretch()
        buttons.addWidget(action('Отмена', self.reject))
        buttons.addWidget(action('Сохранить', self.save, 'v4Primary'))
        body.addLayout(buttons)

    def rename(self):
        item = self.items.currentItem()
        if item is not None:
            self.items.editItem(item)

    def clear_all(self):
        from PyQt6.QtWidgets import QMessageBox
        if QMessageBox.question(self,'Удалить чек-лист','Удалить все пункты чек-листа? Изменение сохранится по кнопке «Сохранить» и доступно в Undo.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.items.clear()

    def remove(self):
        row = self.items.currentRow()
        if row >= 0:
            self.items.takeItem(row)

    def save(self):
        # End inline editing before reading values.
        self.items.clearFocus()
        result = []
        for i in range(self.items.count()):
            item = self.items.item(i)
            text = item.text().strip()
            if not text:
                self.error.setText('Название пункта не должно быть пустым.')
                return False
            entry = deepcopy(item.data(Qt.ItemDataRole.UserRole))
            entry.update(text=text, completed=item.checkState() == Qt.CheckState.Checked)
            result.append(entry)
        if result == self.original:
            self.accept()
            return True
        if not self.controller.handle_update_subtasks(
            self.task_id, result, expected_updated_at=self.expected
        ):
            self.error.setText(self.controller.last_error or 'Задача недоступна; изменения не сохранены.')
            return False
        self.accept()
        return True
