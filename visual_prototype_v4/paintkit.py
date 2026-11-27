"""Pure Qt painting primitives; no QSS from old interfaces."""
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPen, QBrush, QLinearGradient, QRadialGradient, QPainterPath, QPolygonF
from PyQt6.QtCore import Qt, QRectF, QPointF
from .design_tokens import C, BASE_FONT


def color(s, alpha=None):
    c = QColor(s)
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def pen(stroke, width=1, cap=None):
    q=QPen(color(stroke))
    q.setWidthF(float(width))
    if cap is not None:q.setCapStyle(cap)
    return q

def rect(p, x, y, w, h, fill=None, radius=0, stroke=None, line=1):
    r = QRectF(float(x),float(y),float(max(w,0)),float(max(h,0)))
    p.setPen(pen(stroke,line) if stroke else Qt.PenStyle.NoPen)
    p.setBrush(QBrush(color(fill)) if fill else Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(r,float(radius),float(radius))
    return r


def gradient(p,x,y,w,h,top,bottom,radius=12,stroke=None):
    g=QLinearGradient(x,y,x,y+h)
    g.setColorAt(0,color(top));g.setColorAt(1,color(bottom))
    p.setPen(pen(stroke,1) if stroke else Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(x,y,w,h),radius,radius)


def glow(p,x,y,w,h,hue=C.copper, radius=15, layers=4):
    for i in range(layers,0,-1):
        pad=i*2.6
        c=color(hue,max(3,round(24/i)))
        p.setPen(pen(c.name(QColor.NameFormat.HexArgb),max(1,i*1.35)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(x-pad,y-pad,w+2*pad,h+2*pad),radius+pad,radius+pad)


def font(px=15,weight=QFont.Weight.Normal):
    f=QFont(BASE_FONT)
    f.setPixelSize(max(8,int(px)))
    f.setWeight(weight)
    return f


def txt(p,text,x,y,w,h,size=15,fg=C.text,weight=QFont.Weight.Normal,align='left',elide=False):
    p.setFont(font(size,weight));p.setPen(color(fg))
    flags=Qt.AlignmentFlag.AlignVCenter
    if align=='center': flags|=Qt.AlignmentFlag.AlignHCenter
    elif align=='right': flags|=Qt.AlignmentFlag.AlignRight
    else:flags|=Qt.AlignmentFlag.AlignLeft
    if elide:
        text=QFontMetrics(p.font()).elidedText(str(text),Qt.TextElideMode.ElideRight,max(1,int(w)))
    p.drawText(QRectF(x,y,w,h),flags,str(text))


def line(p,x1,y1,x2,y2,stroke=C.line_soft,width=1):
    p.setPen(pen(stroke,width,Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(x1,y1),QPointF(x2,y2))


def pill(p,x,y,w,h,text,fill='#2B2730',fg=C.text,stroke=None,size=12,bold=False):
    rect(p,x,y,w,h,fill,radius=h/2,stroke=stroke)
    txt(p,text,x+5,y,w-10,h,size,fg,QFont.Weight.DemiBold if bold else QFont.Weight.Normal,'center',True)


def progress(p,x,y,w,h,value,hue=C.copper):
    rect(p,x,y,w,h,'#494955',h/2)
    if value>0:
        fill=min(float(value),100)/100*w
        rect(p,x,y,max(3,fill),h,hue,h/2)
        if value>0 and hue in (C.copper,C.red):
            rect(p,x,y+1,max(3,fill),min(h-2,2),C.copper_light if hue==C.copper else '#FFAAA0',1)


def icon(p, name, x,y,size=20,fg=C.text,stroke=1.9):
    """Simple vector pictograms drawn as Qt strokes, no platform emoji fonts."""
    p.save();p.translate(float(x),float(y));p.scale(size/20,size/20)
    qpen=pen(fg,stroke,Qt.PenCapStyle.RoundCap)
    qpen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(qpen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    def poly(points):p.drawPolyline(QPolygonF([QPointF(*pt) for pt in points]))
    def L(a,b,c,d):p.drawLine(QPointF(a,b),QPointF(c,d))
    if name=='home':
        poly([(2,10),(10,3),(18,10)]);poly([(5,8),(5,18),(15,18),(15,8)]); L(9,18,9,12);L(9,12,12,12);L(12,12,12,18)
    elif name=='check':
        p.drawRoundedRect(QRectF(3,4,14,14),2,2);poly([(6,10),(9,13),(15,7)])
    elif name=='clock':
        p.drawEllipse(QRectF(2.5,2.5,15,15));poly([(10,5),(10,10),(13.5,12)])
    elif name=='chart':
        for xx,hh in ((3,5),(9,10),(15,15)):p.drawRect(QRectF(xx,18-hh,3,hh))
    elif name=='calendar':
        p.drawRoundedRect(QRectF(2,4,16,14),1.5,1.5);L(2,8,18,8);L(6,2,6,6);L(14,2,14,6)
    elif name=='folder':
        poly([(2,6),(8,6),(10,9),(18,9),(18,17),(2,17),(2,6)])
    elif name=='sparkle':
        poly([(10,1),(12,8),(19,10),(12,12),(10,19),(8,12),(1,10),(8,8),(10,1)])
    elif name=='settings':
        # A toothed gear, not the eight sun rays used by the old Settings icon.
        from math import cos, sin, pi
        points = []
        for i in range(32):
            angle = -pi/2 + i*pi/16
            radius = 9 if i % 4 in (1, 2) else 7.1
            points.append(QPointF(10 + radius*cos(angle), 10 + radius*sin(angle)))
        p.drawPolygon(QPolygonF(points))
        p.drawEllipse(QRectF(7,7,6,6))
    elif name=='plus':L(10,3,10,17);L(3,10,17,10)
    elif name=='search':p.drawEllipse(QRectF(2,2,12,12));L(13,13,19,19)
    elif name=='filter':poly([(2,4),(18,4),(12,11),(12,17),(8,19),(8,11),(2,4)])
    elif name=='more':
        for xx in (4,10,16):p.setBrush(color(fg));p.drawEllipse(QRectF(xx-1.25,9,2.5,2.5))
    elif name=='edit':L(4,15,15,4);poly([(3,17),(8,16),(4,12),(3,17)]);L(13,5,16,8)
    elif name=='star':poly([(10,1),(12.8,7.1),(19,7.7),(14.3,12.3),(15.7,19),(10,15.5),(4.3,19),(5.7,12.3),(1,7.7),(7.2,7.1),(10,1)])
    elif name=='link':
        p.drawArc(QRectF(1,6,11,9),30*16,280*16);p.drawArc(QRectF(8,5,11,9),210*16,280*16);L(7,11,13,9)
    elif name=='play':p.setBrush(color(fg));poly([(5,3),(17,10),(5,17),(5,3)])
    elif name=='pause':L(6,4,6,16);L(14,4,14,16)
    elif name=='stop':p.setBrush(color(fg));p.drawRoundedRect(QRectF(5,5,10,10),1,1)
    elif name=='reset':p.drawArc(QRectF(3,3,14,14),30*16,290*16);poly([(2,4),(3,10),(8,7)])
    elif name=='file':poly([(4,2),(13,2),(17,6),(17,18),(4,18),(4,2)]);L(13,2,13,6);L(13,6,17,6);L(7,10,14,10);L(7,13,14,13)
    elif name=='image':p.drawRoundedRect(QRectF(2,3,16,14),1.5,1.5);p.drawEllipse(QRectF(12,6,2,2));poly([(3,15),(8,10),(12,13),(15,10),(18,14)])
    elif name=='eye':p.drawEllipse(QRectF(6,7,8,6));poly([(1,10),(5,6),(10,4.5),(15,6),(19,10),(15,14),(10,15.5),(5,14),(1,10)])
    elif name=='arrow':L(3,10,17,10);poly([(12,5),(17,10),(12,15)])
    elif name=='send':poly([(2,9),(18,2),(14,18),(10,12),(2,9)]);L(10,12,18,2)
    elif name=='list':
        for i in (5,10,15):L(7,i,18,i);p.drawEllipse(QRectF(2,i-1,2,2))
    elif name=='bolt':poly([(11,1),(3,11),(9,11),(8,19),(17,8),(11,8),(11,1)])
    elif name=='up':poly([(3,13),(10,6),(17,13)])
    elif name=='down':poly([(3,7),(10,14),(17,7)])
    elif name=='history':p.drawArc(QRectF(3,3,14,14),40*16,300*16);poly([(1,4),(3,10),(8,7)]);L(10,5,10,10);L(10,10,13,12)
    elif name=='tag':poly([(2,3),(11,3),(18,10),(11,17),(2,17),(2,3)]);p.drawEllipse(QRectF(5,7.5,3,3))
    elif name=='close':L(4,4,16,16);L(16,4,4,16)
    elif name=='maximize':p.drawRect(QRectF(4,4,12,12))
    elif name=='minimize':L(4,12,16,12)
    elif name=='user':p.drawEllipse(QRectF(7,2,6,6));p.drawArc(QRectF(3,10,14,10),0,180*16)
    elif name=='pin':p.drawEllipse(QRectF(8,3,7,7));L(4,6,9,11);L(9,11,6,18)
    else:p.drawEllipse(QRectF(5,5,10,10))
    p.restore()
