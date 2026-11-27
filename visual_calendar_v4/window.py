"""Self-contained Calendar 4.0 Visual First window, independent from TaskTimer services."""
from __future__ import annotations
from datetime import date
from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QWidget,QFrame,QPushButton,QVBoxLayout,QHBoxLayout,QLineEdit,
    QSizeGrip,QSizePolicy,QApplication
)
from .theme import P, STYLE
from .demo_data import DEMO_TODAY, EVENTS, select_events, month_title, shift_month
from .widgets import label,WindowTitle,NavRail,Metric,CalendarSurface,DayInspector

ASSET = Path(__file__).parent / "assets" / "approved_mark.png"

class CalendarV4Window(QWidget):
    """Visual-only prototype. Never imports repository, timer or production UI."""
    def __init__(self, screen_size:str="compact"):
        super().__init__()
        self.setWindowTitle("TaskTimer 4.0 — Календарь · VISUAL DEMO")
        self.setWindowIcon(QIcon(str(ASSET)))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(865,600)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,True)
        self.month=DEMO_TODAY
        self.selected=DEMO_TODAY
        self.state="all"
        self.mode="Месяц"
        self.inspector_requested=True
        self.narrow_inspector_override=False

        outer=QVBoxLayout(self)
        outer.setContentsMargins(5,5,5,5)
        outer.setSpacing(6)
        self.root=QFrame();self.root.setObjectName("rootFrame")
        outer.addWidget(self.root)
        main=QVBoxLayout(self.root)
        main.setContentsMargins(5,5,5,5);main.setSpacing(7)
        self.titlebar=WindowTitle(self,ASSET);main.addWidget(self.titlebar)
        body=QHBoxLayout();body.setSpacing(8)
        self.rail=NavRail();body.addWidget(self.rail)
        content=QVBoxLayout();content.setSpacing(8)
        body.addLayout(content,1)
        main.addLayout(body,1)
        self.hero=self._build_hero();content.addWidget(self.hero)
        metrics=QHBoxLayout();metrics.setSpacing(7)
        self.metric_total=Metric("В этом месяце","—","задач по плану",P.copper)
        self.metric_active=Metric("В работе","—","активные сроки",P.blue)
        self.metric_due=Metric("Внимание","—","важные дедлайны",P.red)
        self.metric_done=Metric("Выполнено","—","закрытые задачи",P.green)
        for metric in (self.metric_total,self.metric_active,self.metric_due,self.metric_done):
            metrics.addWidget(metric,1)
            metric.setFixedHeight(59)
        content.addLayout(metrics)

        center=QHBoxLayout();center.setSpacing(8)
        self.calendar=CalendarSurface()
        self.calendar.selected.connect(self.choose_date)
        center.addWidget(self.calendar,1)
        self.detail=DayInspector();center.addWidget(self.detail)
        content.addLayout(center,1)
        self.bottom=self._build_footer();content.addWidget(self.bottom)
        self.grip=QSizeGrip(self);self.grip.setFixedSize(16,16)
        self.grip.setStyleSheet("background:transparent;")
        self._setup_shortcuts()
        self.resize(1672,941) if screen_size=="wide" else self.resize(1100,720)
        self._update_layout();self._render()

    def _build_hero(self):
        hero=QFrame();hero.setObjectName("hero")
        hero.setFixedHeight(104)
        col=QVBoxLayout(hero)
        col.setContentsMargins(17,9,13,9)
        col.setSpacing(5)
        first=QHBoxLayout();first.setSpacing(7)
        left=QVBoxLayout();left.setSpacing(1)
        left.addWidget(label("ПЛАНИРОВАНИЕ  /  VISUAL FIRST", "sectionCap"))
        self.month_heading=label("", "heroTitle")
        left.addWidget(self.month_heading)
        first.addLayout(left)
        first.addStretch(1)
        for text,callback,tip,width in (("‹",lambda:self.move_month(-1),"Предыдущий месяц",34),
                                          ("Сегодня",self.go_today,"К демонстрационной дате 03.11.2026",77),
                                          ("›",lambda:self.move_month(1),"Следующий месяц",34)):
            b=QPushButton(text);b.setFixedSize(width,31);b.setToolTip(tip)
            b.clicked.connect(callback);first.addWidget(b)
        col.addLayout(first)
        second=QHBoxLayout();second.setSpacing(6)
        self.search=QLineEdit()
        self.search.setPlaceholderText("Поиск по названию и клиенту…")
        self.search.setFixedHeight(30)
        self.search.setFixedWidth(254)
        self.search.textChanged.connect(self._render)
        second.addWidget(self.search)
        self.filter_buttons={}
        for text,value in (("Все","all"),("В работе","active"),("Готово","complete")):
            b=QPushButton(text);b.setFixedHeight(30)
            b.setObjectName("tabOn" if value==self.state else "tabOff")
            b.clicked.connect(lambda checked=False,s=value:self.set_state(s))
            self.filter_buttons[value]=b;second.addWidget(b)
        second.addStretch(1)
        self.mode_buttons={}
        for mode in ("Месяц","Неделя","День"):
            b=QPushButton(mode);b.setFixedHeight(30)
            b.setObjectName("tabOn" if mode==self.mode else "tabOff")
            b.clicked.connect(lambda checked=False,s=mode:self.set_mode(s))
            self.mode_buttons[mode]=b;second.addWidget(b)
        col.addLayout(second)
        return hero

    def _build_footer(self):
        footer=QFrame();footer.setObjectName("upcoming");footer.setFixedHeight(27)
        row=QHBoxLayout(footer);row.setContentsMargins(11,2,11,2);row.setSpacing(9)
        dot=label("●",size=10);dot.setStyleSheet(f"color:{P.copper}")
        row.addWidget(dot)
        row.addWidget(label("Сроки и задачи показаны на демонстрационных данных", "muted"))
        row.addStretch(1)
        self.inspector_button=QPushButton("Панель дня")
        self.inspector_button.setFixedHeight(23)
        self.inspector_button.setStyleSheet("QPushButton{background:#29242A;border:1px solid #675246;border-radius:7px;color:#EBC4A9;padding:2px 8px;font-size:10px;}")
        self.inspector_button.clicked.connect(self.toggle_inspector)
        row.addWidget(self.inspector_button)
        row.addWidget(label("TASKTIMER 4.0  ·  VISUAL DEMO","tiny"))
        return footer

    def _setup_shortcuts(self):
        for key,handler in (("Ctrl+1",lambda:self.set_size("compact")),
                            ("Ctrl+2",lambda:self.set_size("wide")),
                            ("Ctrl+I",self.toggle_inspector),
                            ("Alt+Left",lambda:self.move_month(-1)),
                            ("Alt+Right",lambda:self.move_month(1)),
                            ("F11",self.toggle_maximize)):
            sh=QShortcut(QKeySequence(key),self)
            sh.activated.connect(handler)

    def set_size(self,mode):
        self.showNormal()
        self.resize(1672,941) if mode=="wide" else self.resize(1100,720)
        self._update_layout()

    def toggle_maximize(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.grip.move(max(0,self.width()-20),max(0,self.height()-20))
        self._update_layout()

    def _update_layout(self):
        if not hasattr(self,"detail"):
            return
        width=self.width()
        compact=width<1300
        self.detail.setFixedWidth(285 if compact else 338)
        # Below 1000 px, hide the inspector by default; it is still toggleable.
        if width<1000:
            self.detail.setVisible(self.narrow_inspector_override)
        else:
            self.detail.setVisible(self.inspector_requested)
        self.inspector_button.setText("Скрыть панель дня" if self.detail.isVisible() else "Показать панель дня")
        if hasattr(self,"search"):
            self.search.setFixedWidth(205 if width<1000 else (230 if compact else 330))
        if hasattr(self,"metric_total"):
            self.metric_total.setVisible(width>910)
            self.metric_done.setVisible(width>1010)

    def toggle_inspector(self):
        if self.width()<1000:
            self.narrow_inspector_override=not self.narrow_inspector_override
            self.detail.setVisible(self.narrow_inspector_override)
        else:
            self.inspector_requested=not self.inspector_requested
            self.detail.setVisible(self.inspector_requested)
        self.inspector_button.setText("Скрыть панель дня" if self.detail.isVisible() else "Показать панель дня")

    def set_state(self,state:str):
        self.state=state
        for key,btn in self.filter_buttons.items():
            btn.setObjectName("tabOn" if key==state else "tabOff")
            btn.style().unpolish(btn);btn.style().polish(btn)
        self._render()

    def set_mode(self,mode:str):
        self.mode=mode
        for key,btn in self.mode_buttons.items():
            btn.setObjectName("tabOn" if key==mode else "tabOff")
            btn.style().unpolish(btn);btn.style().polish(btn)
        self._render()

    def choose_date(self,day:date):
        self.selected=day
        if self.month.year!=day.year or self.month.month!=day.month:self.month=day
        self._render()

    def move_month(self,amount:int):
        self.selected=shift_month(self.selected,amount)
        self.month=self.selected
        self._render()

    def go_today(self):
        self.selected=DEMO_TODAY;self.month=DEMO_TODAY
        self._render()

    def _render(self,*args):
        self.month_heading.setText(month_title(self.month))
        events=select_events(EVENTS,search=self.search.text(),state=self.state)
        month_items=[i for i in events if (i.day.year,i.day.month)==(self.month.year,self.month.month)]
        self._update_metric(self.metric_total,str(len(month_items)),"задач по плану",P.copper)
        self._update_metric(self.metric_active,str(sum(x.state=="active" for x in month_items)),"сейчас в работе",P.blue)
        self._update_metric(self.metric_due,str(sum(x.state=="due" for x in month_items)),"важные сроки",P.red)
        self._update_metric(self.metric_done,str(sum(x.state=="complete" for x in month_items)),"завершено",P.green)
        self.calendar.render(self.mode,self.month,self.selected,events)
        self.detail.render(self.selected,events)

    @staticmethod
    def _update_metric(panel,value,hint,color):
        # Metric has predictable label structure, no global state.
        value_label=panel.layout().itemAt(1).layout().itemAt(0).widget()
        hint_label=panel.layout().itemAt(1).layout().itemAt(2).widget()
        value_label.setText(value);hint_label.setText(hint)
