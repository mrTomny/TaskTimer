"""Approved-art-inspired paint primitives for the isolated V4 visual demo.

The decorative images are cut from the previously agreed TOMNY LABS
concept board. Qt draws live text and interactive controls above the artwork.
No network, persistent state, TaskTimer business logic or timers.
"""
from __future__ import annotations
from pathlib import Path
from math import pi, sin, cos
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QBrush,
)

ASSETS = Path(__file__).resolve().parent / 'assets'
COPPER = QColor('#F5A45C')
AMETHYST = QColor('#C889FF')
WHITE = QColor('#F8F1FB')
MUTED = QColor('#B8ADC6')


def pen(color, width=1):
    return QPen(QColor(color) if isinstance(color, str) else color, width)


def text(p, x, y, w, h, value, size=11, color=WHITE, weight=QFont.Weight.Normal,
         alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter):
    p.setPen(QColor(color) if isinstance(color, str) else color)
    f = QFont('Segoe UI'); f.setPixelSize(size); f.setWeight(weight)
    p.setFont(f)
    p.drawText(QRectF(x, y, w, h), alignment, str(value))


def rounded(p, rect, fill, border=None, radius=12, border_width=1.0):
    p.setPen(pen(border, border_width) if border else Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(fill) if isinstance(fill, str) else fill))
    p.drawRoundedRect(QRectF(*rect), radius, radius)


def glass_panel(p, w, h, design):
    """Separate silhouettes: crystal clipped diagonal; vinyl deck; watch case."""
    shadow = QRadialGradient(w*.51, h*.64, max(w, h)*.73)
    shadow.setColorAt(0, QColor(12, 8, 24, 240));shadow.setColorAt(1, QColor(12,8,24,0))
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(shadow))
    p.drawRoundedRect(QRectF(0, 4, w, h-4), 20, 20)
    if design == 'crystal':
        path=QPainterPath();path.moveTo(12, 13);path.lineTo(58, 9)
        path.lineTo(w-15, 9);path.quadTo(w-7, 9, w-7, 19)
        path.lineTo(w-7, h-17);path.quadTo(w-7,h-8,w-18,h-8)
        path.lineTo(35,h-8);path.lineTo(7,h-41);path.closeSubpath()
        bg=QLinearGradient(5, 0, w, h)
        for pos,c in ((0,'#2E193D'),(.29,'#1C1838'),(.72,'#1B172D'),(1,'#0F111E')): bg.setColorAt(pos,QColor(c))
        p.setBrush(QBrush(bg));p.setPen(pen('#AF79DA',1.3));p.drawPath(path)
        # Angular facets across the left edge and a streak on the top face
        p.setPen(pen(QColor(195,129,255,150),1))
        for end in (QPointF(115,9),QPointF(40,h-8),QPointF(83,h-8)):
            p.drawLine(QPointF(46,13),end)
        p.setPen(pen('#E8ABFF',1.35));p.drawLine(QPointF(66,9),QPointF(w-52,9))
        p.setPen(pen('#DC7C68',1.4));p.drawLine(QPointF(35,h-8),QPointF(w-63,h-8))
    elif design == 'vinyl':
        bg=QLinearGradient(0,0,0,h)
        bg.setColorAt(0,QColor('#33223D'));bg.setColorAt(.22,QColor('#201D32'))
        bg.setColorAt(1,QColor('#12131E'))
        rounded(p,(6,7,w-12,h-14),bg,'#DD995D',15,1.5)
        # Turntable bolts and metallic raised rim
        p.setBrush(QColor('#E7A46D'));p.setPen(pen('#573328'))
        for xx in (20,w-21):
            for yy in (20,h-22): p.drawEllipse(QPointF(xx,yy),2.3,2.3)
        p.setPen(pen(QColor(252,192,123,125),1));p.drawLine(QPointF(22,11),QPointF(w-27,11))
        p.setPen(pen(QColor(204,113,86,175),2));p.drawLine(QPointF(22,h-11),QPointF(w-22,h-11))
    else:
        path=QPainterPath();path.moveTo(20,7);path.lineTo(w-31,7);path.lineTo(w-9,20)
        path.lineTo(w-9,h-22);path.lineTo(w-28,h-9);path.lineTo(23,h-9)
        path.lineTo(8,h-26);path.lineTo(8,20);path.closeSubpath()
        bg=QLinearGradient(0,0,w,h)
        bg.setColorAt(0,QColor('#36221C'));bg.setColorAt(.2,QColor('#1F1B24'))
        bg.setColorAt(.8,QColor('#18151E'));bg.setColorAt(1,QColor('#2A1C17'))
        p.setPen(pen('#E8A364',1.8));p.setBrush(QBrush(bg));p.drawPath(path)
        p.setPen(pen(QColor('#FFD7A0'),.8));p.drawLine(QPointF(21,13),QPointF(w-36,13))
        p.setPen(pen(QColor('#BD7F4A'),.9));p.drawLine(QPointF(27,h-14),QPointF(w-32,h-14))
        for x,y in ((25,19),(w-26,25),(26,h-26),(w-27,h-25)):
            p.setPen(pen('#E3A773',1));p.setBrush(QColor('#4B3022'));p.drawEllipse(QPointF(x,y),3.5,3.5)
        # watch-style markers on the lower metal groove
        for i in range(8):
            x=37+i*(w-75)/7
            p.setPen(pen(QColor(236,155,91,70),1));p.drawLine(QPointF(x,h-18),QPointF(x+5,h-18))


def hero_image(design):
    filename={'crystal':'crystal_approved.png','vinyl':'vinyl_approved.png',
              'chronograph':'chronograph_approved.png','athena':'athena_avatar.png'}[design]
    return QPixmap(str(ASSETS / filename))


def hero(p, design, x, y, w, h):
    img=hero_image(design)
    if not img.isNull():
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(x,y,w,h),img,QRectF(img.rect()))


def progress(p, x, y, w, color, value=58):
    rounded(p,(x,y,w,4),'#373142',radius=2)
    if value:
        bg=QLinearGradient(x,0,x+w,0)
        bg.setColorAt(0, QColor(color));bg.setColorAt(1,QColor('#E9B2DE'))
        rounded(p,(x,y,max(4,w*value/100),4),bg,radius=2)


def equalizer(p, x, y, w, h):
    """Static ornamental waveform (not a microphone or audio stream)."""
    levels=[.18,.4,.32,.52,.72,.37,.29,.55,.48,.26,.63,.92,.61,.38,.7,.54,.27,.43,.35,.22]
    gap=w/len(levels)
    for i,ratio in enumerate(levels):
        bg=QLinearGradient(0,y+h,0,y)
        bg.setColorAt(0,QColor('#A34A27'));bg.setColorAt(1,QColor('#FFC368'))
        rounded(p,(x+i*gap,y+h-h*ratio,max(1,gap*.5),h*ratio),bg,radius=1)


def wave(p, x, y, w, h):
    levels=[.24,.5,.72,.4,.92,.63,.3,.78,.59,.39,.68,.87,.44,.28]
    gap=w/len(levels)
    for i,ratio in enumerate(levels):
        rounded(p,(x+i*gap,y+(h-h*ratio)/2,max(2,gap*.48),h*ratio),'#C47BFF',radius=2)


def athena_panel(p, w, h):
    bg=QLinearGradient(0,0,w,h)
    bg.setColorAt(0,QColor('#281536'));bg.setColorAt(.42,QColor('#1B1630'))
    bg.setColorAt(1,QColor('#100F1D'))
    rounded(p,(6,6,w-12,h-12),bg,'#BC71E7',17,1.3)
    p.setPen(pen('#9B5CD0',1));p.drawLine(QPointF(21,12),QPointF(w-23,12))
    p.setPen(pen('#8B508D',1));p.drawLine(QPointF(22,h-14),QPointF(w-23,h-14))


def athena_portrait(p, rect):
    x,y,w,h=rect
    img=hero_image('athena')
    if img.isNull():return
    r=QRectF(x,y,w,h)
    shade=QRadialGradient(x+w/2,y+h/2,max(w,h)*.66)
    shade.setColorAt(.6,QColor(165,74,229,120));shade.setColorAt(1,QColor(165,74,229,0))
    p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(shade));p.drawEllipse(r.adjusted(-5,-5,5,5))
    clip=QPainterPath();clip.addRoundedRect(r,12,12)
    p.save();p.setClipPath(clip);p.drawPixmap(r,img,QRectF(img.rect()));p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(pen('#C88AFF',1.5))
    p.drawRoundedRect(r,12,12)
