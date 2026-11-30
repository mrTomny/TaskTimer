"""Real, TEST-only V4 modal dialogs.

UI implemented with fresh Qt widgets; the task creation/editing data contract
is inherited from the application's BaseTaskDialog. No new persistence, timer
or scheduler is introduced here.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tabs import time_service
from PyQt6.QtCore import Qt, QDate, QRectF, QPointF, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QLinearGradient, QPolygonF, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from tabs.dialogs import BaseTaskDialog, TemplateManagerDialog
from tabs.themes import get_tag_colors
from visual_v4_chrome.close_button import V4ChromeCloseButton
from visual_prototype_v4.paintkit import icon as draw_icon
from visual_prototype_v4.design_tokens import C


STYLE = """
QFrame#v4ModalFrame { background-color:#0E1017; border:1px solid #B0774F; border-radius:14px; }
QFrame#modalPanel { background-color:#1B1C25; border:1px solid #403944; border-radius:11px; }
QFrame#modalRow { background-color:#22232D; border:1px solid #363641; border-radius:10px; }
QFrame#modalInfo { background-color:#211F2B; border:1px solid #4B3E4E; border-radius:10px; }
QLabel { border:none; background:transparent; color:#F5F2F3; font:13px 'Segoe UI'; }
QLabel#v4RowLabel { font:13px 'Segoe UI'; color:#F2F0F2; }
QLabel#v4Hint { font:12px 'Segoe UI'; color:#B8B9C3; }
QLabel#v4Strong { font:bold 17px 'Segoe UI'; color:#F5F2F3; }
QLabel#v4Meta { font:12px 'Segoe UI'; color:#F3A76D; }
QLineEdit,QComboBox,QListWidget {
  background-color:#11151E; color:#F5F2F3; border:1px solid #54505E;
  border-radius:8px; font:13px 'Segoe UI'; padding:6px 10px;
  selection-background-color:#855135;
}
QLineEdit:focus,QComboBox:focus,QListWidget:focus { border:1px solid #F4A464; }
QComboBox::drop-down { border:0; width:22px; }
QComboBox QAbstractItemView { background:#1E202B; color:#F5F2F3; selection-background-color:#855135; }
QListWidget::item { padding:4px; }
QPushButton { color:#F5F2F3; background:#252630; border:1px solid #58505C;
  border-radius:9px; padding:7px 13px; font:bold 12px 'Segoe UI'; min-height:25px; }
QPushButton:hover { background:#36303A; border-color:#D29A70; }
QPushButton:focus { border-color:#F4A464; }
QPushButton:disabled { color:#777783; background:#191B21; border-color:#393843; }
QPushButton#v4Primary { background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #A86B3D,stop:1 #663616);
  color:#FFF3E7; border:1px solid #EEA86D; }
QPushButton#v4Primary:hover { background:#B87C49; }
QPushButton#v4Violet { background:#4F315F; border:1px solid #AD7BE0; }
QCheckBox { color:#D6D0D9; font:12px 'Segoe UI'; spacing:7px; }
QCheckBox::indicator { width:17px; height:17px; }
QScrollArea { border:none; background:transparent; }
"""


# Deliberately scoped to the two compact dialogs. V4CloseDialog retains STYLE.
COMPACT_MODAL_STYLE = """
QFrame#modalRow { border-radius:8px; }
QFrame#modalPanel,QFrame#modalInfo { border-radius:9px; }
QLineEdit,QComboBox,QListWidget { padding:3px 7px; min-height:24px; }
QPushButton { padding:4px 8px; min-height:25px; border-radius:8px; }
QPushButton#v4Primary { color:#FFF3E7; }
QLabel#v4RowLabel { font:13px 'Segoe UI'; }
QLabel#v4Strong { font:bold 16px 'Segoe UI'; }
"""


class ModalTitle(QWidget):
    """Draws the same copper diagonal top-bar language as approved main V4."""

    def __init__(self, title, symbol='file', parent=None):
        super().__init__(parent)
        self.title = title
        self.symbol = symbol
        self._compact = False
        self.setFixedHeight(56)
        close = V4ChromeCloseButton(self.window().reject, parent=self)
        close.setFixedSize(32, 30)
        self._close = close
        self._drag_origin = None

    def use_compact_height(self):
        """A 48px title bar only for compact dialogs; close dialog is untouched."""
        self._compact = True
        self.setFixedHeight(48)
        self.updateGeometry()
        self.update()

    def resizeEvent(self, event):
        self._close.move(self.width()-44, (self.height()-30)//2 if self._compact else 11)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width()
        bar_bottom = 46 if self._compact else 54
        line_y = 47 if self._compact else 55
        gradient=QLinearGradient(0,0,w,0)
        gradient.setColorAt(0,QColor('#12131A'))
        gradient.setColorAt(.60,QColor('#1A161B'))
        gradient.setColorAt(.85,QColor('#9D5432'))
        gradient.setColorAt(1,QColor('#181721'))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(QRectF(1,1,w-2,bar_bottom),12,12)
        copper=QPolygonF([QPointF(w*.68,3),QPointF(w*.89,3),QPointF(w*.78,bar_bottom),QPointF(w*.59,bar_bottom)])
        p.setBrush(QColor(183,91,44,105));p.drawPolygon(copper)
        p.setPen(QPen(QColor('#F7AC72'),1));p.drawLine(QPointF(w*.77,1),QPointF(w*.65,bar_bottom-1))
        p.setPen(QPen(QColor('#6D4A3E'),1));p.drawLine(1,line_y,w-1,line_y)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#24202A'))
        p.drawRoundedRect(QRectF(9,6 if self._compact else 9,35 if self._compact else 39,35 if self._compact else 38),8,8)
        if self.symbol == 'brand':
            logo=Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'
            pix=QPixmap(str(logo))
            if not pix.isNull():p.drawPixmap(11,7 if self._compact else 10,33 if self._compact else 36,33 if self._compact else 36,pix)
            else:draw_icon(p,'file',17 if self._compact else 18,14 if self._compact else 18,19 if self._compact else 21,C.copper,2)
        else:
            draw_icon(p,self.symbol,17 if self._compact else 18,14 if self._compact else 18,19 if self._compact else 21,C.copper,2)
        p.setPen(QColor('#F5F2F3'))
        f=QFont('Segoe UI', 15,QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(53 if self._compact else 60,6 if self._compact else 10,max(0,w-108 if self._compact else w-115),34 if self._compact else 36),Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,self.title)
        p.end()

    def mousePressEvent(self, event):
        if event.button()==Qt.MouseButton.LeftButton:
            self._drag_origin=event.globalPosition().toPoint()-self.window().frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint()-self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_origin=None
        super().mouseReleaseEvent(event)


def setup_modal(dialog, title, symbol, width, height):
    dialog.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
    dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    dialog.setMinimumSize(width, height)
    dialog.resize(width, height)
    dialog.setStyleSheet(STYLE)
    root=QVBoxLayout(dialog)
    root.setContentsMargins(8,8,8,8)
    root.setSpacing(0)
    frame=QFrame(dialog)
    frame.setObjectName('v4ModalFrame')
    vertical=QVBoxLayout(frame)
    vertical.setContentsMargins(0,0,0,0)
    vertical.setSpacing(0)
    titlebar=ModalTitle(title,symbol,frame)
    vertical.addWidget(titlebar)
    content=QWidget(frame)
    content_layout=QVBoxLayout(content)
    content_layout.setContentsMargins(16,14,16,16)
    content_layout.setSpacing(10)
    vertical.addWidget(content,1)
    root.addWidget(frame)
    dialog._modal_title=titlebar
    dialog._modal_frame=frame
    return content_layout


def label(text, ident=None):
    w=QLabel(text)
    if ident:w.setObjectName(ident)
    return w


def action(text, slot, kind=None):
    btn=QPushButton(text)
    if kind:btn.setObjectName(kind)
    btn.clicked.connect(slot)
    return btn


def card(parent_layout, *, info=False, pad=10):
    box=QFrame()
    box.setObjectName('modalInfo' if info else 'modalPanel')
    layout=QVBoxLayout(box)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(6)
    parent_layout.addWidget(box)
    return layout


class V4CloseDialog(QDialog):
    """Result is 'quit', 'tray' or 'cancel'; no state changes within UI."""
    def __init__(self,parent=None,*,tray_available=True,unfinished=False):
        super().__init__(parent)
        self.choice='cancel'
        layout=setup_modal(self,'Закрытие TaskTimer','brand',574,252)
        panel=card(layout,info=True,pad=13)
        strong=label('Что сделать с TaskTimer?','v4Strong');panel.addWidget(strong)
        expl=label('Свернуть в трей и продолжить работу в фоне или закрыть приложение полностью?','v4Hint')
        expl.setWordWrap(True);panel.addWidget(expl)
        if unfinished:
            msg=label('Есть незавершённые задачи. При выходе таймеры и напоминания остановятся.','v4Meta')
            msg.setWordWrap(True);panel.addWidget(msg)
        buttons=QHBoxLayout();buttons.setSpacing(8)
        self.quit_button=action('Закрыть полностью',lambda:self._choose('quit'),'v4Primary')
        self.tray_button=action('Свернуть в трей',lambda:self._choose('tray'))
        self.tray_button.setEnabled(tray_available)
        self.cancel_button=action('Отмена',self.reject)
        buttons.addWidget(self.quit_button,2)
        buttons.addWidget(self.tray_button,2)
        buttons.addWidget(self.cancel_button,1)
        layout.addLayout(buttons)
        self.tray_button.setDefault(tray_available)

    def _choose(self,value):
        self.choice=value
        self.accept()


class _TemplateListManager(TemplateManagerDialog):
    # Upstream TemplateManagerDialog.load_templates refers to a non-existent
    # combo box; correct only the TEST V4 wrapper, without editing legacy code.
    def load_templates(self):
        self.list_widget.clear()
        for row in (self.get_templates_cb() if self.get_templates_cb else ()):
            if len(row) < 2:
                continue
            item=QListWidgetItem(str(row[1]))
            item.setData(Qt.ItemDataRole.UserRole,row)
            self.list_widget.addItem(item)


class V4TaskDialog(BaseTaskDialog):
    """Compact V4 form; BaseTaskDialog still owns data/validation/persistence."""

    def __init__(self, parent=None, title='Новый контракт', tz_offset=3,
                 get_templates_cb=None, theme_key=None):
        super().__init__(parent, title, tz_offset, get_templates_cb)
        self._editing = False
        root = setup_modal(self, title, 'file', 580, 475)
        self._modal_title.use_compact_height()
        self.setStyleSheet(STYLE + COMPACT_MODAL_STYLE)
        root.setContentsMargins(12, 8, 12, 9)
        root.setSpacing(6)

        self.template_combo = QComboBox()
        from PyQt6.QtWidgets import QListView,QAbstractItemView
        self.template_combo.setView(QListView())
        self.template_combo.setMaxVisibleItems(8)
        self.template_combo.view().setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.template_combo.view().setMinimumWidth(0)
        self.template_combo.view().setUniformItemSizes(True)
        self.template_combo.view().setTextElideMode(Qt.TextElideMode.ElideRight)
        self.template_combo.setMinimumHeight(29)
        self.btn_manage_templates = action('⚙', self.open_template_manager)
        self.btn_manage_templates.setFixedWidth(30)
        self.client_input = QLineEdit()
        self.client_input.setPlaceholderText('Введите имя клиента')
        self.task_input = QLineEdit()
        self.task_input.setPlaceholderText('Опишите задачу')
        self.date_input = QLineEdit()
        self.date_input.setPlaceholderText('ДД.ММ.ГГГГ')
        self.btn_calendar = action('▦', self.pick_date)
        self.btn_calendar.setFixedWidth(30)
        self.time_input = QComboBox()
        self.time_input.setEditable(True)
        self.time_input.lineEdit().setPlaceholderText('ЧЧ:ММ')
        for hour in range(24):
            for minute in (0, 30):
                self.time_input.addItem(f'{hour:02}:{minute:02}')
        suggested = time_service.now(self.tz_offset) + timedelta(hours=1)
        self.date_input.setText(suggested.strftime('%d.%m.%Y'))
        self.time_input.setCurrentText(suggested.strftime('%H:%M'))
        self.color_input = QComboBox()
        self.colors_map = get_tag_colors()
        for name, color in self.colors_map.items():
            self.color_input.addItem(name, color)

        self.subtasks_list = QListWidget()
        self.subtasks_list.setMinimumHeight(26)
        self.subtasks_list.setMaximumHeight(78)
        self.subtasks_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.subtasks_list.keyPressEvent = self.handle_list_keys
        self._empty_plan_label = label('Нет шагов плана', 'v4Hint')
        self._empty_plan_label.setMinimumHeight(20)
        self.subtask_input = QLineEdit()
        self.subtask_input.setPlaceholderText('Добавить шаг плана…')
        self.subtask_input.returnPressed.connect(self.add_subtask_from_dialog)
        self.btn_add_subtask = action('+', self.add_subtask_from_dialog)
        self.btn_add_subtask.setFixedWidth(30)

        fields = QVBoxLayout()
        fields.setSpacing(5)
        root.addLayout(fields)

        def row(icon_name, caption, control, extra=None):
            box = QFrame()
            box.setObjectName('modalRow')
            box.setMinimumHeight(38)
            horizontal = QHBoxLayout(box)
            horizontal.setContentsMargins(8, 2, 8, 2)
            horizontal.setSpacing(6)
            glyph = label(icon_name, 'v4Meta')
            glyph.setFixedWidth(17)
            heading = label(caption, 'v4RowLabel')
            heading.setFixedWidth(96)
            horizontal.addWidget(glyph)
            horizontal.addWidget(heading)
            horizontal.addWidget(control, 1)
            if extra is not None:
                horizontal.addWidget(extra)
            fields.addWidget(box)

        row('▱', 'Шаблон', self.template_combo, self.btn_manage_templates)
        row('♙', 'Клиент', self.client_input)
        row('☷', 'Суть задачи', self.task_input)

        # Keep the *original* date/time widgets and their parsing contract.
        deadline_controls = QWidget()
        deadline_row = QHBoxLayout(deadline_controls)
        deadline_row.setContentsMargins(0, 0, 0, 0)
        deadline_row.setSpacing(5)
        self.date_input.setMinimumWidth(88)
        self.time_input.setMinimumWidth(74)
        deadline_row.addWidget(self.date_input, 3)
        deadline_row.addWidget(self.btn_calendar)
        deadline_row.addWidget(self.time_input, 2)
        row('▦', 'Дедлайн', deadline_controls)
        row('◇', 'Цвет тега', self.color_input)

        plan = QFrame()
        plan.setObjectName('modalRow')
        plan_layout = QHBoxLayout(plan)
        plan_layout.setContentsMargins(8, 5, 8, 5)
        plan_layout.setSpacing(6)
        glyph = label('▤', 'v4Meta')
        glyph.setFixedWidth(17)
        heading = label('План', 'v4RowLabel')
        heading.setFixedWidth(96)
        plan_layout.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignTop)
        plan_layout.addWidget(heading, alignment=Qt.AlignmentFlag.AlignTop)
        plan_right = QVBoxLayout()
        plan_right.setSpacing(4)
        plan_right.addWidget(self._empty_plan_label)
        plan_right.addWidget(self.subtasks_list)
        add_row = QHBoxLayout()
        add_row.setSpacing(5)
        add_row.addWidget(self.subtask_input, 1)
        add_row.addWidget(self.btn_add_subtask)
        plan_right.addLayout(add_row)
        plan_layout.addLayout(plan_right, 1)
        fields.addWidget(plan)

        buttons = QHBoxLayout()
        buttons.setSpacing(7)
        self.btn_ok = action('Создать', self.validate_and_accept, 'v4Primary')
        self.btn_ok.setDefault(True)
        self.btn_quick = action('▷ Создать и начать', self.quick_start_accept)
        self.btn_cancel = action('Отмена', self.reject)
        for button in (self.btn_ok, self.btn_quick, self.btn_cancel):
            button.setMinimumHeight(34)
        buttons.addWidget(self.btn_ok, 1)
        buttons.addWidget(self.btn_quick, 2)
        buttons.addWidget(self.btn_cancel, 1)
        root.addLayout(buttons)

        model = self.subtasks_list.model()
        model.rowsInserted.connect(self._refresh_plan_height)
        model.rowsRemoved.connect(self._refresh_plan_height)
        model.modelReset.connect(self._refresh_plan_height)
        self._refresh_plan_height()
        self.load_templates()
        self.template_combo.currentIndexChanged.connect(self.apply_template)
        self.client_input.returnPressed.connect(self.validate_and_accept)
        self.task_input.returnPressed.connect(self.validate_and_accept)

    def load_templates(self):
        from PyQt6.QtCore import QSignalBlocker
        previous=self.template_combo.currentData()
        previous_id=previous[0] if previous else None
        blocker=QSignalBlocker(self.template_combo)
        self.template_combo.clear();self.template_combo.addItem('Без шаблона',None)
        selected=0
        for entry in (self.get_templates_cb() if self.get_templates_cb else ()):
            if len(entry)<5:continue
            self.template_combo.addItem(str(entry[1]),entry)
            self.template_combo.setItemData(self.template_combo.count()-1,str(entry[1]),Qt.ItemDataRole.ToolTipRole)
            if entry[0]==previous_id:selected=self.template_combo.count()-1
        self.template_combo.setCurrentIndex(selected)
        del blocker

    def _refresh_plan_height(self, *unused):
        """One-line empty state; internal scrolling as actual steps accumulate."""
        count = self.subtasks_list.count()
        self.subtasks_list.setVisible(count > 0)
        self._empty_plan_label.setVisible(count == 0)
        if count:
            row_height = self.subtasks_list.sizeHintForRow(0)
            row_height = max(23, row_height if row_height > 0 else 23)
            self.subtasks_list.setFixedHeight(min(78, 4 + count * row_height))
        else:
            # Reset fixed height when the list is later populated.
            self.subtasks_list.setMinimumHeight(26)
            self.subtasks_list.setMaximumHeight(78)

    def pick_date(self):
        """Use the approved V4 date selector, not the legacy red calendar."""
        from .secondary_ui import choose_v4_date
        chosen = choose_v4_date(self, self.date_input.text())
        if chosen:
            self.date_input.setText(chosen)

    def open_template_manager(self):
        # Approved V4 presentation. Existing controller/events own persistence.
        # The wrapper explicitly refuses to run outside TEST Sandbox / DEV.
        from .templates_ui import V4TemplateManagerDialog
        dlg = V4TemplateManagerDialog(self.get_templates_cb, parent=self)
        dlg.exec()
        self.load_templates()

    def set_task_data(self,task):
        self._editing = True
        self.btn_ok.setText('Сохранить')
        self.btn_quick.hide()
        # Upstream edit action does not persist subtasks. Show but disable them.
        for widget in (self.subtasks_list, self.subtask_input, self.btn_add_subtask):
            widget.setEnabled(False)
            widget.setToolTip('Изменяйте чек-лист через инспектор задачи.')
        self.client_input.setText(str(getattr(task, 'client', '') or ''))
        self.task_input.setText(str(getattr(task, 'task', '') or ''))
        dt = time_service.normalize_datetime(getattr(task, 'deadline', None),self.tz_offset)
        if isinstance(dt, datetime):
            self.date_input.setText(dt.strftime('%d.%m.%Y'))
            self.time_input.setCurrentText(dt.strftime('%H:%M'))
        colour = getattr(task, 'color', None)
        idx = self.color_input.findData(colour)
        if idx >= 0:
            self.color_input.setCurrentIndex(idx)
        self.subtasks_list.clear()
        for item in getattr(task, 'subtasks', []) or []:
            if not isinstance(item, dict):
                continue
            text = str(item.get('text', '')).strip()
            if not text:
                continue
            entry = QListWidgetItem(text)
            entry.setData(Qt.ItemDataRole.UserRole, dict(item))
            self.subtasks_list.addItem(entry)
        self._refresh_plan_height()

    def add_subtask_from_dialog(self):
        text = self.subtask_input.text().strip()
        if not text:
            return
        item = QListWidgetItem(text)
        item.setData(Qt.ItemDataRole.UserRole, {'text': text, 'done': False})
        self.subtasks_list.addItem(item)
        self.subtask_input.clear()
        self._refresh_plan_height()

    def get_subtasks_list(self):
        result = []
        for index in range(self.subtasks_list.count()):
            item = self.subtasks_list.item(index)
            original = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(original, dict):
                copy = dict(original)
                copy['text']=item.text()
                result.append(copy)
            else:
                result.append({'text': item.text(), 'done': False})
        return result

    def reject(self):
        self.start_immediately = False
        super().reject()


class V4ExpiredDialog(QDialog):
    """Compact deadline notification, retaining all original result codes."""
    # 1 = start; 3 = reschedule; 4 = one-hour snooze; 0 = silence;
    # 5 = complete; 6 = open Athena with a draft, not a live model request.
    def __init__(self, task, parent=None):
        super().__init__(parent)
        self.result_action = 0
        layout = setup_modal(self, 'Время вышло', 'clock', 550, 280)
        self._modal_title.use_compact_height()
        self.setStyleSheet(STYLE + COMPACT_MODAL_STYLE)
        layout.setContentsMargins(12, 8, 12, 10)
        layout.setSpacing(6)
        # Original toast auto-dismisses after 15 minutes; preserve that safety.
        QTimer.singleShot(15 * 60 * 1000,self.reject)

        context = card(layout, pad=8)
        name = str(getattr(task, 'task', '') or 'Без названия задачи')
        client = str(getattr(task, 'client', '') or 'Без клиента')
        name_label = label(name, 'v4Strong')
        name_label.setWordWrap(True)
        context.addWidget(name_label)
        deadline = time_service.normalize_datetime(getattr(task, 'deadline', None),getattr(parent,'tz_offset',3))
        when = deadline.strftime('%d.%m.%Y %H:%M') if isinstance(deadline, datetime) else 'Не указан'
        metadata = QHBoxLayout()
        metadata.setSpacing(8)
        client_label = label(f'Клиент: {client}', 'v4Hint')
        client_label.setWordWrap(True)
        when_label = label(f'Дедлайн: {when}', 'v4Meta')
        when_label.setWordWrap(True)
        metadata.addWidget(client_label, 3)
        metadata.addWidget(when_label, 2)
        context.addLayout(metadata)

        info = card(layout, info=True, pad=7)
        message = label('Срок выполнения задачи наступил. Что сделать дальше?')
        message.setWordWrap(True)
        info.addWidget(message)

        first = QHBoxLayout()
        first.setSpacing(6)
        first.addWidget(action('▷ В работу', lambda: self._choose(1), 'v4Primary'), 1)
        first.addWidget(action('✓ Завершить задачу', lambda: self._choose(5)), 1)
        first.addWidget(action('▦ Перенести', lambda: self._choose(3)), 1)
        layout.addLayout(first)
        second = QHBoxLayout()
        second.setSpacing(6)
        second.addWidget(action('◷ Через час', lambda: self._choose(4)), 1)
        ask = action('✧ Спросить Хрону', lambda: self._choose(6), 'v4Violet')
        ask.setToolTip('Открыть общий диалог Хроны с запросом по выбранной задаче.')
        second.addWidget(ask, 1)
        second.addWidget(action('Без звука', self.reject), 1)
        layout.addLayout(second)
        for row_layout in (first, second):
            for index in range(row_layout.count()):
                widget = row_layout.itemAt(index).widget()
                if widget is not None:
                    widget.setMinimumHeight(35)

    def _choose(self, value):
        self.result_action = value
        self.done(value)
