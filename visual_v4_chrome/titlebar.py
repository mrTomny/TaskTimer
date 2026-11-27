"""Exact geometry, colors and painter-stroke model of the approved Main V4 titlebar.

Standalone visual chrome shared by Calendar/Analytics. No TaskTimer service,
Classic UI, persistent data or main workspace imports.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QPainterPath, QLinearGradient, QColor, QPixmap, QPolygonF,
    QFont, QFontMetrics, QPen, QBrush,
)
from PyQt6.QtWidgets import QWidget


MAIN_BAR_HEIGHT = 52
MAIN_CONTROL_SIZE = 19
MAIN_CONTROL_Y = 17
MAIN_CONTROL_X_OFFSETS = (121, 80, 39)
MAIN_CONTROL_STROKE = 1.7


def _color(text: str) -> QColor:
    return QColor(text)


def _line(p: QPainter, x1, y1, x2, y2, tone: str, width: float = 1.0):
    pen = QPen(_color(tone))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _text(p: QPainter, caption: str, x, y, w, h, size: int, tone: str,
          weight=QFont.Weight.Normal, centered: bool=False):
    f=QFont('Segoe UI')
    f.setPixelSize(size)
    f.setWeight(weight)
    p.setFont(f)
    p.setPen(_color(tone))
    flags=Qt.AlignmentFlag.AlignVCenter | (
        Qt.AlignmentFlag.AlignHCenter if centered else Qt.AlignmentFlag.AlignLeft
    )
    if centered:
        caption=QFontMetrics(f).elidedText(caption,Qt.TextElideMode.ElideRight,max(1,int(w)))
    p.drawText(QRectF(x,y,w,h),flags,caption)


def _vector_icon(p: QPainter, action: str, x: float, y: float, maximized: bool):
    # Identical stroke size, anchor positions and opacity to original V4 TopBar.
    p.save()
    p.translate(float(x),float(y))
    p.scale(MAIN_CONTROL_SIZE/20, MAIN_CONTROL_SIZE/20)
    pen=QPen(_color('#F5F2F3'))
    pen.setWidthF(MAIN_CONTROL_STROKE)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if action == 'minimize':
        p.drawLine(QPointF(4,12),QPointF(16,12))
    elif action == 'maximize':
        if maximized:
            p.drawRect(QRectF(7,4,10,10))
            p.drawRect(QRectF(4,7,10,10))
        else:
            p.drawRect(QRectF(4,4,12,12))
    else:
        p.drawLine(QPointF(4,4),QPointF(16,16))
        p.drawLine(QPointF(16,4),QPointF(4,16))
    p.restore()


class MainV4TitleBar(QWidget):
    """Painter-based 52px title bar — same composition as the approved V4.

    Only the badge caption stays `VISUAL DEMO`, because Calendar and Analytics
    are intentionally disconnected visual prototypes.
    """
    def __init__(self, window: QWidget, image: Path):
        super().__init__(window)
        self.host=window
        self._drag=None
        self.mark=QPixmap(str(image))
        self.setFixedHeight(MAIN_BAR_HEIGHT)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground,False)
        self.setAccessibleName('TaskTimer 4.0 — управление окном')

    def _controls(self):
        w=self.width()
        return (
            ('minimize',QRectF(w-130,2,35,47)),
            ('maximize',QRectF(w-89,2,35,47)),
            ('close',QRectF(w-48,2,35,47)),
        )

    def _control_at(self,pos):
        for action,area in self._controls():
            if area.contains(pos):
                return action
        return None

    def _perform(self,action: str):
        if action == 'close':
            self.host.close()
        elif action == 'minimize':
            self.host.showMinimized()
        elif action == 'maximize':
            self.host.showNormal() if self.host.isMaximized() else self.host.showMaximized()
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing,True)
        w=self.width()
        # Main screen TopBar (visual_prototype_v4/panels.py), same geometry.
        back=QLinearGradient(1,1,1,51)
        back.setColorAt(0,_color('#252026'))
        back.setColorAt(1,_color('#0E0F14'))
        p.setBrush(QBrush(back))
        frame=QPen(_color('#56443F'));frame.setWidthF(1)
        p.setPen(frame)
        p.drawRoundedRect(QRectF(1,1,w-2,50),12,12)
        _line(p,22,1,w-25,1,'#CC7A49')
        p.save()
        mask=QPainterPath()
        mask.addRoundedRect(QRectF(1,1,w-2,50),12,12)
        p.setClipPath(mask)
        g=QLinearGradient(w-455,0,w-130,52)
        for at,cl in ((0,'#16151C'),(.33,'#54291F'),(.64,'#CA7346'),(1,'#261C23')):
            g.setColorAt(at,_color(cl))
        p.setBrush(QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([
            QPointF(w-437,2),QPointF(w-150,2),
            QPointF(w-207,50),QPointF(w-494,50),
        ]))
        _line(p,w-297,2,w-358,50,'#FFA875',1.5)
        p.restore()
        if not self.mark.isNull():
            # Pre-filter the large source at physical display resolution.
            # Antialiasing alone does not smooth QPixmap downsampling.
            pixels=max(1,round(41*self.devicePixelRatioF()))
            cached=getattr(self,'_header_mark',None)
            if cached is None or cached.width()!=pixels:
                cached=self.mark.scaled(pixels,pixels,Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
                self._header_mark=cached
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
            p.drawPixmap(QRectF(19,5,41,41),cached,QRectF(cached.rect()))
        _text(p,'TaskTimer 4.0',84,5,183,40,22,'#F5F2F3',QFont.Weight.DemiBold)
        _line(p,276,12,276,40,'#736A72')
        _text(p,'TOMNY LABS',293,5,176,40,18,'#B8B9C3')
        # Same pill position/size as main V4. Screen identity lives in each hero.
        p.setPen(QPen(_color('#98582F')))
        p.setBrush(_color('#462B26'))
        p.drawRoundedRect(QRectF(w-450,13,136,27),13.5,13.5)
        _text(p,'VISUAL DEMO',w-445,13,126,27,11,'#FFD39E',QFont.Weight.DemiBold,True)
        for action,offset in zip(('minimize','maximize','close'),MAIN_CONTROL_X_OFFSETS):
            _vector_icon(p,action,w-offset,MAIN_CONTROL_Y,self.host.isMaximized())
        p.end()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            action=self._control_at(event.position())
            if action:
                self._perform(action)
                event.accept()
                return
            if event.position().x()<self.width()-143:
                self._drag=event.globalPosition().toPoint()-self.host.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        action=self._control_at(event.position())
        tips={'minimize':'Свернуть','maximize':'Восстановить' if self.host.isMaximized() else 'Развернуть','close':'Закрыть'}
        self.setToolTip(tips.get(action,''))
        self.setCursor(Qt.CursorShape.PointingHandCursor if action else Qt.CursorShape.ArrowCursor)
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if not self.host.isMaximized():
                self.host.move(event.globalPosition().toPoint()-self._drag)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        self._drag=None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and event.position().x()<self.width()-143:
            self._perform('maximize')
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
