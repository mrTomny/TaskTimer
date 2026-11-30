"""Independent Athena 4.0 visual widgets; no old workspace widget imports."""
from __future__ import annotations
from pathlib import Path
from unified_v4.assistant_identity import assistant_display_text
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QLinearGradient, QPolygonF, QPixmap, QPainterPath
from PyQt6.QtWidgets import (
    QAbstractButton, QFrame, QLabel, QHBoxLayout, QVBoxLayout, QWidget,
    QSizePolicy,
)


def label(text: str, role: str='meta', wrap: bool=False) -> QLabel:
    widget=QLabel(text)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
    return widget


class RailIcon(QAbstractButton):
    def __init__(self, kind:str, selected:bool=False, parent=None):
        super().__init__(parent)
        self.kind=kind
        self.selected=selected
        self.setFixedSize(40,40)
        if not selected:
            self.setEnabled(False)
        self.setToolTip('Хрона — активное пространство' if selected
                        else 'Раздел доступен в основном TaskTimer 4.0')

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self.selected:
            g=QLinearGradient(0,0,0,40)
            g.setColorAt(0,QColor('#794390'))
            g.setColorAt(1,QColor('#32253D'))
            p.setBrush(QBrush(g));p.setPen(QPen(QColor('#D89AF4'),1.2))
            p.drawRoundedRect(QRectF(1,1,38,38),10,10)
        pen=QPen(QColor('#E5B7F6' if self.selected else '#9594A4'),1.9)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.translate(10,10)
        k=self.kind
        def line(a,b,c,d):p.drawLine(QPointF(a,b),QPointF(c,d))
        if k=='home':
            line(1,9,10,2);line(10,2,19,9);p.drawRect(QRectF(5,9,10,9))
        elif k=='tasks':
            p.drawRoundedRect(QRectF(3,3,15,15),2,2);line(6,11,9,14);line(9,14,15,7)
        elif k=='clock':
            p.drawEllipse(QRectF(2,2,16,16));line(10,5,10,11);line(10,11,14,13)
        elif k=='chart':
            for x,y,h in ((2,12,6),(9,8,10),(16,3,15)):
                p.drawRect(QRectF(x,y,2,h))
        elif k=='calendar':
            p.drawRoundedRect(QRectF(2,4,17,14),2,2);line(2,9,19,9)
        elif k=='folder':
            p.drawRoundedRect(QRectF(2,6,17,12),2,2);line(3,6,8,3);line(8,3,12,6)
        elif k=='athena':
            pts=[QPointF(10,0),QPointF(13,7),QPointF(20,10),QPointF(13,13),QPointF(10,20),QPointF(7,13),QPointF(0,10),QPointF(7,7)]
            for idx in range(8): p.drawLine(pts[idx],pts[(idx+1)%8])
        else:
            p.drawEllipse(QRectF(4,4,12,12));p.drawEllipse(QRectF(8,8,4,4))
        p.end()


class NavRail(QFrame):
    def __init__(self):
        super().__init__();self.setObjectName('navRail');self.setFixedWidth(53)
        col=QVBoxLayout(self);col.setContentsMargins(6,9,6,9);col.setSpacing(7)
        for kind in ('home','tasks','clock','chart','calendar','folder','athena','settings'):
            col.addWidget(RailIcon(kind,kind=='athena'))
        col.addStretch(1)
        sep=QFrame();sep.setObjectName('separator');sep.setFixedHeight(1);col.addWidget(sep)
        labs=label('LABS','tiny');labs.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col.addWidget(labs)


class AthenaAvatar(QWidget):
    """Approved Cold Athena portrait in the existing circular avatar slot."""
    def __init__(self,diameter=36):
        super().__init__();self.setFixedSize(diameter,diameter)
        self._portrait=QPixmap(str(Path(__file__).resolve().parents[1] /
                                  'mini_players_v4/assets/athena_avatar.png'))

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        n=min(self.width(),self.height());q=n/2
        bg=QLinearGradient(0,0,n,n)
        bg.setColorAt(0,QColor('#74448E'));bg.setColorAt(1,QColor('#231831'))
        p.setPen(QPen(QColor('#BE85E2'),1.2));p.setBrush(QBrush(bg))
        p.drawEllipse(QRectF(1,1,n-2,n-2))
        if not self._portrait.isNull():
            circle=QRectF(1,1,n-2,n-2)
            clip=QPainterPath();clip.addEllipse(circle)
            p.save();p.setClipPath(clip)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
            p.drawPixmap(circle,self._portrait,QRectF(self._portrait.rect()))
            p.restore()
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(circle)
            p.end()
            return
        points=[QPointF(q,q-n*.33),QPointF(q+n*.105,q-n*.10),
                QPointF(q+n*.33,q),QPointF(q+n*.105,q+n*.10),
                QPointF(q,q+n*.33),QPointF(q-n*.105,q+n*.10),
                QPointF(q-n*.33,q),QPointF(q-n*.105,q-n*.10)]
        p.setPen(QPen(QColor('#F3D8FF'),1.5));p.setBrush(QColor('#AD70CE'))
        p.drawPolygon(QPolygonF(points))
        p.end()


class MessageCard(QWidget):
    """Legible fixed-thread visual bubble with task-safe literal labels."""
    def __init__(self,role:str,text:str,time:str, live:bool=False):
        super().__init__()
        self.role=role
        line=QHBoxLayout(self);line.setContentsMargins(1,3,1,3);line.setSpacing(7)
        if role=='user':line.addStretch(1)
        elif role=='assistant':line.addWidget(AthenaAvatar(30),0,Qt.AlignmentFlag.AlignTop)
        card=QFrame();card.setObjectName(
            'assistantBubble' if role=='assistant' else
            'userBubble' if role=='user' else 'systemBubble'
        )
        card.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Maximum)
        card.setMaximumWidth(560)
        stack=QVBoxLayout(card);stack.setContentsMargins(12,9,12,10);stack.setSpacing(6)
        title=('ХРОНА' if role=='assistant' else 'ВЫ') if live else ('ХРОНА · ДЕМО' if role=='assistant' else ('ВЫ · ДЕМО' if role=='user' else 'VISUAL DEMO'))
        head=QHBoxLayout();head.setContentsMargins(0,0,0,0)
        head.addWidget(label(title,'eyebrow' if role!='user' else 'eyebrowCopper'))
        head.addStretch(1)
        if time:head.addWidget(label(time,'tiny'))
        stack.addLayout(head)
        display_text = assistant_display_text(text) if live and role == 'assistant' else text
        body=label(display_text,'bodyText',True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft)
        stack.addWidget(body)
        line.addWidget(card,0)
        if role!='user':line.addStretch(1)
        self.card=card


class ContextCard(QFrame):
    def __init__(self,heading:str,body:str,accent:str='violet'):
        super().__init__();self.setObjectName('contextCard')
        col=QVBoxLayout(self);col.setContentsMargins(11,10,11,10);col.setSpacing(6)
        col.addWidget(label(heading,'copper' if accent=='copper' else 'sectionHeading'))
        content=label(body,'meta',True)
        content.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft)
        col.addWidget(content)
