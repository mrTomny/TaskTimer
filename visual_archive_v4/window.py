"""Independent, read-only Archive V4 composition for visual approval.

Unlike tabs.archive.ArchiveTab, this page never reads TaskTimer repository,
never changes archived tasks and never accesses a real profile.
"""
from __future__ import annotations
from pathlib import Path
from datetime import date, timedelta
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QLineEdit, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QVBoxLayout, QHBoxLayout,
    QAbstractItemView, QScrollArea, QSizeGrip, QSizePolicy,
)
from visual_v4_chrome.titlebar import MainV4TitleBar
from visual_prototype_v4.panels import NavigationRail
from .theme import P, STYLE
from .demo_data import RECORDS, ArchiveRecord, filter_records, spent_label, total_label

MARK = Path(__file__).resolve().parents[1] / 'visual_prototype_v4' / 'assets' / 'approved_mark.png'


def label(text: str, style: str = 'archiveMeta', *, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setWordWrap(wrap)
    return widget


def stack(gap: int = 6) -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setSpacing(gap)
    layout.setContentsMargins(0, 0, 0, 0)
    return layout


class Metric(QFrame):
    def __init__(self, title: str):
        super().__init__()
        self.setObjectName('archiveMetric')
        self.setFixedHeight(68)
        body = QVBoxLayout(self)
        body.setContentsMargins(14, 7, 12, 7)
        body.setSpacing(0)
        body.addWidget(label(title.upper(), 'archiveTiny'))
        self.value = label('—', 'archiveNumber')
        body.addWidget(self.value)


class ArchiveV4Window(QWidget):
    """RAM-only Archive. User interactions only change UI filters and selection."""
    def __init__(self, screen_size: str = 'compact'):
        super().__init__()
        self.setObjectName('archiveV4')
        self.setWindowTitle('TaskTimer 4.0 — Архив · VISUAL DEMO')
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setWindowIcon(QIcon(str(MARK)))
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(0, 0)
        self.setStyleSheet(STYLE)
        self.period = 0
        self._live_archive = False
        self._records = RECORDS
        self.selected_key: str | None = RECORDS[0].key
        self.visible_records: list[ArchiveRecord] = []
        self._build()
        self.set_period(0)
        self.resize(1672, 941) if screen_size == 'wide' else self.resize(1100, 720)
        self._reflow()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(6)
        self.titlebar = MainV4TitleBar(self, MARK)
        outer.addWidget(self.titlebar)
        main = QHBoxLayout()
        main.setContentsMargins(5, 0, 5, 0)
        main.setSpacing(8)
        self.rail = NavigationRail()
        self.rail.active = 5
        self.rail.choose = self._demo_navigate
        main.addWidget(self.rail)
        column = stack(8)
        main.addLayout(column, 1)
        outer.addLayout(main, 1)

        hero = QFrame(); hero.setObjectName('archiveHero'); hero.setFixedHeight(86)
        hero_row = QHBoxLayout(hero); hero_row.setContentsMargins(16, 10, 15, 10)
        title = stack(2)
        self.archive_eyebrow = label('ИСТОРИЯ ЗАВЕРШЁННЫХ ЭТАПОВ  /  VISUAL DEMO', 'archiveEyebrow')
        title.addWidget(self.archive_eyebrow)
        title.addWidget(label('Архив задач', 'archiveTitle'))
        title.addWidget(label('Закрытые этапы и затраченное время в одном представлении', 'archiveTiny'))
        hero_row.addLayout(title, 1)
        self.hero_count = label('Демонстрационные записи', 'archiveCopper')
        self.hero_count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        hero_row.addWidget(self.hero_count)
        column.addWidget(hero)

        stats = QHBoxLayout(); stats.setSpacing(8)
        self.stat_records = Metric('Записей в выборке')
        self.stat_clients = Metric('Клиентов')
        self.stat_hours = Metric('Затрачено времени')
        for item in (self.stat_records, self.stat_clients, self.stat_hours):
            stats.addWidget(item, 1)
        column.addLayout(stats)

        tools = QFrame(); tools.setObjectName('archivePanel'); tools.setFixedHeight(55)
        tools_row = QHBoxLayout(tools); tools_row.setContentsMargins(11, 8, 11, 8); tools_row.setSpacing(7)
        self.search = QLineEdit()
        self.search.setObjectName('archiveSearch')
        self.search.setPlaceholderText('Поиск по задаче, клиенту или дате…')
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._refresh)
        self.search.setMinimumWidth(100)
        tools_row.addWidget(self.search, 1)
        self.buttons: dict[int, QPushButton] = {}
        for period, text in ((0, 'Всё'), (7, '7 дней'), (30, '30 дней'), (90, '90 дней')):
            button = QPushButton(text)
            button.setObjectName('archiveFilter')
            button.setFixedHeight(32)
            button.setMinimumWidth(57 if period == 0 else 72)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, d=period: self.set_period(d))
            self.buttons[period] = button
            tools_row.addWidget(button)
        self.client = QComboBox()
        self.client.setObjectName('archiveClient')
        self.client.setMinimumWidth(145)
        self.client.setMaximumWidth(200)
        self.client.addItems(['Все клиенты', *sorted({r.client for r in RECORDS})])
        self.client.currentTextChanged.connect(self._refresh)
        tools_row.addWidget(self.client)
        column.addWidget(tools)

        split = QHBoxLayout(); split.setSpacing(8)
        list_panel = QFrame(); list_panel.setObjectName('archivePanel')
        list_column = QVBoxLayout(list_panel)
        list_column.setContentsMargins(10, 9, 10, 8)
        list_column.setSpacing(8)
        heading = QHBoxLayout(); heading.setSpacing(8)
        heading.addWidget(label('Записи архива', 'archiveHeading'))
        self.results = label('', 'archiveTiny')
        heading.addWidget(self.results)
        heading.addStretch(1)
        heading.addWidget(label('Новые → старые', 'archiveTiny'))
        list_column.addLayout(heading)
        self.table = QTableWidget()
        self.table.setObjectName('archiveTable')
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(('Дата', 'Клиент', 'Задача', 'Затрачено'))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(45)
        self.table.horizontalHeader().setObjectName('archiveHeader')
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Always-visible vertical bar shows that all demo records are reachable.
        # ScrollPerPixel makes mouse-wheel and touchpad scrolling predictable
        # when long task names increase individual row heights.
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.verticalScrollBar().setSingleStep(36)
        self.table.setSortingEnabled(False)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.setToolTip('VISUAL DEMO — записи не связаны с вашим архивом')
        list_column.addWidget(self.table, 1)
        self.empty = label('Записей по выбранным условиям нет', 'archiveMeta')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.empty.hide()
        list_column.addWidget(self.empty)
        split.addWidget(list_panel, 1)

        self.detail = QFrame(); self.detail.setObjectName('archiveDetail')
        self.detail.setMinimumWidth(285)
        self.detail.setMaximumWidth(395)
        detail_col = QVBoxLayout(self.detail)
        detail_col.setContentsMargins(13, 12, 10, 12)
        detail_col.setSpacing(6)
        # Cards and the entire client history can be scrolled independently
        # from the archive table; the informational footer stays visible.
        self.detail_scroll = QScrollArea(self.detail)
        self.detail_scroll.setObjectName('archiveDetailScroll')
        self.detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.detail_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.detail_scroll.verticalScrollBar().setSingleStep(36)
        self.detail_body = QWidget()
        self.detail_body.setObjectName('archiveDetailScrollBody')
        detail_content = QVBoxLayout(self.detail_body)
        detail_content.setContentsMargins(0, 0, 5, 3)
        detail_content.setSpacing(9)
        self.detail_eyebrow = label('ВЫБРАННАЯ ЗАПИСЬ  /  ДЕМО', 'archiveEyebrow')
        detail_content.addWidget(self.detail_eyebrow)
        self.detail_task = label('—', 'archiveHeading', wrap=True)
        self.detail_task.setMinimumHeight(45)
        detail_content.addWidget(self.detail_task)
        strip = QFrame(); strip.setFixedHeight(2)
        strip.setStyleSheet('background:#AD7758;border:0;border-radius:1px;')
        detail_content.addWidget(strip)
        self.detail_client = label('—')
        self.detail_date = label('—')
        for caption, data in (('КЛИЕНТ', self.detail_client), ('ДАТА ЗАКРЫТИЯ', self.detail_date)):
            card = QFrame(); card.setObjectName('archiveDetailCard')
            card_col = QVBoxLayout(card); card_col.setContentsMargins(11, 7, 11, 7); card_col.setSpacing(2)
            card_col.addWidget(label(caption, 'archiveTiny'))
            data.setWordWrap(True); card_col.addWidget(data)
            detail_content.addWidget(card)
        spent_card = QFrame(); spent_card.setObjectName('archiveDetailCard')
        # Avoid the observed font-descender clipping in the compact inspector.
        # Fixed margins + minimum value/card heights give Qt room to paint 20px.
        spent_card.setMinimumHeight(83)
        spent_col = QVBoxLayout(spent_card)
        spent_col.setContentsMargins(11, 9, 11, 9); spent_col.setSpacing(4)
        spent_col.addWidget(label('ЗАТРАЧЕНО НА ЭТАП', 'archiveTiny'))
        self.detail_spent = label('—', 'archiveNumber')
        self.detail_spent.setMinimumHeight(31)
        self.detail_spent.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        spent_col.addWidget(self.detail_spent)
        detail_content.addWidget(spent_card)
        detail_content.addSpacing(3)
        detail_content.addWidget(label('Другие записи клиента', 'archiveHeading'))
        self.client_history = label('', 'archiveMeta', wrap=True)
        self.client_history.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.client_history.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        detail_content.addWidget(self.client_history)
        detail_content.addStretch(1)
        self.detail_scroll.setWidget(self.detail_body)
        detail_col.addWidget(self.detail_scroll, 1)
        self.detail_readonly = label('Только визуальный просмотр · без изменения данных', 'archiveTiny', wrap=True)
        detail_col.addWidget(self.detail_readonly)
        split.addWidget(self.detail)
        column.addLayout(split, 1)

        footer = QFrame(); footer.setObjectName('archiveFooter'); footer.setFixedHeight(26)
        foot = QHBoxLayout(footer); foot.setContentsMargins(10, 2, 10, 2); foot.setSpacing(7)
        foot.addWidget(label('●', 'archiveCopper'))
        self.footer_status = label('VISUAL DEMO · только локальные записи · архив TaskTimer не подключён', 'archiveTiny')
        foot.addWidget(self.footer_status)
        foot.addStretch(1)
        self.footer_right = label('TOMNY LABS  /  ARCHIVE V4', 'archiveTiny')
        foot.addWidget(self.footer_right)
        column.addWidget(footer)

        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(15, 15)
        self.grip.setStyleSheet('background:transparent;')
        self._shortcuts = []
        for key, action in (('F11', self.toggle_max), ('Ctrl+1', lambda: self.set_size('compact')),
                            ('Ctrl+2', lambda: self.set_size('wide'))):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
            self._shortcuts.append(shortcut)

    def _demo_navigate(self, index: int):
        if index != 5:
            from PyQt6.QtWidgets import QToolTip
            QToolTip.showText(self.rail.mapToGlobal(self.rail.rect().center()),
                              'Это отдельный визуальный прототип Архива V4', self.rail)

    def set_period(self, period: int):
        if period not in self.buttons:
            raise ValueError('Unknown demo period')
        self.period = period
        for value, button in self.buttons.items():
            button.setObjectName('archiveFilterOn' if value == period else 'archiveFilter')
            button.style().unpolish(button)
            button.style().polish(button)
        self._refresh()

    def set_live_records(self, records, *, profile='TEST'):
        """Inject a read-only TEST-profile snapshot. Standalone remains demo."""
        if not self._live_archive:
            self.selected_key = None
        self._live_archive = True
        if profile not in ('TEST', 'WORK'):
            raise ValueError('Unknown archive profile')
        self._live_profile = profile
        self._records = tuple(records)
        mode = 'TEST MODE' if profile == 'TEST' else 'WORK'
        self.setWindowTitle('TaskTimer 4.0 — Архив · ' + mode)
        self.archive_eyebrow.setText('ИСТОРИЯ ЗАВЕРШЁННЫХ ЭТАПОВ  /  ' + mode)
        self.detail_eyebrow.setText('ВЫБРАННАЯ ЗАПИСЬ  /  ' + mode)
        self.detail_readonly.setText('Только чтение · данные тестового профиля' if profile == 'TEST' else 'Только чтение · данные рабочего профиля')
        self.footer_status.setText('TEST MODE · реальные записи тестовой базы · только чтение' if profile == 'TEST' else 'Архив рабочего профиля · только чтение')
        self.table.setToolTip('Записи из архива TaskTimer · только чтение')
        current_client = self.client.currentText()
        self.client.blockSignals(True)
        try:
            self.client.clear()
            self.client.addItems(['Все клиенты', *sorted({r.client for r in self._records})])
            if current_client != 'Все клиенты':
                index = self.client.findText(current_client)
                if index >= 0:
                    self.client.setCurrentIndex(index)
        finally:
            self.client.blockSignals(False)
        self._refresh()

    def _refresh(self, *args):
        # Both modes filter in memory; no database access in this widget.
        if self._live_archive:
            query = self.search.text().casefold().strip()
            client = self.client.currentText()
            cutoff = date.today() - timedelta(days=self.period - 1) if self.period else None
            self.visible_records = sorted((r for r in self._records if
                (cutoff is None or r.completed >= cutoff) and
                (client == 'Все клиенты' or r.client == client) and
                (not query or query in f'{r.task} {r.client} {r.completed:%d.%m.%Y}'.casefold())),
                key=lambda r: (r.completed, r.key), reverse=True)
        else:
            self.visible_records = filter_records(self.search.text(), self.period, self.client.currentText())
        self.stat_records.value.setText(str(len(self.visible_records)))
        self.stat_clients.value.setText(str(len({r.client for r in self.visible_records})))
        self.stat_hours.value.setText(total_label(sum(r.minutes for r in self.visible_records)))
        self.hero_count.setText(f'{len(self.visible_records)} записей · ' + (self._live_profile if self._live_archive else 'ДЕМО'))
        self.results.setText(f'· {len(self.visible_records)}')
        self.table.blockSignals(True)
        self.table.setUpdatesEnabled(False)
        try:
            self.table.setRowCount(len(self.visible_records))
            for row, record in enumerate(self.visible_records):
                columns = (record.completed.strftime('%d.%m.%Y'), record.client,
                           record.task, spent_label(record.minutes))
                for col, value in enumerate(columns):
                    item = QTableWidgetItem(value)
                    item.setToolTip(value)
                    item.setData(Qt.ItemDataRole.UserRole, record.key)
                    if col == 3:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.table.setItem(row, col, item)
            self.table.setColumnWidth(0, 108)
            self.table.setColumnWidth(1, 165)
            self.table.setColumnWidth(3, 115)
            keys = [record.key for record in self.visible_records]
            self.selected_key = self.selected_key if self.selected_key in keys else (keys[0] if keys else None)
            if self.selected_key:
                self.table.selectRow(keys.index(self.selected_key))
        finally:
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
        self.empty.setVisible(not bool(self.visible_records))
        self._show_selected()
        self._archive_row_layout_key = None  # content/filter changes invalidate row sizes
        self._reflow()

    def _selection_changed(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.visible_records):
            self.selected_key = self.visible_records[row].key
            self._show_selected()

    def _show_selected(self):
        record = next((r for r in self.visible_records if r.key == self.selected_key), None)
        self.detail_task.setText(record.task if record else 'Запись не выбрана')
        self.detail_client.setText(record.client if record else '—')
        self.detail_date.setText(record.completed.strftime('%d.%m.%Y') if record else '—')
        self.detail_spent.setText(spent_label(record.minutes) if record else '—')
        self.detail_task.setToolTip(record.task if record else '')
        self.detail_client.setToolTip(record.client if record else '')
        if not record:
            self.client_history.setText('Выберите запись из списка.')
            self.client_history.setToolTip('')
            self.detail_scroll.verticalScrollBar().setValue(0)
            return
        other = [r for r in self._records if r.client == record.client and r.key != record.key]
        # Show the complete client history: the inspector now scrolls.
        other = sorted(other, key=lambda r: r.completed, reverse=True)
        self.client_history.setText('\n\n'.join(
            f'{r.completed:%d.%m.%Y}  ·  {r.task}' for r in other
        ) if other else ('Других записей клиента нет.' if self._live_archive else 'Других записей в демонстрационном наборе нет.'))
        self.client_history.setToolTip(self.client_history.text())
        self.client_history.updateGeometry()
        self.detail_body.adjustSize()
        # Selection changes should begin at the top of the new record.
        self.detail_scroll.verticalScrollBar().setValue(0)

    def _reflow(self):
        if not hasattr(self, 'detail'):
            return
        # Only Unified V4 explicitly hides BOTH independent chrome widgets.
        # Preserve the previously approved standalone Archive presentation.
        embedded = self.titlebar.isHidden() and self.rail.isHidden()
        compact = self.width() < (1010 if embedded else 960)
        self.detail.setVisible(not compact)
        self.footer_right.setVisible(self.width() >= 1210)
        self.client.setMaximumWidth(145 if self.width() < 1280 else 200)
        self._update_readable_rows(embedded)

    def _update_readable_rows(self, embedded: bool):
        # In the Unified compact host the fixed one-line columns were cutting
        # off task names. Allow two/three readable lines and retain full-text
        # tooltips. The table remains non-editable and horizontally scroll-free.
        if self.table.property('readableEmbedded') != embedded:
            self.table.setProperty('readableEmbedded', embedded)
            self.table.setWordWrap(embedded)
            for widget in (self.table, self.table.horizontalHeader(), self.client_history):
                widget.setProperty('readableEmbedded', embedded)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
            self.table.viewport().update()
        table_width = self.table.viewport().width()
        new_layout = (embedded, table_width, self.table.rowCount())
        # A wheel tick should not cause the layout to rebuild and lose its
        # current scroll position. Only recalculate when geometry/data change.
        if getattr(self, '_archive_row_layout_key', None) == new_layout:
            return
        self._archive_row_layout_key = new_layout
        previous_scroll = self.table.verticalScrollBar().value()
        self.table.setColumnWidth(0, 96 if embedded else 108)
        self.table.setColumnWidth(1, 138 if embedded else 165)
        self.table.setColumnWidth(3, 100 if embedded else 115)
        if embedded:
            self.table.resizeRowsToContents()
            for row in range(self.table.rowCount()):
                # 56-72 logical pixels: up to three text lines at 14px.
                self.table.setRowHeight(row, max(56, min(72, self.table.rowHeight(row))))
        else:
            for row in range(self.table.rowCount()):
                self.table.setRowHeight(row, 45)
        self.table.verticalScrollBar().setValue(previous_scroll)

    def showEvent(self, event):
        super().showEvent(event)
        # The stack may hide chrome after construction; recalculate once Qt
        # has assigned the embedded page its final viewport dimensions.
        QTimer.singleShot(0, self._reflow)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'grip'):
            self.grip.move(max(0, self.width() - 18), max(0, self.height() - 18))
        self._reflow()

    def toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def set_size(self, size: str):
        self.showNormal()
        self.resize(1672, 941) if size == 'wide' else self.resize(1100, 720)
        self._reflow()
