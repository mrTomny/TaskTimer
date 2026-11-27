"""Original Settings 4.0 UI pieces; never imports Classic or legacy settings."""
from __future__ import annotations
from PyQt6.QtCore import Qt, QRectF, QPointF, QSize
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QFont
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QAbstractButton, QVBoxLayout, QHBoxLayout,
    QPushButton, QSlider, QSizePolicy
)
from .theme import C


def label(text:str,role:str='muted',wrap:bool=False):
    item=QLabel(text)
    item.setObjectName(role)
    item.setWordWrap(wrap)
    item.setAlignment(Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter)
    return item


def _stroke(p,x1,y1,x2,y2):
    p.drawLine(QPointF(x1,y1),QPointF(x2,y2))

class RailGlyph(QAbstractButton):
    """Compact vector icons; disabled links cannot launch other applications."""
    def __init__(self,kind:str,active:bool=False,parent=None):
        super().__init__(parent)
        self.kind=kind
        self.active=active
        self.setFixedSize(40,40)
        self.setCursor(Qt.CursorShape.ArrowCursor if not active else Qt.CursorShape.PointingHandCursor)
        self.setEnabled(active)
        self.setToolTip('Настройки — текущий раздел' if active else 'Раздел откроется в общем TaskTimer 4.0')

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        if self.active:
            p.setPen(QPen(QColor('#E2A16E'),1.1))
            fill=QLinearGradient(0,0,0,40)
            fill.setColorAt(0,QColor('#704226'));fill.setColorAt(1,QColor('#2E2528'))
            p.setBrush(QBrush(fill));p.drawRoundedRect(QRectF(1,1,38,38),10,10)
        pen=QPen(QColor('#FFCAA0' if self.active else '#9DA4B3'))
        pen.setWidthF(1.8);pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush)
        p.translate(10,10)
        t=self.kind
        if t=='home':
            _stroke(p,1,9,10,2);_stroke(p,10,2,19,9);p.drawRect(QRectF(5,9,10,9));_stroke(p,9,18,9,13)
        elif t=='tasks':
            p.drawRoundedRect(QRectF(3,3,15,15),2,2);_stroke(p,6,10,9,13);_stroke(p,9,13,15,7)
        elif t=='time':
            p.drawEllipse(QRectF(2,2,16,16));_stroke(p,10,5,10,11);_stroke(p,10,11,14,13)
        elif t=='chart':
            for x,y,h in ((3,11,7),(9,7,11),(15,3,15)):p.drawRect(QRectF(x,y,3,h))
        elif t=='calendar':
            p.drawRoundedRect(QRectF(2,4,17,14),2,2);_stroke(p,2,9,19,9);_stroke(p,6,1,6,6);_stroke(p,15,1,15,6)
        elif t=='folder':
            p.drawRoundedRect(QRectF(2,6,17,12),2,2);_stroke(p,3,6,8,3);_stroke(p,8,3,12,6)
        elif t=='athena':
            poly=[QPointF(10,1),QPointF(12.6,7.4),QPointF(19,10),QPointF(12.6,12.6),QPointF(10,19),QPointF(7.4,12.6),QPointF(1,10),QPointF(7.4,7.4)]
            for i in range(len(poly)):
                p.drawLine(poly[i],poly[(i+1)%len(poly)])
        else:
            p.drawEllipse(QRectF(4,4,12,12));p.drawEllipse(QRectF(8,8,4,4))
            for x1,y1,x2,y2 in [(10,0,10,4),(10,16,10,20),(0,10,4,10),(16,10,20,10)]:_stroke(p,x1,y1,x2,y2)
        p.end()

class NavRail(QFrame):
    def __init__(self):
        super().__init__();self.setObjectName('rail');self.setFixedWidth(52)
        col=QVBoxLayout(self);col.setContentsMargins(5,10,5,9);col.setSpacing(7)
        for kind in ('home','tasks','time','chart','calendar','folder','athena','settings'):
            glyph=RailGlyph(kind,kind=='settings');col.addWidget(glyph)
        col.addStretch(1)
        bar=QFrame();bar.setFixedHeight(1);bar.setStyleSheet('background:#5B4052;border:0;');col.addWidget(bar)
        col.addWidget(label('LABS','tiny'))

class DemoSwitch(QAbstractButton):
    def __init__(self,checked:bool=False):
        super().__init__();self.setCheckable(True);self.setChecked(checked)
        self.setFixedSize(47,25);self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(lambda _:self.update())

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        track=QColor('#855238' if self.isChecked() else '#343440')
        p.setPen(QPen(QColor('#E7A36B' if self.isChecked() else '#555361'),1))
        p.setBrush(track);p.drawRoundedRect(QRectF(1,1,45,23),11.5,11.5)
        pos=24 if self.isChecked() else 4
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#FFE0BD' if self.isChecked() else '#BCC1CE'))
        p.drawEllipse(QRectF(pos,4,17,17));p.end()

class ChoiceButtons(QWidget):
    def __init__(self,options:tuple[str,...],value:str,callback):
        super().__init__();self.buttons={}
        lay=QHBoxLayout(self);lay.setContentsMargins(0,0,0,0);lay.setSpacing(4)
        self.callback=callback
        for text in options:
            btn=QPushButton(text);btn.setObjectName('active' if text==value else 'quiet')
            btn.setFixedHeight(29)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False,t=text:self.choose(t))
            lay.addWidget(btn);self.buttons[text]=btn

    def choose(self,value:str):
        for text,b in self.buttons.items():
            b.setObjectName('active' if text==value else 'quiet')
            b.style().unpolish(b);b.style().polish(b)
        self.callback(value)

class SettingRow(QFrame):
    def __init__(self,spec,value,callback):
        super().__init__();self.setObjectName('settingRow');self.spec=spec
        self.setMinimumHeight(65)
        line=QHBoxLayout(self);line.setContentsMargins(12,9,12,9);line.setSpacing(10)
        left=QVBoxLayout();left.setSpacing(3)
        title=label(spec.title,'settingName');left.addWidget(title)
        desc=label(spec.description,'tiny',wrap=True);left.addWidget(desc)
        line.addLayout(left,1)
        if spec.kind=='switch':
            field=DemoSwitch(bool(value));field.setAccessibleName(spec.title)
            field.toggled.connect(lambda checked:callback(spec.key,bool(checked)))
            line.addWidget(field)
        elif spec.kind=='choice':
            field=ChoiceButtons(spec.choices,str(value),lambda new:callback(spec.key,new))
            field.setMaximumWidth(300);line.addWidget(field)
        elif spec.kind=='slider':
            container=QWidget();v=QVBoxLayout(container);v.setContentsMargins(0,0,0,0);v.setSpacing(2)
            number=label(f'{value}{spec.unit}','copper');number.setAlignment(Qt.AlignmentFlag.AlignRight)
            slider=QSlider(Qt.Orientation.Horizontal);slider.setRange(*spec.limits);slider.setValue(int(value))
            slider.setFixedWidth(185);slider.setAccessibleName(spec.title)
            slider.valueChanged.connect(lambda val:(number.setText(f'{val}{spec.unit}'),callback(spec.key,int(val))))
            v.addWidget(number);v.addWidget(slider)
            line.addWidget(container)
        else:
            info=label(str(value),'copper');info.setWordWrap(True);info.setMaximumWidth(190)
            line.addWidget(info)

class LivePreview(QWidget):
    """Painted miniature workspace, not a TaskTimer window or functional widget."""
    def __init__(self,state):
        super().__init__();self.state=state;self.setMinimumHeight(190)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        w=self.width();h=self.height()
        p.setBrush(QColor('#0D0F16'));p.setPen(QPen(QColor('#554A50'),1))
        p.drawRoundedRect(QRectF(3,3,w-6,h-6),9,9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#201C24'));p.drawRoundedRect(QRectF(7,7,w-14,25),5,5)
        p.setBrush(QColor('#C88354'));p.drawRoundedRect(QRectF(w-82,12,53,13),6,6)
        p.setPen(QColor('#EDE8EB'))
        font=QFont('Segoe UI');font.setPixelSize(10);font.setBold(True);p.setFont(font)
        p.drawText(QRectF(16,8,112,20),Qt.AlignmentFlag.AlignVCenter,'TaskTimer 4.0')
        density=self.state.values['density']
        spacing={'Компактная':5,'Стандартная':8,'Свободная':12}[density]
        left=13;top=40
        p.setBrush(QColor('#171921'));p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(left,top,17,h-top-12),4,4)
        x=left+22;sidebar=min(98,w*.34)
        p.setBrush(QColor('#191B25'));p.drawRoundedRect(QRectF(x,top,sidebar,h-top-12),6,6)
        p.setPen(QColor('#D8D4DD'));font.setPixelSize(9);p.setFont(font)
        p.drawText(QRectF(x+7,top+6,sidebar-10,15),Qt.AlignmentFlag.AlignVCenter,'Задачи')
        for i in range(3):
            y=top+27+i*(23+spacing)
            if y+20>h-14:break
            p.setBrush(QColor('#403027' if i==0 else '#272732'))
            p.setPen(QPen(QColor('#D49061' if i==0 else '#3B3A47'),1))
            p.drawRoundedRect(QRectF(x+5,y,sidebar-10,23),4,4)
            p.setPen(QColor('#D9D4DC'));p.drawText(QRectF(x+10,y+4,sidebar-18,14),Qt.AlignmentFlag.AlignVCenter,'Задача '+str(i+1))
        main=x+sidebar+6
        main_w=max(20,w-main-13)
        p.setPen(QPen(QColor('#4D4145'),1));p.setBrush(QColor('#25232B'))
        p.drawRoundedRect(QRectF(main,top,main_w,33),6,6)
        p.setPen(QColor('#F2EAF1'));font.setPixelSize(10);p.setFont(font)
        p.drawText(QRectF(main+9,top+8,main_w-14,20),Qt.AlignmentFlag.AlignVCenter,'Выбранная задача')
        p.setPen(QPen(QColor('#49404A'),1));p.setBrush(QColor('#161922'))
        notes_top=top+39;bottom=h-34
        p.drawRoundedRect(QRectF(main,notes_top,main_w,bottom-notes_top),6,6)
        p.setPen(QColor('#D2CFD9'));font.setPixelSize(9);p.setFont(font)
        p.drawText(QRectF(main+8,notes_top+7,main_w-12,14),Qt.AlignmentFlag.AlignVCenter,'Заметки')
        p.setPen(QPen(QColor('#9291A2'),1))
        for i in range(3):
            y=notes_top+30+i*(10+spacing//2)
            if y+3>=bottom:break
            _stroke(p,main+10,y,main+main_w*(.83 if i<2 else .6),y)
        if bottom+24<h:
            p.setBrush(QColor('#382442'));p.setPen(QPen(QColor('#8959A1'),1))
            p.drawRoundedRect(QRectF(main,bottom+6,main_w,20),5,5)
            p.setPen(QColor('#E5C3EF'));p.drawText(QRectF(main+7,bottom+7,main_w-14,18),Qt.AlignmentFlag.AlignVCenter,'✧ Хрона')
        p.end()
