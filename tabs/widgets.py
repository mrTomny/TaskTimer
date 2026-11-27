#widgets.py


from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame,
                             QTextEdit, QListWidget, QListWidgetItem,
                             QLineEdit, QPushButton, QLabel, QMenu,
                             QInputDialog, QFileDialog)
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QFont, QTextCharFormat, QTextListFormat
from tabs.events import events


class PlainPasteTextEdit(QTextEdit):
    def insertFromMimeData(self, source):
        if source.hasText():
            self.insertPlainText(source.text())
        else:
            super().insertFromMimeData(source)

class TaskDetailsWidget(QWidget):
    def __init__(self, parent=None): # УБРАЛИ task_repo
        super().__init__(parent)
        self.current_task = None
        
        self.notes_timer = QTimer(self)
        self.notes_timer.setSingleShot(True)
        self.notes_timer.timeout.connect(self._save_notes)
        
        self.setup_ui()
        
    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self._notes_expanded = False

        # === ЧЕК-ЛИСТ ===
        self.checklist_panel = QFrame()
        self.checklist_panel.setObjectName("checklistPanel")

        checklist_layout = QVBoxLayout(self.checklist_panel)
        checklist_layout.setContentsMargins(12, 10, 12, 10)
        checklist_layout.setSpacing(8)

        checklist_header = QHBoxLayout()
        checklist_header.setSpacing(6)

        self.subtasks_label = QLabel("⭐  Чек-лист")
        self.subtasks_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))

        self.subtasks_count = QLabel("(0/0)")
        self.subtasks_count.setFont(QFont("Segoe UI", 10))

        checklist_header.addWidget(self.subtasks_label)
        checklist_header.addWidget(self.subtasks_count)
        checklist_header.addStretch()

        self.btn_add_subtask = QPushButton("+")
        self.btn_add_subtask.setFixedSize(30, 30)
        self.btn_add_subtask.setToolTip("Добавить пункт")
        self.btn_add_subtask.clicked.connect(self.add_subtask)
        checklist_header.addWidget(self.btn_add_subtask)

        self.btn_subtask_menu = QPushButton("⋮")
        self.btn_subtask_menu.setFixedSize(30, 30)
        self.btn_subtask_menu.setToolTip("Меню чек-листа")
        self.btn_subtask_menu.clicked.connect(self.show_subtasks_toolbar_menu)
        checklist_header.addWidget(self.btn_subtask_menu)

        checklist_layout.addLayout(checklist_header)

        self.subtasks_list = QListWidget()
        self.subtasks_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.subtasks_list.customContextMenuRequested.connect(self.show_subtasks_menu)
        self.subtasks_list.itemChanged.connect(self._save_subtasks)
        self.subtasks_list.setSpacing(2)
        checklist_layout.addWidget(self.subtasks_list, 1)

        add_subtask_layout = QHBoxLayout()
        add_subtask_layout.setSpacing(6)

        self.subtask_input = QLineEdit()
        self.subtask_input.setPlaceholderText("Добавить шаг (Enter)...")
        self.subtask_input.returnPressed.connect(self.add_subtask)

        add_subtask_layout.addWidget(self.subtask_input, 1)
        checklist_layout.addLayout(add_subtask_layout)

        # === ЗАМЕТКИ ===
        self.notes_panel = QFrame()
        self.notes_panel.setObjectName("notesPanel")

        notes_layout = QVBoxLayout(self.notes_panel)
        notes_layout.setContentsMargins(12, 10, 12, 10)
        notes_layout.setSpacing(8)

        notes_header = QHBoxLayout()
        notes_header.setSpacing(6)

        self.notes_label = QLabel("▤  Заметки")
        self.notes_label.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        notes_header.addWidget(self.notes_label)
        notes_header.addStretch()

        self.btn_notes_more = QPushButton("⋯")
        self.btn_notes_more.setFixedSize(30, 30)
        self.btn_notes_more.setToolTip("Дополнительные действия")
        self.btn_notes_more.clicked.connect(self.show_notes_menu)
        notes_header.addWidget(self.btn_notes_more)

        notes_layout.addLayout(notes_header)

        notes_toolbar = QHBoxLayout()
        notes_toolbar.setSpacing(4)

        self.btn_note_bold = QPushButton("B")
        self.btn_note_bold.setToolTip("Жирный")
        self.btn_note_bold.setFixedSize(30, 28)
        self.btn_note_bold.clicked.connect(self.toggle_note_bold)

        self.btn_note_italic = QPushButton("I")
        self.btn_note_italic.setToolTip("Курсив")
        self.btn_note_italic.setFixedSize(30, 28)
        self.btn_note_italic.clicked.connect(self.toggle_note_italic)

        self.btn_note_underline = QPushButton("U")
        self.btn_note_underline.setToolTip("Подчёркнутый")
        self.btn_note_underline.setFixedSize(30, 28)
        self.btn_note_underline.clicked.connect(self.toggle_note_underline)

        self.btn_note_list = QPushButton("•")
        self.btn_note_list.setToolTip("Маркированный список")
        self.btn_note_list.setFixedSize(30, 28)
        self.btn_note_list.clicked.connect(self.insert_note_bullet)

        self.btn_note_link = QPushButton("↗")
        self.btn_note_link.setToolTip("Ссылка")
        self.btn_note_link.setFixedSize(30, 28)
        self.btn_note_link.clicked.connect(self.insert_note_link)

        self.btn_note_image = QPushButton("⌗")
        self.btn_note_image.setToolTip("Изображение")
        self.btn_note_image.setFixedSize(30, 28)
        self.btn_note_image.clicked.connect(self.insert_note_image)

        for button in (
            self.btn_note_bold,
            self.btn_note_italic,
            self.btn_note_underline,
            self.btn_note_list,
            self.btn_note_link,
            self.btn_note_image,
        ):
            notes_toolbar.addWidget(button)

        notes_toolbar.addStretch()

        self.btn_notes_expand = QPushButton("⛶")
        self.btn_notes_expand.setFixedSize(30, 28)
        self.btn_notes_expand.setToolTip("Развернуть заметки")
        self.btn_notes_expand.clicked.connect(self.toggle_notes_expand)
        notes_toolbar.addWidget(self.btn_notes_expand)

        notes_layout.addLayout(notes_toolbar)

        self.notes_edit = PlainPasteTextEdit()
        self.notes_edit.setAcceptRichText(True)
        self.notes_edit.setPlaceholderText("Добавьте заметку к задаче...")
        self.notes_edit.textChanged.connect(self._on_notes_changed)
        notes_layout.addWidget(self.notes_edit, 1)

        layout.addWidget(self.checklist_panel, 1)
        layout.addWidget(self.notes_panel, 1)

        self._update_subtasks_counter()
        
    def toggle_note_bold(self):
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Normal if self.notes_edit.fontWeight() == QFont.Weight.Bold else QFont.Weight.Bold)
        self.notes_edit.mergeCurrentCharFormat(fmt)
        self.notes_edit.setFocus()

    def toggle_note_italic(self):
        self.notes_edit.setFontItalic(not self.notes_edit.fontItalic())
        self.notes_edit.setFocus()

    def toggle_note_underline(self):
        self.notes_edit.setFontUnderline(not self.notes_edit.fontUnderline())
        self.notes_edit.setFocus()

    def insert_note_bullet(self):
        cursor = self.notes_edit.textCursor()
        cursor.createList(QTextListFormat.Style.ListDisc)
        self.notes_edit.setTextCursor(cursor)
        self.notes_edit.setFocus()

    def insert_note_link(self):
        cursor = self.notes_edit.textCursor()
        selected_text = cursor.selectedText()

        if not selected_text:
            return

        url, ok = QInputDialog.getText(self, "Добавить ссылку", "URL:")
        if not ok or not url.strip():
            return

        fmt = QTextCharFormat()
        fmt.setAnchor(True)
        fmt.setAnchorHref(url.strip())
        fmt.setForeground(self.notes_edit.palette().link())
        fmt.setFontUnderline(True)

        cursor.mergeCharFormat(fmt)
        self.notes_edit.setTextCursor(cursor)
        self.notes_edit.setFocus()

    def insert_note_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите изображение",
            "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.webp)"
        )

        if not path:
            return

        cursor = self.notes_edit.textCursor()
        cursor.insertImage(path)
        self.notes_edit.setTextCursor(cursor)
        self.notes_edit.setFocus()

    def toggle_notes_expand(self):
        self._notes_expanded = not self._notes_expanded
        self.checklist_panel.setVisible(not self._notes_expanded)
        self.btn_notes_expand.setText("⤢" if self._notes_expanded else "⛶")
        self.btn_notes_expand.setToolTip("Свернуть заметки" if self._notes_expanded else "Развернуть заметки")

    def _update_subtasks_counter(self):
        total = self.subtasks_list.count()
        completed = sum(
            1
            for i in range(total)
            if self.subtasks_list.item(i).checkState() == Qt.CheckState.Checked
        )
        self.subtasks_count.setText(f"({completed}/{total})")
        
    def _update_subtasks_counter(self):
        total = self.subtasks_list.count()
        completed = sum(
            1 for i in range(total)
            if self.subtasks_list.item(i).checkState() == Qt.CheckState.Checked
        )
        self.subtasks_count.setText(f"({completed}/{total})")

    def set_task(self, task):
        """Загружает данные задачи в виджет и обновляет UI"""
        self.current_task = task
        if not task:
            self.subtasks_list.clear()
            self.notes_edit.clear()
            self.setEnabled(False)
            return
            
        self.setEnabled(True)
        
        # Блокируем сигналы, чтобы заполнение списков не триггерило автосохранение
        self.subtasks_list.blockSignals(True)
        self.notes_edit.blockSignals(True)
        
        self.notes_edit.setHtml(getattr(task, 'notes', '') or '')
        
        self.subtasks_list.clear()
        subtasks = getattr(task, 'subtasks', [])
        for st in subtasks:
            item = QListWidgetItem(st.get('text', ''))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
            state = Qt.CheckState.Checked if st.get('completed', False) else Qt.CheckState.Unchecked
            item.setCheckState(state)
            self.subtasks_list.addItem(item)
            
        self.notes_edit.blockSignals(False)
        self.subtasks_list.blockSignals(False)

    def _on_notes_changed(self):
        # При каждом вводе символа таймер сбрасывается
        self.notes_timer.start(1000)

    def _save_notes(self):
        if not self.current_task: return
        new_notes = self.notes_edit.toHtml()
        if getattr(self.current_task, 'notes', '') != new_notes:
            self.current_task.notes = new_notes
            # Отправляем сигнал вместо прямого сохранения
            events.action_update_task_notes.emit(getattr(self.current_task, 'id', None), new_notes)

    def add_subtask(self):
        if not self.current_task: return
        text = self.subtask_input.text().strip()
        if not text: return
        
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
        item.setCheckState(Qt.CheckState.Unchecked)
        
        self.subtasks_list.blockSignals(True)
        self.subtasks_list.addItem(item)
        self.subtasks_list.blockSignals(False)
        
        self.subtask_input.clear()
        self._save_subtasks()
        self._update_subtasks_counter()

    def _save_subtasks(self):
        if not self.current_task: return
        
        new_subtasks = []
        for i in range(self.subtasks_list.count()):
            item = self.subtasks_list.item(i)
            new_subtasks.append({
                'text': item.text(),
                'completed': item.checkState() == Qt.CheckState.Checked
            })
            
        self.current_task.subtasks = new_subtasks
        # Отправляем сигнал вместо прямого сохранения
        events.action_update_subtasks.emit(getattr(self.current_task, 'id', None), new_subtasks)
        self._update_subtasks_counter()
        self._update_subtasks_counter()
        
    def show_subtasks_toolbar_menu(self):
        menu = QMenu(self)
        selected = self.subtasks_list.currentItem()
        delete_action = menu.addAction("Удалить выбранный пункт")
        delete_action.setEnabled(selected is not None)
        action = menu.exec(self.btn_subtask_menu.mapToGlobal(self.btn_subtask_menu.rect().bottomLeft()))
        if action == delete_action and selected:
            self.subtasks_list.takeItem(self.subtasks_list.row(selected))
            self._save_subtasks()
            self._update_subtasks_counter()

    def show_notes_menu(self):
        menu = QMenu(self)
        clear_action = menu.addAction("Очистить заметки")
        select_action = menu.addAction("Выделить всё")
        action = menu.exec(self.btn_notes_more.mapToGlobal(self.btn_notes_more.rect().bottomLeft()))
        if action == clear_action:
            self.notes_edit.clear()
            self.notes_edit.setFocus()
        elif action == select_action:
            self.notes_edit.selectAll()
        
    def show_subtasks_menu(self, pos):
        item = self.subtasks_list.itemAt(pos)
        if not item: return
        
        menu = QMenu(self)
        del_action = menu.addAction("Удалить подзадачу")
        action = menu.exec(self.subtasks_list.mapToGlobal(pos))
        
        if action == del_action:
            self.subtasks_list.takeItem(self.subtasks_list.row(item))
            self._save_subtasks()