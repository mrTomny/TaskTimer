"""Custom paint-only visuals; no timer, profile or cloud access."""
from __future__ import annotations
from math import cos, sin, pi
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (QColor, QFont, QPainter, QPainterPath, QPen,
                         QLinearGradient, QRadialGradient, QPixmap, QPolygonF)
from PyQt6.QtWidgets import QWidget, QFrame, QLabel, QPushButton, QVBoxLayout


def text_label(value: str, role: str = 'body', wrap: bool = False) -> QLabel:
    w = QLabel(value)
    w.setObjectName(role)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(wrap)
    w.setToolTip(value if len(value) > 35 else '')
    return w


def header_button(text: str, callback) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName('headerButton')
    button.setFixedSize(30, 30)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(callback)
    return button


def action_button(text: str, style: str = 'ghost', callback=None, enabled: bool = False) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(style)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setEnabled(bool(enabled))
    if callback is not None:
        button.clicked.connect(callback)
    if not enabled:
        button.setToolTip('VISUAL DEMO — действие будет подключено позднее')
    return button


class ProgressBarWidget(QWidget):
    def __init__(self, progress: int, accent: str = '#F3A15C', parent=None):
        super().__init__(parent)
        self.progress = max(0, min(100, int(progress)))
        self.accent = accent
        self.setFixedHeight(14)
        self.setToolTip(f'Демо-показатель: {self.progress}%. Не рассчитан по таймеру.')

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1, 3, max(1, self.width()-2), 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#353447'))
        p.drawRoundedRect(r, 4, 4)
        width = r.width() * self.progress / 100
        if width > 0:
            g = QLinearGradient(r.left(), r.top(), r.right(), r.top())
            g.setColorAt(0, QColor(self.accent))
            g.setColorAt(1, QColor('#BA73DF'))
            p.setBrush(g)
            p.drawRoundedRect(QRectF(r.left(), r.top(), max(1,width), r.height()), 4, 4)


def _text(p: QPainter, text: str, rect: QRectF, size: int, color: str = '#FFF8FF', bold=True):
    p.setPen(QColor(color))
    p.setFont(QFont('Segoe UI', size, QFont.Weight.Bold if bold else QFont.Weight.Medium))
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


class CircularCoreWidget(QWidget):
    """Premium 2D visual designs: vinyl grooves and precision chronograph."""
    def __init__(self, mode: str = 'vinyl', accent: str = '#F3A15C', caption: str = '01:42:18', parent=None):
        super().__init__(parent)
        self.mode, self.accent, self.caption = mode, accent, caption
        self.setMinimumSize(174, 174)
        self.setToolTip('Демонстрационная визуализация · таймер не запущен')

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = min(self.width(), self.height()) - 12
        x, y = (self.width()-d)/2, (self.height()-d)/2
        cx, cy = self.width()/2, self.height()/2
        rect = QRectF(x, y, d, d)
        glow = QRadialGradient(cx, cy, d*.58)
        glow.setColorAt(.72, QColor('#2D2030'))
        glow.setColorAt(1, QColor(243, 161, 92, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(rect.adjusted(-3,-3,3,3))
        bg=QRadialGradient(cx-d*.08,cy-d*.15,d*.7)
        bg.setColorAt(0,QColor('#2B2A35'))
        bg.setColorAt(.6,QColor('#181A25'))
        bg.setColorAt(1,QColor('#0D1019'))
        p.setBrush(bg)
        p.setPen(QPen(QColor('#A76442'), 2))
        p.drawEllipse(rect.adjusted(4,4,-4,-4))
        for i in range(3):
            p.setPen(QPen(QColor(255,166,93,140-i*36), 2.0+i*3))
            p.drawArc(rect.adjusted(9+i*2,9+i*2,-9-i*2,-9-i*2), 45*16, -230*16)
        if self.mode == 'vinyl':
            p.setBrush(Qt.BrushStyle.NoBrush)
            for i in range(10):
                pad=d*(.09+i*.032)
                p.setPen(QPen(QColor(118+i*3,115+i*3,129+i*3, 90), .9))
                p.drawEllipse(rect.adjusted(pad,pad,-pad,-pad))
            disc=QRectF(cx-d*.16,cy-d*.16,d*.32,d*.32)
            lab=QRadialGradient(cx,cy,d*.18)
            lab.setColorAt(0,QColor('#52303B'));lab.setColorAt(1,QColor('#E79A57'))
            p.setBrush(lab);p.setPen(QPen(QColor('#FFD3A2'),1))
            p.drawEllipse(disc)
            # stationary stylus: appearance inspired by vinyl players
            p.setPen(QPen(QColor('#EAA667'), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx+d*.30,cy-d*.40), QPointF(cx+d*.15,cy-d*.09))
            p.setPen(QPen(QColor('#FBD4AB'),2))
            p.drawLine(QPointF(cx+d*.30,cy-d*.40), QPointF(cx+d*.15,cy-d*.09))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            for n in range(48):
                a = n*2*pi/48 - pi/2
                r1 = d*(.367 if n%4 else .345)
                r2 = d*.404
                start=QPointF(cx+cos(a)*r1,cy+sin(a)*r1)
                end=QPointF(cx+cos(a)*r2,cy+sin(a)*r2)
                p.setPen(QPen(QColor('#F7BE85' if n%4==0 else '#7B6872'), 1.6 if n%4==0 else .8))
                p.drawLine(start,end)
            for ox,oy,radius in ((cx-d*.15,cy-d*.16,d*.16),(cx+d*.18,cy+d*.16,d*.14)):
                p.setPen(QPen(QColor('#9C6B46'),1.5));p.setBrush(QColor('#392B2C'))
                p.drawEllipse(QRectF(ox-radius/2,oy-radius/2,radius,radius))
                for k in range(8):
                    a=2*pi*k/8
                    p.drawLine(QPointF(ox+cos(a)*radius*.2,oy+sin(a)*radius*.2),
                               QPointF(ox+cos(a)*radius*.45,oy+sin(a)*radius*.45))
            p.setPen(QPen(QColor('#FFD09B'),3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx,cy),QPointF(cx+d*.07,cy-d*.25))
            p.setPen(QPen(QColor('#D48B51'),2.3))
            p.drawLine(QPointF(cx,cy),QPointF(cx+d*.19,cy+d*.12))
        # center dark pause disc; text below in a distinct pill
        core_d=d*.25
        core=QRectF(cx-core_d/2,cy-core_d/2,core_d,core_d)
        p.setBrush(QColor('#121520'));p.setPen(QPen(QColor('#EFAC6F'),2.3))
        p.drawEllipse(core)
        _text(p,'Ⅱ',core,21,'#FFC78C')
        pill=QRectF(cx-d*.32,cy+d*.285,d*.64,d*.14)
        p.setPen(QPen(QColor('#A46444'),1));p.setBrush(QColor(21,18,27,238))
        p.drawRoundedRect(pill, d*.055,d*.055)
        _text(p,self.caption,pill,12,'#FFF6EF')


class CrystalCoreWidget(QWidget):
    def __init__(self, caption='01:42:18', parent=None):
        super().__init__(parent)
        self.caption=caption
        self.setMinimumSize(170, 190)
        self.setToolTip('Кристалл · демонстрационное время')

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()
        sx,sy=w*.5,h*.49
        vertices=[QPointF(sx,h*.03),QPointF(w*.79,h*.32),QPointF(w*.82,h*.60),
                  QPointF(sx,h*.96),QPointF(w*.18,h*.60),QPointF(w*.21,h*.32)]
        outer=QPainterPath();outer.moveTo(vertices[0])
        for pt in vertices[1:]:outer.lineTo(pt)
        outer.closeSubpath()
        p.setPen(QPen(QColor('#CF99FF'),2))
        main=QLinearGradient(w*.25,h*.1,w*.75,h*.95)
        main.setColorAt(0,QColor('#A86DF3'));main.setColorAt(.48,QColor('#392E82'))
        main.setColorAt(1,QColor('#DD7A47'))
        p.setBrush(main);p.drawPath(outer)
        triangles=[([0,1,5],'#DAB1FF'),([1,2,5],'#756CE5'),([5,2,4],'#4F3E95'),
                   ([2,3,4],'#BF5C6B'),([3,4,5],'#7A398A')]
        for inds,col in triangles:
            t=QPolygonF([vertices[i] for i in inds])
            c=QColor(col);c.setAlpha(86)
            p.setBrush(c);p.setPen(QPen(QColor(239,209,255,95),1))
            p.drawPolygon(t)
        p.setPen(QPen(QColor('#F4DAFF'),1.1))
        for a,b in ((0,3),(5,2),(1,4),(0,2),(0,4)):
            p.drawLine(vertices[a],vertices[b])
        core_r=min(w,h)*.13
        core=QRectF(sx-core_r,sy-core_r,core_r*2,core_r*2)
        p.setBrush(QColor('#101321'));p.setPen(QPen(QColor('#FFB87B'),3))
        p.drawEllipse(core)
        _text(p,'Ⅱ',core,20,'#FFC78C')
        label=QRectF(w*.22,h*.74,w*.56,h*.135)
        p.setPen(QPen(QColor('#B96C8E'),1));p.setBrush(QColor(12,12,26,232))
        p.drawRoundedRect(label,12,12)
        _text(p,self.caption,label,12)


class AthenaPortraitWidget(QWidget):
    """Cropped from the user-approved Athena concept; local asset, no web."""
    def __init__(self, size: int = 88, parent=None):
        super().__init__(parent)
        self.setFixedSize(size,size)
        self.avatar = QPixmap(str(Path(__file__).resolve().parent/'assets'/'athena_avatar.png'))
        self.setToolTip('Хрона · визуальный демонстрационный образ')

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n=min(self.width(),self.height());r=QRectF(4,4,n-8,n-8)
        halo=QRadialGradient(n/2,n/2,n/2)
        halo.setColorAt(.6,QColor(184,114,255,80));halo.setColorAt(1,QColor(184,114,255,0))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(halo);p.drawEllipse(QRectF(0,0,n,n))
        if not self.avatar.isNull():
            p.save()
            clip=QPainterPath();clip.addEllipse(r)
            p.setClipPath(clip)
            p.drawPixmap(r.toRect(),self.avatar)
            p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#CB91FF'),2.7));p.drawEllipse(r)
        p.setPen(QPen(QColor('#794BDF'),1));p.drawEllipse(r.adjusted(4,4,-4,-4))


class AthenaBadge(QFrame):
    def __init__(self, title: str, value: str, accent: str, parent=None):
        super().__init__(parent)
        self.setObjectName('metricCard')
        self.setMinimumWidth(100)
        col=QVBoxLayout(self);col.setContentsMargins(11,8,11,8);col.setSpacing(2)
        v=text_label(value,'numberLarge');v.setStyleSheet(f'color:{accent};')
        col.addWidget(v)
        col.addWidget(text_label(title,'muted'))
