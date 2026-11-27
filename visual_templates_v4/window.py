"""Standalone visual preview of TaskTimer 4.0 template management.

Only local in-memory demo records are used. No TaskTimer imports, database,
controller, timers, cloud, application configuration, or profile access.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PyQt6.QtCore import Qt, QPoint, QPointF, QRectF, QSize, QTimer
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QDoubleSpinBox,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from visual_v4_chrome.close_button import V4ChromeCloseButton
from .demo_data import COLORS, DEMO_TEMPLATES, DemoTemplate, as_duration, search_templates, with_updates
from .theme import STYLE

MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def txt(value: str, obj: str | None = None, *, wrap=False) -> QLabel:
    lbl = QLabel(value)
    if obj:
        lbl.setObjectName(obj)
    lbl.setWordWrap(wrap)
    if wrap:
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


def button(label: str, slot, obj: str | None = None) -> QPushButton:
    control = QPushButton(label)
    if obj:
        control.setObjectName(obj)
    control.clicked.connect(slot)
    return control


class CopperTitleBar(QWidget):
    """Compact copper header with the approved logo, no duplicate navigation."""
    def __init__(self, window: QDialog, caption: str):
        super().__init__(window)
        self.host = window
        self.caption = caption
        self.setFixedHeight(52)
        self._origin = None
        self.close_button = V4ChromeCloseButton(
            window.reject, parent=self, tooltip='Закрыть демо-окно')
        self.close_button.setFixedSize(32, 30)

    def resizeEvent(self, event):
        self.close_button.move(max(4, self.width() - 42), 10)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        g = QLinearGradient(0, 0, w, 0)
        for at, color in ((0.0, '#13141B'), (0.61, '#20171A'),
                          (0.84, '#98502E'), (1.0, '#181820')):
            g.setColorAt(at, QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(1, 1, w - 2, 49), 10, 10)
        p.setBrush(QColor(197, 102, 57, 104))
        p.drawPolygon(QPolygonF([QPointF(w * .68, 1), QPointF(w * .88, 1),
                                  QPointF(w * .78, 49), QPointF(w * .60, 49)]))
        p.setPen(QPen(QColor('#ECAC78'), 1))
        p.drawLine(QPointF(w * .76, 1), QPointF(w * .64, 48))
        p.setPen(QPen(QColor('#6B483D'), 1))
        p.drawLine(1, 51, w - 1, 51)
        pix = QPixmap(str(MARK))
        if not pix.isNull():
            p.drawPixmap(13, 8, 34, 34, pix)
        else:
            p.setPen(QColor('#EFB17E'))
            p.setFont(QFont('Segoe UI', 18, QFont.Weight.Bold))
            p.drawText(QRectF(12, 8, 36, 34), Qt.AlignmentFlag.AlignCenter, 'T')
        p.setPen(QColor('#F3F1F2'))
        p.setFont(QFont('Segoe UI', 14, QFont.Weight.Bold))
        p.drawText(QRectF(56, 4, max(0, w - 110), 44),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.caption)
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.globalPosition().toPoint() - self.host.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.host.move(event.globalPosition().toPoint() - self._origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._origin = None
        super().mouseReleaseEvent(event)


class PreviewDialog(QDialog):
    """Isolated frameless root that never touches original application state."""
    def __init__(self, caption: str, width: int, height: int, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(STYLE)
        self.resize(width, height)
        self.setMinimumSize(width - 70, height - 65)
        root = QVBoxLayout(self)
        root.setContentsMargins(7, 7, 7, 7)
        root.setSpacing(0)
        self.shell = QFrame(self)
        self.shell.setObjectName('shell')
        shell_layout = QVBoxLayout(self.shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        self.titlebar = CopperTitleBar(self, caption)
        shell_layout.addWidget(self.titlebar)
        self.inner = QWidget(self.shell)
        self.inner.setObjectName('content')
        self.body = QVBoxLayout(self.inner)
        self.body.setContentsMargins(14, 12, 14, 12)
        self.body.setSpacing(9)
        shell_layout.addWidget(self.inner, 1)
        root.addWidget(self.shell)


class TemplateEditPreview(PreviewDialog):
    """Add/edit sample in local RAM; no real add/edit TaskTimer events."""
    def __init__(self, template: DemoTemplate | None = None, parent=None):
        super().__init__('Настройка шаблона · V4', 560, 420, parent)
        self.setMinimumSize(490, 355)
        self.source = template
        self.result_template = None
        heading = QHBoxLayout()
        heading.addWidget(txt('Редактирование шаблона' if template else 'Новый шаблон', 'headline'), 1)
        heading.addWidget(txt('VISUAL DEMO', 'demoBadge'))
        self.body.addLayout(heading)
        self.body.addWidget(txt('Значения изменятся только внутри демонстрационного окна.', 'hint'))

        box = QFrame()
        box.setObjectName('surface')
        form = QVBoxLayout(box)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(9)
        self.name_input = QLineEdit(template.name if template else '')
        self.name_input.setPlaceholderText('Например: Плановое обновление 1С')
        self.task_input = QLineEdit(template.task if template else '')
        self.task_input.setPlaceholderText('Суть задачи по умолчанию')
        self.hours_input = QDoubleSpinBox()
        self.hours_input.setRange(0.0, 999.0)
        self.hours_input.setDecimals(1)
        self.hours_input.setSingleStep(.5)
        self.hours_input.setSuffix(' ч')
        self.hours_input.setValue(template.hours if template else 1.0)
        self.color_input = QComboBox()
        for name, color in COLORS:
            self.color_input.addItem(name, color)
        if template:
            idx = self.color_input.findData(template.color)
            self.color_input.setCurrentIndex(max(0, idx))

        for caption, widget in (
            ('НАЗВАНИЕ ШАБЛОНА', self.name_input),
            ('СУТЬ ЗАДАЧИ', self.task_input),
            ('ОЦЕНКА ВРЕМЕНИ · ИЗ ИСХОДНОГО ШАБЛОНА', self.hours_input),
            ('ЦВЕТ ТЕГА', self.color_input),
        ):
            form.addWidget(txt(caption, 'section'))
            form.addWidget(widget)
        self.body.addWidget(box, 1)
        self.error_line = txt('Все изменения — демонстрационные, без сохранения в TaskTimer.', 'hint')
        self.error_line.setWordWrap(True)
        self.body.addWidget(self.error_line)
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(button('Отмена', self.reject))
        self.btn_save = button('Сохранить · ДЕМО', self._accept_sample, 'primary')
        actions.addWidget(self.btn_save)
        self.body.addLayout(actions)
        self.name_input.textChanged.connect(self._update_submit)
        self._update_submit()

    def _update_submit(self):
        self.btn_save.setEnabled(bool(self.name_input.text().strip()))

    def _accept_sample(self):
        name = self.name_input.text().strip()
        if not name:
            return
        chosen = self.color_input.currentText()
        color = str(self.color_input.currentData() or '')
        self.result_template = DemoTemplate(
            key=self.source.key if self.source else 0,
            name=name,
            task=self.task_input.text().strip(),
            hours=self.hours_input.value(),
            color_name=chosen,
            color=color,
        )
        self.accept()


class TemplateDeletePreview(PreviewDialog):
    def __init__(self, name: str, parent=None):
        super().__init__('Удаление шаблона · V4', 495, 226, parent)
        self.setMinimumSize(450, 220)
        self.body.addWidget(txt('Удалить шаблон из демонстрационного списка?', 'title'))
        description = txt(f'«{name}» будет удалён только из текущего предпросмотра.\n'
                          'Шаблоны TaskTimer и база данных не изменятся.', 'hint', wrap=True)
        self.body.addWidget(description)
        self.body.addStretch(1)
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(button('Отмена', self.reject))
        actions.addWidget(button('Удалить · ДЕМО', self.accept, 'danger'))
        self.body.addLayout(actions)


class TemplateManagerPreview(PreviewDialog):
    def __init__(self):
        super().__init__('TaskTimer 4.0  |  TOMNY LABS', 870, 570)
        self.setMinimumSize(730, 500)
        self.records = list(DEMO_TEMPLATES)
        self.next_key = max(r.key for r in self.records) + 1
        head = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(2)
        heading.addWidget(txt('Управление шаблонами задач', 'headline'))
        heading.addWidget(txt('Быстрые заготовки для создания задач · только визуальный прототип', 'meta'))
        head.addLayout(heading, 1)
        head.addWidget(txt('VISUAL DEMO', 'demoBadge'))
        self.body.addLayout(head)

        metrics = QHBoxLayout()
        self.count_label = txt('7 шаблонов', 'copperValue')
        metrics.addWidget(self.count_label)
        metrics.addStretch()
        metrics.addWidget(txt('Изменения не затрагивают существующие шаблоны', 'meta'))
        self.body.addLayout(metrics)

        main = QHBoxLayout()
        main.setSpacing(9)
        self.list_panel = QFrame()
        self.list_panel.setObjectName('surface')
        left = QVBoxLayout(self.list_panel)
        left.setContentsMargins(10, 10, 10, 10)
        left.setSpacing(8)
        title = QHBoxLayout()
        title.addWidget(txt('Шаблоны', 'section'))
        title.addStretch()
        self.filter_counter = txt('', 'meta')
        title.addWidget(self.filter_counter)
        left.addLayout(title)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Поиск по названию или сути задачи…')
        self.search.setClearButtonEnabled(True)
        left.addWidget(self.search)
        self.items = QListWidget()
        self.items.setObjectName('templateList')
        self.items.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.items.setSpacing(1)
        left.addWidget(self.items, 1)
        main.addWidget(self.list_panel, 5)

        self.detail_panel = QFrame()
        self.detail_panel.setObjectName('details')
        right = QVBoxLayout(self.detail_panel)
        right.setContentsMargins(12, 12, 12, 12)
        right.setSpacing(9)
        right.addWidget(txt('ВЫБРАННЫЙ ШАБЛОН', 'section'))
        self.name_label = txt('', 'title', wrap=True)
        self.name_label.setMinimumHeight(32)
        right.addWidget(self.name_label)
        right.addWidget(txt('ЗАДАЧА ПО УМОЛЧАНИЮ', 'meta'))
        self.task_label = txt('', 'value', wrap=True)
        self.task_label.setMinimumHeight(62)
        right.addWidget(self.task_label)
        card = QFrame()
        card.setObjectName('raised')
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 8, 10, 8)
        card_layout.setSpacing(4)
        card_layout.addWidget(txt('ОЦЕНКА ВРЕМЕНИ', 'meta'))
        self.duration_label = txt('', 'copperValue')
        card_layout.addWidget(self.duration_label)
        right.addWidget(card)
        right.addWidget(txt('ЦВЕТ ТЕГА', 'meta'))
        color_row = QHBoxLayout()
        self.color_swatch = QLabel('●')
        self.color_swatch.setFixedWidth(18)
        color_row.addWidget(self.color_swatch)
        self.color_label = txt('', 'value')
        color_row.addWidget(self.color_label, 1)
        right.addLayout(color_row)
        right.addStretch(1)
        right.addWidget(txt('Предпросмотр: здесь не создаются реальные задачи и не запускаются таймеры.', 'hint', wrap=True))
        main.addWidget(self.detail_panel, 4)
        self.body.addLayout(main, 1)

        actions = QHBoxLayout()
        self.add_btn = button('＋ Добавить', self.add_template, 'primary')
        self.edit_btn = button('Изменить', self.edit_template)
        self.delete_btn = button('Удалить', self.delete_template, 'danger')
        actions.addWidget(self.add_btn)
        actions.addWidget(self.edit_btn)
        actions.addWidget(self.delete_btn)
        actions.addStretch()
        actions.addWidget(button('Закрыть', self.reject))
        self.body.addLayout(actions)
        footer = QFrame()
        footer.setObjectName('raised')
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(10, 4, 10, 4)
        self.status = txt('VISUAL DEMO · изменения существуют только до закрытия окна', 'statusLine')
        footer_layout.addWidget(self.status)
        self.body.addWidget(footer)

        self.search.textChanged.connect(self.refresh_items)
        self.items.currentItemChanged.connect(self._show_selection)
        self.refresh_items()

    def _find_selected(self):
        item = self.items.currentItem()
        if item is None:
            return None
        key = item.data(Qt.ItemDataRole.UserRole)
        return next((record for record in self.records if record.key == key), None)

    def refresh_items(self, *unused, preferred_key=None):
        previous = self._find_selected()
        old_key = preferred_key if preferred_key is not None else (previous.key if previous else None)
        shown = search_templates(self.records, self.search.text())
        self.items.blockSignals(True)
        self.items.clear()
        preferred_row = 0
        for pos, record in enumerate(shown):
            item = QListWidgetItem()
            item.setSizeHint(QSize(0, 64))
            item.setData(Qt.ItemDataRole.UserRole, record.key)
            item.setToolTip(f'{record.name}\n{record.task}\nОценка времени: {as_duration(record.hours)}')
            self.items.addItem(item)
            w = QWidget()
            layout = QVBoxLayout(w)
            layout.setContentsMargins(6, 5, 7, 5)
            layout.setSpacing(2)
            top = QHBoxLayout()
            top.setSpacing(6)
            icon = QLabel('●')
            icon.setFixedWidth(13)
            icon.setStyleSheet(f'color:{record.color or "#858A99"}; background:transparent;')
            top.addWidget(icon)
            name = txt(record.name, 'value')
            name.setToolTip(record.name)
            top.addWidget(name, 1)
            dur = txt(as_duration(record.hours), 'meta')
            top.addWidget(dur)
            layout.addLayout(top)
            task = txt(record.task, 'meta')
            task.setToolTip(record.task)
            layout.addWidget(task)
            self.items.setItemWidget(item, w)
            if record.key == old_key:
                preferred_row = pos
        self.items.blockSignals(False)
        if shown:
            self.items.setCurrentRow(preferred_row)
        else:
            self.items.setCurrentRow(-1)
        self.filter_counter.setText(f'{len(shown)} из {len(self.records)}')
        self.count_label.setText(f'{len(self.records)} шаблонов · ДЕМО')
        self._show_selection()

    def _show_selection(self, *unused):
        record = self._find_selected()
        active = record is not None
        self.edit_btn.setEnabled(active)
        self.delete_btn.setEnabled(active)
        if not active:
            self.name_label.setText('Нет выбранного шаблона')
            self.task_label.setText('Выбери запись слева')
            self.duration_label.setText('—')
            self.color_label.setText('—')
            self.color_swatch.setStyleSheet('color:#858A99; background:transparent;')
            return
        self.name_label.setText(record.name)
        self.task_label.setText(record.task or 'Не задана')
        self.duration_label.setText(as_duration(record.hours))
        self.color_label.setText(record.color_name)
        self.color_swatch.setStyleSheet(f'color:{record.color or "#858A99"}; background:transparent;')

    def add_template(self):
        editor = TemplateEditPreview(parent=self)
        if editor.exec() != QDialog.DialogCode.Accepted or editor.result_template is None:
            return
        record = replace(editor.result_template, key=self.next_key)
        self.next_key += 1
        self.records.append(record)
        self.search.clear()
        self.refresh_items(preferred_key=record.key)
        self.status.setText('ДЕМО: шаблон добавлен только в память текущего окна')

    def edit_template(self):
        source = self._find_selected()
        if source is None:
            return
        editor = TemplateEditPreview(source, self)
        if editor.exec() != QDialog.DialogCode.Accepted or editor.result_template is None:
            return
        self.records = [editor.result_template if item.key == source.key else item for item in self.records]
        self.search.clear()
        self.refresh_items(preferred_key=source.key)
        self.status.setText('ДЕМО: изменения шаблона существуют только до закрытия окна')

    def delete_template(self):
        source = self._find_selected()
        if source is None:
            return
        dialog = TemplateDeletePreview(source.name, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.records = [item for item in self.records if item.key != source.key]
        self.refresh_items()
        self.status.setText('ДЕМО: удаление не затронуло существующие шаблоны TaskTimer')
