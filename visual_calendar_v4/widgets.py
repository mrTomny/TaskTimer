"""Calendar-exclusive Qt widgets. No Classic/old-V4 UI imports."""
from __future__ import annotations
import calendar
from datetime import date, timedelta
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QEvent, pyqtSignal
from PyQt6.QtGui import QPainter, QFont, QColor, QPen, QFontMetrics, QLinearGradient, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QGridLayout, QSizePolicy, QScrollArea, QLineEdit, QStackedWidget,
)
from .theme import P, FONT
from .demo_data import (
    DemoEvent, STATE_LABELS, STATE_COLORS, select_events, long_day, DEMO_TODAY
)


def label(text: str, name: str = "", *, size: int | None = None, bold: bool = False) -> QLabel:
    result = QLabel(text)
    if name:
        result.setObjectName(name)
    if size is not None or bold:
        font = QFont(FONT)
        if size is not None: font.setPixelSize(size)
        if bold: font.setWeight(QFont.Weight.DemiBold)
        result.setFont(font)
    return result


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        child = item.widget()
        if child:
            child.hide()
            child.setParent(None)
            child.deleteLater()
        elif item.layout():
            clear_layout(item.layout())




from visual_v4_chrome.titlebar import MainV4TitleBar


class WindowTitle(MainV4TitleBar):
    """The same painted title bar as the approved Main V4."""
    pass


class NavRail(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("rail")
        self.setFixedWidth(55)
        col = QVBoxLayout(self)
        col.setContentsMargins(6,9,6,9)
        col.setSpacing(8)
        items = (("⌂","Рабочая область"),("✓","Задачи"),("◷","Таймер"),("▥","Аналитика"),("▦","Календарь"),("▤","Архив"),("✧","Хрона"),("⚙","Настройки"))
        for i,(glyph,tip) in enumerate(items):
            btn=QPushButton(glyph)
            btn.setFixedSize(41,41)
            btn.setObjectName("railOn" if i==4 else "railOff")
            btn.setToolTip("Календарь 4.0 (демо)" if i==4 else f"{tip}: отдельный экран в разработке")
            btn.setEnabled(i==4)
            col.addWidget(btn)
        col.addStretch(1)
        sep=QFrame();sep.setFixedHeight(1);sep.setStyleSheet("background:#43414B;border:0")
        col.addWidget(sep)
        brand=label("T",size=15,bold=True)
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet("color:#F3A163;")
        col.addWidget(brand)


class Metric(QFrame):
    def __init__(self, cap:str, value:str, hint:str, accent:str):
        super().__init__()
        self.setObjectName("metric")
        col=QVBoxLayout(self)
        col.setContentsMargins(13,7,10,7)
        col.setSpacing(0)
        cap_label=label(cap.upper(),"sectionCap")
        col.addWidget(cap_label)
        row=QHBoxLayout();row.setContentsMargins(0,0,0,0)
        v=label(value,"number"); v.setStyleSheet(f"color:{accent};font-size:19px;font-weight:700;")
        row.addWidget(v)
        row.addSpacing(7)
        hint_label=label(hint,"tiny");hint_label.setWordWrap(True)
        row.addWidget(hint_label,1)
        col.addLayout(row)


class DayTile(QWidget):
    clicked = pyqtSignal(object)
    def __init__(self, day:date):
        super().__init__()
        self.day=day
        self.items: list[DemoEvent]=[]
        self.selected=False
        self.current_month=True
        self.setMinimumHeight(44)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, *, items:list[DemoEvent], selected:bool, current_month:bool):
        self.items=items;self.selected=selected;self.current_month=current_month
        title = f"{long_day(self.day)}. " + ("; ".join(x.title for x in items) or "Нет задач")
        self.setToolTip(title)
        self.update()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.clicked.emit(self.day)
        super().mousePressEvent(event)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        r=QRectF(1.4,1.4,max(2,w-2.8),max(2,h-2.8))
        grad=QLinearGradient(0,0,0,h)
        if self.selected:
            grad.setColorAt(0,QColor("#513429"));grad.setColorAt(1,QColor("#28232A"))
            edge=QColor(P.copper)
        else:
            grad.setColorAt(0,QColor("#282933" if self.current_month else "#1B1D26"))
            grad.setColorAt(1,QColor("#191C24" if self.current_month else "#161820"))
            edge=QColor("#4B4650" if self.current_month else "#292C35")
        p.setPen(QPen(edge,1.5 if self.selected else 1))
        p.setBrush(grad)
        p.drawRoundedRect(r,9,9)
        if self.selected:
            p.setPen(QPen(QColor("#F9C591"),2))
            p.drawLine(6,7,6,h-7)
        font=QFont(FONT);font.setPixelSize(13 if h>66 else 12)
        font.setWeight(QFont.Weight.DemiBold if self.selected else QFont.Weight.Medium)
        p.setFont(font)
        p.setPen(QColor(P.copper_bright if self.selected else (P.text if self.current_month else "#777E8A")))
        p.drawText(QRectF(12,6,max(1,w-22),21),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,str(self.day.day))
        if self.day==DEMO_TODAY:
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(P.copper));p.drawEllipse(QRectF(w-15,12,5,5))
        if not self.items: return
        small = h<=68
        y=31 if not small else 28
        fm=QFontMetrics(QFont(FONT,9))
        if small:
            if h>=49 and w>=78:
                item=self.items[0]
                p.setBrush(QColor(STATE_COLORS[item.state]));p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(QRectF(10,34,4,7),2,2)
                p.setFont(QFont(FONT,8))
                p.setPen(QColor(P.text if self.current_month else '#878A94'))
                reserve=12 if len(self.items)>1 else 0
                word=QFontMetrics(p.font()).elidedText(item.title,Qt.TextElideMode.ElideRight,max(8,w-23-reserve))
                p.drawText(QRectF(19,29,max(1,w-26-reserve),17),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,word)
                if len(self.items)>1:
                    p.setPen(QColor(P.copper));p.drawText(QRectF(w-19,30,16,17),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,f"+{len(self.items)-1}")
            else:
                for index,item in enumerate(self.items[:4]):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(STATE_COLORS[item.state]))
                    p.drawRoundedRect(QRectF(12+index*13,y,9,4),2,2)
            return
        p.setFont(QFont(FONT,9))
        for index,item in enumerate(self.items[:2]):
            yy=y+index*19
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(STATE_COLORS[item.state]))
            p.drawRoundedRect(QRectF(11, yy+5,4,7),2,2)
            p.setPen(QColor(P.text if self.current_month else "#878A94"))
            elided=QFontMetrics(p.font()).elidedText(item.title,Qt.TextElideMode.ElideRight,max(16,w-30))
            p.drawText(QRectF(20,yy,max(1,w-27),17),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,elided)
        if len(self.items)>2 and h>91:
            p.setPen(QColor(P.copper));p.drawText(QRectF(12,h-18,w-20,14),Qt.AlignmentFlag.AlignLeft,f"+{len(self.items)-2} ещё")


class MonthView(QWidget):
    selected = pyqtSignal(object)
    def __init__(self):
        super().__init__()
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(5)
        weekbar=QHBoxLayout()
        weekbar.setContentsMargins(2,0,2,0)
        weekbar.setSpacing(4)
        for day in ("ПН","ВТ","СР","ЧТ","ПТ","СБ","ВС"):
            b=label(day, "sectionCap");b.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if day in ("СБ","ВС"): b.setStyleSheet("color:#D39A85;font-weight:600")
            weekbar.addWidget(b,1)
        outer.addLayout(weekbar)
        grid=QGridLayout()
        grid.setContentsMargins(0,0,0,0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)
        self.cells=[]
        for i in range(42):
            tile=DayTile(DEMO_TODAY)
            tile.clicked.connect(self.selected.emit)
            self.cells.append(tile)
            grid.addWidget(tile,i//7,i%7)
            grid.setRowStretch(i//7,1)
        for c in range(7):grid.setColumnStretch(c,1)
        outer.addLayout(grid,1)

    def render_month(self,month:date,selected:date,events:list[DemoEvent]):
        start=date(month.year,month.month,1)
        monday=start-timedelta(days=start.weekday())
        for i,cell in enumerate(self.cells):
            day=monday+timedelta(days=i)
            cell.day=day
            cell.set_state(items=select_events(events,day=day),selected=day==selected,current_month=(day.month==month.month and day.year==month.year))


class WeekView(QWidget):
    selected=pyqtSignal(object)
    def __init__(self):
        super().__init__()
        self.row=QHBoxLayout(self)
        self.row.setContentsMargins(0,0,0,0)
        self.row.setSpacing(7)
    def render_week(self,selected:date,events:list[DemoEvent]):
        clear_layout(self.row)
        monday=selected-timedelta(days=selected.weekday())
        for offset in range(7):
            day=monday+timedelta(days=offset)
            panel=QFrame();panel.setObjectName("detail" if day==selected else "panel")
            col=QVBoxLayout(panel);col.setContentsMargins(7,11,7,8);col.setSpacing(6)
            week=("ПН","ВТ","СР","ЧТ","ПТ","СБ","ВС")[offset]
            cap=QPushButton(f"{week}  {day.day:02d}")
            cap.setObjectName("tabOn" if day==selected else "tabOff")
            cap.setMinimumHeight(35)
            cap.clicked.connect(lambda checked=False,d=day:self.selected.emit(d))
            col.addWidget(cap)
            for item in select_events(events,day=day):
                tag=label(item.time,size=10,bold=True)
                tag.setStyleSheet(f"color:{STATE_COLORS[item.state]};")
                title=label(item.title,size=11,bold=True)
                title.setWordWrap(True)
                col.addWidget(tag);col.addWidget(title)
                sep=QFrame();sep.setFixedHeight(1);sep.setStyleSheet("background:#34343D;border:0")
                col.addWidget(sep)
            if not select_events(events,day=day):
                empty=label("—","tiny");empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                col.addWidget(empty)
            col.addStretch(1)
            self.row.addWidget(panel,1)


class DayView(QWidget):
    def __init__(self):
        super().__init__()
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True)
        self.body=QWidget();self.col=QVBoxLayout(self.body)
        self.col.setContentsMargins(3,5,3,5);self.col.setSpacing(8)
        self.scroll.setWidget(self.body)
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.addWidget(self.scroll)
    def render_day(self,selected:date,events:list[DemoEvent]):
        clear_layout(self.col)
        items=select_events(events,day=selected)
        heading=label(long_day(selected).capitalize(),size=18,bold=True)
        self.col.addWidget(heading)
        self.col.addWidget(label("РАСПИСАНИЕ ДНЯ · ДЕМО", "sectionCap"))
        for item in items:
            item_row=QFrame();item_row.setObjectName("detail")
            row=QHBoxLayout(item_row);row.setContentsMargins(13,12,13,12)
            time=label(item.time,size=16,bold=True);time.setFixedWidth(65);row.addWidget(time)
            bar=QFrame();bar.setFixedWidth(3);bar.setStyleSheet(f"background:{STATE_COLORS[item.state]};border:0;border-radius:1px")
            row.addWidget(bar)
            detail=QVBoxLayout();detail.setSpacing(3)
            detail.addWidget(label(item.title,size=14,bold=True));detail.addWidget(label(item.client,"muted"))
            desc=label(item.detail,"muted");desc.setWordWrap(True);detail.addWidget(desc)
            row.addLayout(detail,1)
            self.col.addWidget(item_row)
        if not items:
            no=label("На выбранную дату демонстрационных задач нет.","muted")
            self.col.addWidget(no)
        self.col.addStretch(1)


class CalendarSurface(QFrame):
    selected=pyqtSignal(object)
    def __init__(self):
        super().__init__();self.setObjectName("panel")
        self.setMinimumWidth(350)
        col=QVBoxLayout(self)
        col.setContentsMargins(12,10,12,12);col.setSpacing(8)
        top=QHBoxLayout()
        top.addWidget(label("РАБОЧИЙ КАЛЕНДАРЬ", "sectionCap"))
        top.addStretch(1)
        self.count=label("", "muted");top.addWidget(self.count)
        col.addLayout(top)
        self.stack=QStackedWidget()
        self.month=MonthView();self.week=WeekView();self.day=DayView()
        self.month.selected.connect(self.selected.emit)
        self.week.selected.connect(self.selected.emit)
        for widget in (self.month,self.week,self.day): self.stack.addWidget(widget)
        col.addWidget(self.stack,1)

    def render(self,mode:str,month:date,selected:date,events:list[DemoEvent]):
        self.count.setText(f"{len(events)} записей · ДЕМО")
        if mode=="Месяц":
            self.month.render_month(month,selected,events);self.stack.setCurrentIndex(0)
        elif mode=="Неделя":
            self.week.render_week(selected,events);self.stack.setCurrentIndex(1)
        else:
            self.day.render_day(selected,events);self.stack.setCurrentIndex(2)


class EventCard(QFrame):
    def __init__(self,event:DemoEvent):
        super().__init__()
        self.setObjectName("panel")
        self.setStyleSheet(f"QFrame {{background:#1C202A;border:1px solid #3B3B45;border-left:3px solid {STATE_COLORS[event.state]};border-radius:9px;}} QLabel {{border:0;background:transparent;}}")
        col=QVBoxLayout(self);col.setContentsMargins(10,8,9,9);col.setSpacing(3)
        top=QHBoxLayout();top.setSpacing(5)
        left=label(event.time,size=11,bold=True)
        right=label(STATE_LABELS[event.state],size=10,bold=True)
        right.setStyleSheet(f"color:{STATE_COLORS[event.state]};border:0")
        top.addWidget(left);top.addStretch(1);top.addWidget(right);col.addLayout(top)
        title=label(event.title,size=12,bold=True);title.setWordWrap(True);col.addWidget(title)
        client=label(event.client,"muted");col.addWidget(client)


class DayInspector(QFrame):
    def __init__(self):
        super().__init__();self.setObjectName("detail")
        self.setMinimumWidth(230)
        col=QVBoxLayout(self);col.setContentsMargins(13,12,13,12);col.setSpacing(9)
        self.top=label("ВЫБРАННЫЙ ДЕНЬ", "sectionCap");col.addWidget(self.top)
        self.title=label("", "heading");self.title.setWordWrap(True);col.addWidget(self.title)
        self.subtitle=label("", "muted");col.addWidget(self.subtitle)
        sep=QFrame();sep.setFixedHeight(1);sep.setStyleSheet("background:#49414B;border:0")
        col.addWidget(sep)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True)
        self.holder=QWidget();self.items=QVBoxLayout(self.holder)
        self.items.setContentsMargins(0,0,0,0);self.items.setSpacing(7)
        self.scroll.setWidget(self.holder);col.addWidget(self.scroll,1)
        bottom=QFrame();bottom.setObjectName("upcoming")
        bcol=QVBoxLayout(bottom);bcol.setContentsMargins(10,9,10,9);bcol.setSpacing(3)
        bcol.addWidget(label("ОБЗОР ДНЯ", "sectionCap"))
        self.summary=label("", "muted");self.summary.setWordWrap(True)
        bcol.addWidget(self.summary)
        col.addWidget(bottom)

    def render(self,day:date,events:list[DemoEvent]):
        today=select_events(events,day=day)
        self.title.setText(long_day(day).capitalize())
        self.subtitle.setText(f"{len(today)} задач · локальные демоданные")
        clear_layout(self.items)
        for item in today:self.items.addWidget(EventCard(item))
        if not today:
            blank=label("На эту дату задач нет.","muted")
            blank.setWordWrap(True);self.items.addWidget(blank)
        self.items.addStretch(1)
        active=sum(x.state in ("active","due") for x in today)
        self.summary.setText(f"{active} требуют внимания.\nДанные демонстрационные; изменения в TaskTimer не вносятся.")
