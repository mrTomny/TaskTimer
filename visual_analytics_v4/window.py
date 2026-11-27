"""New analytics-only composition; no imported Classic/Calendar/TaskTimer widgets."""
from __future__ import annotations
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence
from PyQt6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSizeGrip, QSizePolicy
from .theme import D, QSS
from .demo_data import TODAY, DAYS, PERIODS, format_duration, period_metrics, date_caption
from .widgets import label, panel, WindowBar, NavRail, MetricCard, TrendCanvas, HeatmapCanvas, DonutCanvas, ClientBars

MARK = Path(__file__).parent/'assets'/'approved_mark.png'


class AnalyticsV4Window(QWidget):
    """Isolated, read-only visual demo with deterministic in-memory values."""
    def __init__(self,screen_size='compact'):
        super().__init__()
        self.setWindowTitle('TaskTimer 4.0 — Аналитика · VISUAL DEMO')
        self.setWindowIcon(QIcon(str(MARK)))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        self.setMinimumSize(900,610)
        self.period=30
        self.selected_day=TODAY
        self.setStyleSheet(QSS)
        outer=QVBoxLayout(self);outer.setContentsMargins(5,5,5,5)
        root=QFrame();root.setObjectName('root');outer.addWidget(root)
        root_layout=QVBoxLayout(root);root_layout.setContentsMargins(5,5,5,5);root_layout.setSpacing(7)
        self.titlebar=WindowBar(self,MARK);root_layout.addWidget(self.titlebar)
        frame_row=QHBoxLayout();frame_row.setSpacing(8)
        self.nav=NavRail();frame_row.addWidget(self.nav)
        content=QVBoxLayout();content.setSpacing(8)
        frame_row.addLayout(content,1)
        root_layout.addLayout(frame_row,1)
        self.hero=self._make_hero();content.addWidget(self.hero)
        metrics=QHBoxLayout();metrics.setSpacing(8)
        self.kpi_time=MetricCard('Время в задачах',D.copper,'◷')
        self.kpi_done=MetricCard('Завершено',D.mint,'✓')
        self.kpi_active=MetricCard('Рабочие дни',D.blue,'▥')
        self.kpi_sessions=MetricCard('Сессии',D.amethyst,'✧')
        for item in [self.kpi_time,self.kpi_done,self.kpi_active,self.kpi_sessions]:
            item.setFixedHeight(73)
            metrics.addWidget(item,1)
        content.addLayout(metrics)
        dashboard=QHBoxLayout();dashboard.setSpacing(8)
        left=QVBoxLayout();left.setSpacing(8)
        trend_panel,trend_col=panel('Ритм работы','наведение — подробности, щелчок — выбор дня')
        self.trend=TrendCanvas();self.trend.day_clicked.connect(self.set_selected_day)
        trend_col.addWidget(self.trend,1)
        left.addWidget(trend_panel,6)
        heat_panel,heat_col=panel('Тепловая карта активности','одна ячейка = один день')
        self.heatmap=HeatmapCanvas();heat_col.addWidget(self.heatmap,1)
        legend=QHBoxLayout();legend.setSpacing(7)
        legend.addWidget(label('Меньше', 'tiny'))
        for swatch in ['#30333C','#6F4435','#A86A46','#EBA36D']:
            dot=QFrame();dot.setFixedSize(15,7);dot.setStyleSheet(f'background:{swatch};border-radius:3px;')
            legend.addWidget(dot)
        legend.addWidget(label('Больше', 'tiny'));legend.addStretch(1)
        heat_col.addLayout(legend)
        left.addWidget(heat_panel,4)
        dashboard.addLayout(left,2)
        right=QVBoxLayout();right.setSpacing(8)
        balance,balance_col=panel('Баланс задач','демонстрационный набор',special=True)
        self.donut=DonutCanvas();balance_col.addWidget(self.donut,1)
        self.summary=label('','small');self.summary.setWordWrap(True)
        balance_col.addWidget(self.summary)
        right.addWidget(balance,6)
        clients,clients_col=panel('Нагрузка по клиентам','время в задачах')
        self.client_bars=ClientBars();clients_col.addWidget(self.client_bars,1)
        right.addWidget(clients,4)
        dashboard.addLayout(right,1)
        content.addLayout(dashboard,1)
        self.dashboard=dashboard
        self._right=right
        self._left=left
        footer=QFrame();footer.setObjectName('footer');footer.setFixedHeight(25)
        foot=QHBoxLayout(footer);foot.setContentsMargins(9,1,9,1);foot.setSpacing(7)
        accent=label('●',size=9);accent.setStyleSheet(f'color:{D.copper};')
        foot.addWidget(accent)
        foot.addWidget(label('VISUAL DEMO · показатели не связаны с данными TaskTimer','tiny'))
        foot.addStretch(1)
        self.highlight=label('','tiny');foot.addWidget(self.highlight)
        foot.addWidget(label('TOMNY LABS  /  ANALYTICS V4','tiny'))
        content.addWidget(footer)
        self.grip=QSizeGrip(self);self.grip.setFixedSize(14,14);self.grip.setStyleSheet('background:transparent;')
        self._shortcuts()
        self.resize(1672,941) if screen_size=='wide' else self.resize(1100,720)
        self._refresh()
        self._reflow()

    def _make_hero(self):
        frame=QFrame();frame.setObjectName('hero');frame.setFixedHeight(80)
        lay=QVBoxLayout(frame);lay.setContentsMargins(14,9,13,9);lay.setSpacing(4)
        title=QHBoxLayout();title.setSpacing(12)
        left=QVBoxLayout();left.setSpacing(0)
        left.addWidget(label('ОБЗОР РЕЗУЛЬТАТОВ   /   VISUAL FIRST','eyebrow'))
        left.addWidget(label('Аналитика 4.0','big'))
        title.addLayout(left)
        title.addStretch(1)
        heading=label('Период:','small');title.addWidget(heading)
        self.period_buttons={}
        for name,count in [('7 дней',7),('30 дней',30),('90 дней',90)]:
            button=QPushButton(name)
            button.setFixedSize(74,28)
            button.clicked.connect(lambda checked=False,value=count:self.set_period(value))
            title.addWidget(button)
            self.period_buttons[count]=button
        lay.addLayout(title)
        bottom=QHBoxLayout();bottom.setSpacing(6)
        self.date_range=label('','small');bottom.addWidget(self.date_range)
        bottom.addStretch(1)
        self.peak=label('','small');bottom.addWidget(self.peak)
        lay.addLayout(bottom)
        return frame

    def _shortcuts(self):
        for key,handler in [('Ctrl+1',lambda:self.set_size('compact')),
                            ('Ctrl+2',lambda:self.set_size('wide')),
                            ('Ctrl+7',lambda:self.set_period(7)),
                            ('Ctrl+3',lambda:self.set_period(30)),
                            ('Ctrl+9',lambda:self.set_period(90)),
                            ('F11',self.toggle_max)]:
            shortcut=QShortcut(QKeySequence(key),self)
            shortcut.activated.connect(handler)

    def toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def set_size(self,kind):
        self.showNormal()
        self.resize(1672,941) if kind=='wide' else self.resize(1100,720)
        self._reflow()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.grip.move(self.width()-18,self.height()-18)
        self._reflow()

    def _reflow(self):
        if not hasattr(self,'kpi_time'):return
        narrow=self.width()<1020
        self.kpi_sessions.setVisible(not narrow)
        if hasattr(self,'highlight'):self.highlight.setVisible(self.width()>1190)
        # The approved compact 1100px composition keeps all three distinct panels.

    def set_period(self,days:int):
        if days not in PERIODS:raise ValueError('Unknown period')
        self.period=days
        self._refresh()

    def set_selected_day(self,row):
        self.selected_day=row.day
        self.highlight.setText(f'Выбран день: {date_caption(row.day)} · {format_duration(row.minutes)}')
        self.highlight.setToolTip(f'{date_caption(row.day)} · {format_duration(row.minutes)} · завершено {row.completed}')

    def _refresh(self):
        metrics=period_metrics(self.period)
        self.kpi_time.set_metric(metrics['total_label'],'ч : мин')
        self.kpi_done.set_metric(str(metrics['completed']),f'создано {metrics["created"]}')
        self.kpi_active.set_metric(f'{metrics["active_days"]}/{self.period}','с активностью')
        self.kpi_sessions.set_metric(str(metrics['sessions']),'рабочих отрезков')
        rows=metrics['daily']
        self.trend.set_rows(rows)
        self.heatmap.set_rows(rows)
        first,last=rows[0].day,rows[-1].day
        self.date_range.setText(f'{date_caption(first)} — {date_caption(last)} {last.year} · демонстрационные показатели')
        self.peak.setText(f'Пик: {date_caption(metrics["peak_date"])} · {format_duration(metrics["peak_minutes"])}')
        for value,button in self.period_buttons.items():
            button.setObjectName('active' if value==self.period else 'inactive')
            button.style().unpolish(button);button.style().polish(button)
        self.summary.setText(f'В среднем за активный день: {metrics["daily_average"]} · данные для визуальной оценки')
        if rows:self.set_selected_day(rows[-1])
