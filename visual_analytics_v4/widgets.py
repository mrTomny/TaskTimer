"""Original hand-built analytics UI, not inherited from any TaskTimer window."""
from __future__ import annotations
from datetime import timedelta
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QEvent, pyqtSignal
from PyQt6.QtGui import QPainter, QPen, QFont, QColor, QPainterPath, QLinearGradient, QBrush, QPixmap, QFontMetrics
from PyQt6.QtWidgets import QWidget, QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QSizePolicy, QToolTip
from .theme import D
from .demo_data import DayRecord, TASKS, STATUS_NAMES, STATUS_COLORS, client_distribution, task_distribution, date_caption


def label(text: str, name: str = '', *, size: int|None=None, bold=False) -> QLabel:
    result=QLabel(text)
    if name: result.setObjectName(name)
    if size is not None or bold:
        font=QFont('Segoe UI')
        if size is not None: font.setPixelSize(size)
        if bold: font.setWeight(QFont.Weight.DemiBold)
        result.setFont(font)
    return result


def panel(title: str, subtitle: str = '', *, special=False) -> tuple[QFrame,QVBoxLayout]:
    frame=QFrame()
    frame.setObjectName('insight' if special else 'panel')
    column=QVBoxLayout(frame)
    column.setContentsMargins(14,10,14,11)
    column.setSpacing(7)
    row=QHBoxLayout();row.setSpacing(7)
    caption=label(title,'heading');row.addWidget(caption)
    row.addStretch(1)
    if subtitle:
        desc=label(subtitle,'tiny');row.addWidget(desc)
    column.addLayout(row)
    divider=QFrame();divider.setFixedHeight(1);divider.setStyleSheet('background:#3B3A47;border:none;')
    column.addWidget(divider)
    return frame,column




from visual_v4_chrome.titlebar import MainV4TitleBar


class WindowBar(MainV4TitleBar):
    """The same painted title bar as the approved Main V4."""
    pass


class NavRail(QFrame):
    def __init__(self):
        super().__init__();self.setObjectName('rail');self.setFixedWidth(53)
        col=QVBoxLayout(self);col.setContentsMargins(5,8,5,8);col.setSpacing(8)
        options=[('⌂','Рабочее пространство'),('✓','Задачи'),('◷','Таймер'),('▥','Аналитика'),('▦','Календарь'),('▤','Архив'),('✧','Хрона'),('⚙','Настройки')]
        for index,(symbol,title) in enumerate(options):
            button=QPushButton(symbol)
            button.setObjectName('navOn' if index==3 else 'navOff')
            button.setFixedSize(40,40)
            button.setToolTip('Аналитика 4.0 — демонстрация' if index==3 else f'{title}: не подключено в этом прототипе')
            button.setEnabled(index==3)
            col.addWidget(button)
        col.addStretch(1)
        ln=QFrame();ln.setFixedHeight(1);ln.setStyleSheet('background:#3D3944;')
        col.addWidget(ln)
        star=label('✦',size=18);star.setAlignment(Qt.AlignmentFlag.AlignCenter);star.setStyleSheet('color:#B483E2;')
        col.addWidget(star)


class MetricCard(QFrame):
    def __init__(self, title:str, color:str, icon:str):
        super().__init__();self.setObjectName('metric');self.color=color
        lay=QVBoxLayout(self);lay.setContentsMargins(12,7,10,7);lay.setSpacing(2)
        cap=QHBoxLayout();cap.setSpacing(5)
        label_title=label(title.upper(),'tiny');cap.addWidget(label_title);cap.addStretch(1)
        glyph=label(icon,size=14,bold=True);glyph.setStyleSheet(f'color:{color};');cap.addWidget(glyph)
        lay.addLayout(cap)
        middle=QHBoxLayout();middle.setSpacing(5)
        self.value=label('—',size=22,bold=True);self.value.setStyleSheet(f'color:{color};')
        middle.addWidget(self.value)
        self.note=label('','tiny');middle.addWidget(self.note);middle.addStretch(1)
        lay.addLayout(middle)

    def set_metric(self, value:str, note:str):
        self.value.setText(value);self.note.setText(note)


class TrendCanvas(QWidget):
    day_clicked=pyqtSignal(object)
    def __init__(self):
        super().__init__()
        self.rows:tuple[DayRecord,...]=()
        self.hover=-1;self.setMouseTracking(True)
        self.setMinimumHeight(154)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)

    def set_rows(self, rows:tuple[DayRecord,...]):
        self.rows=rows;self.hover=-1;self.update()

    def chart_rect(self):
        return QRectF(36,14,max(30,self.width()-49),max(40,self.height()-45))

    def _idx_at(self, px:float):
        bounds=self.chart_rect()
        if not self.rows or not bounds.left()-10<=px<=bounds.right()+10:return -1
        return max(0,min(len(self.rows)-1,round((px-bounds.left())/max(1,bounds.width())*(len(self.rows)-1))))

    def mouseMoveEvent(self,event):
        value=self._idx_at(event.position().x())
        if self.hover!=value:self.hover=value;self.update()
        if value>=0:
            item=self.rows[value]
            self.setToolTip(f'{date_caption(item.day)} · {item.minutes//60} ч {item.minutes%60:02} мин · закрыто {item.completed}')
        else:self.setToolTip('')
        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        self.hover=-1;self.update();super().leaveEvent(event)

    def mousePressEvent(self,event):
        idx=self._idx_at(event.position().x())
        if idx>=0:self.day_clicked.emit(self.rows[idx])
        super().mousePressEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=self.chart_rect()
        base=p.font();base.setPixelSize(10);p.setFont(base)
        if not self.rows:
            p.setPen(QColor(D.dim));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Нет данных');p.end();return
        ceiling=max(60,max(d.minutes for d in self.rows)*1.2)
        for step in range(4):
            y=r.top()+step*r.height()/3
            p.setPen(QPen(QColor('#343640'),1,Qt.PenStyle.DashLine))
            p.drawLine(QPointF(r.left(),y),QPointF(r.right(),y))
            val=round(ceiling*(1-step/3)/60)
            p.setPen(QColor(D.subtle));p.drawText(QRectF(0,y-7,32,15),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,f'{val}ч')
        positions=[]
        for i,data in enumerate(self.rows):
            x=r.left()+r.width()*i/max(1,len(self.rows)-1)
            y=r.bottom()-(data.minutes/ceiling)*r.height()
            positions.append(QPointF(x,y))
        line=QPainterPath(positions[0]);[line.lineTo(point) for point in positions[1:]]
        area=QPainterPath(line);area.lineTo(r.bottomRight());area.lineTo(r.bottomLeft());area.closeSubpath()
        shade=QLinearGradient(0,r.top(),0,r.bottom());shade.setColorAt(0,QColor(241,163,102,90));shade.setColorAt(1,QColor(241,163,102,2))
        p.fillPath(area,QBrush(shade))
        p.setPen(QPen(QColor(D.copper),2.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));p.drawPath(line)
        for at in range(4):
            idx=round((len(self.rows)-1)*at/3)
            x=positions[idx].x()
            p.setPen(QColor(D.dim))
            align=(Qt.AlignmentFlag.AlignLeft if at==0 else Qt.AlignmentFlag.AlignRight if at==3 else Qt.AlignmentFlag.AlignHCenter)
            p.drawText(QRectF(x-43,r.bottom()+5,86,17),align,date_caption(self.rows[idx].day))
        if self.hover>=0:
            pt=positions[self.hover]
            p.setPen(QPen(QColor(D.copper),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(pt.x(),r.top()),QPointF(pt.x(),r.bottom()))
            p.setBrush(QColor(D.copper));p.setPen(QPen(QColor(D.bg),2));p.drawEllipse(pt,5,5)
            row=self.rows[self.hover]
            box=QRectF(max(r.left(),min(r.right()-100,pt.x()-50)),max(3,pt.y()-38),100,26)
            p.setBrush(QColor('#382B29'));p.setPen(QColor('#865C42'));p.drawRoundedRect(box,7,7)
            p.setPen(QColor(D.text));p.drawText(box,Qt.AlignmentFlag.AlignCenter,f'{row.minutes//60} ч {row.minutes%60:02} мин')
        p.end()


class HeatmapCanvas(QWidget):
    def __init__(self):
        super().__init__();self.rows:tuple[DayRecord,...]=();self.setMouseTracking(True)
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self._hit=[]

    def set_rows(self,rows:tuple[DayRecord,...]):
        # Last five weeks from the fixed fixture, not fabricated chart pixels.
        self.rows=rows[-35:];self.update()

    def mouseMoveEvent(self,event):
        hit=next((d for rect,d in self._hit if rect.contains(event.position())),None)
        self.setToolTip(f'{date_caption(hit.day)}: {hit.minutes//60} ч {hit.minutes%60:02} мин' if hit else '')
        super().mouseMoveEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._hit=[]
        if not self.rows:p.end();return
        left=28;top=21;gap=5
        w=max(9,(self.width()-left-10-6*gap)/7)
        h=max(10,(self.height()-top-7-4*gap)/5)
        for i,short in enumerate(['ПН','ВТ','СР','ЧТ','ПТ','СБ','ВС']):
            p.setPen(QColor(D.subtle));p.drawText(QRectF(left+i*(w+gap),1,w,15),Qt.AlignmentFlag.AlignHCenter,short)
        max_min=max(1,max(d.minutes for d in self.rows))
        for index,day in enumerate(self.rows):
            row,col=divmod(index,7)
            rect=QRectF(left+col*(w+gap),top+row*(h+gap),w,h)
            self._hit.append((rect,day))
            amount=day.minutes/max_min
            c=QColor('#30333C') if day.minutes==0 else QColor('#6F4435') if amount<.35 else QColor('#A86A46') if amount<.7 else QColor('#EBA36D')
            p.setBrush(c);p.setPen(QPen(QColor('#4C4244'),.7));p.drawRoundedRect(rect,4,4)
            if w>=25 and h>=17:
                f=p.font();f.setPixelSize(10);p.setFont(f)
                p.setPen(QColor('#FFEDDA') if day.minutes else QColor(D.subtle))
                p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(day.day.day))
        p.end()


class DonutCanvas(QWidget):
    def __init__(self):
        super().__init__();self.distribution=task_distribution()
        self.setMinimumHeight(85)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        size=max(60,min(self.height()-6,self.width()*.43,154));rect=QRectF(8,(self.height()-size)/2,size,size)
        total=max(1,sum(self.distribution.values()))
        arc=90*16
        p.setBrush(Qt.BrushStyle.NoBrush)
        for status,count in self.distribution.items():
            if count<=0:continue
            amount=round(count/total*360*16)
            p.setPen(QPen(QColor(STATUS_COLORS[status]),12,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            inner=rect.adjusted(8,8,-8,-8)
            p.drawArc(inner,arc,-amount);arc-=amount
        p.setPen(QColor(D.text))
        f=p.font();f.setPixelSize(22);f.setBold(True);p.setFont(f)
        p.drawText(rect.adjusted(0,0,0,-6),Qt.AlignmentFlag.AlignCenter,str(total))
        f.setPixelSize(10);f.setBold(False);p.setFont(f);p.setPen(QColor(D.dim))
        p.drawText(rect.adjusted(0,31,0,0),Qt.AlignmentFlag.AlignCenter,'задач')
        x=rect.right()+16;y=max(3,(self.height()-len(STATUS_NAMES)*26)/2)
        for status,name in STATUS_NAMES.items():
            p.setBrush(QColor(STATUS_COLORS[status]));p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(x,y+7,7,7));p.setPen(QColor(D.dim));p.drawText(QRectF(x+13,y,100,22),Qt.AlignmentFlag.AlignVCenter,name)
            p.setPen(QColor(D.text));p.drawText(QRectF(self.width()-33,y,28,22),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,str(self.distribution[status]))
            y+=26
        p.end()


class ClientBars(QWidget):
    def __init__(self):
        super().__init__();self.clients=client_distribution()[:4]
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        maximum=max(1,max(t[1] for t in self.clients))
        spacing=max(22,self.height()/max(1,len(self.clients)))
        for index,(client,minutes) in enumerate(self.clients):
            y=index*spacing+1
            p.setPen(QColor(D.text));f=p.font();f.setPixelSize(11);p.setFont(f)
            p.drawText(QRectF(1,y,self.width()*.72,15),Qt.AlignmentFlag.AlignVCenter,client)
            p.setPen(QColor(D.dim));p.drawText(QRectF(self.width()-76,y,75,15),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,f'{minutes//60} ч {minutes%60:02}')
            bar=QRectF(1,y+17,max(20,self.width()-3),5)
            p.setBrush(QColor('#353640'));p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(bar,2,2)
            fill=QRectF(bar.left(),bar.top(),bar.width()*minutes/maximum,bar.height())
            g=QLinearGradient(fill.topLeft(),fill.topRight());g.setColorAt(0,QColor('#A96545'));g.setColorAt(1,QColor(D.copper))
            p.setBrush(QBrush(g));p.drawRoundedRect(fill,2,2)
        p.end()
