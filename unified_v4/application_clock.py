"""App-zone wall clock, refreshed by the existing controller pulse."""
from dataclasses import dataclass
from PyQt6.QtCore import Qt,QEvent
from PyQt6.QtGui import QPainter,QFont
from PyQt6.QtWidgets import QWidget
from tabs import time_service
from tabs.events import events
from visual_prototype_v4.paintkit import gradient,txt,line,pill

MONTHS=('января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря')
DAYS=('ПОНЕДЕЛЬНИК','ВТОРНИК','СРЕДА','ЧЕТВЕРГ','ПЯТНИЦА','СУББОТА','ВОСКРЕСЕНЬЕ')


@dataclass(frozen=True)
class ClockReading:
    time: str
    date: str
    day: str
    zone: str


def clock_reading(offset):
    current=time_service.now(offset)
    minutes=int(current.utcoffset().total_seconds()/60)
    sign='+' if minutes>=0 else '−'
    zone=f'UTC{sign}{abs(minutes)//60:02}:{abs(minutes)%60:02}'
    return ClockReading(current.strftime('%H:%M:%S'),
                        f'{current.day} {MONTHS[current.month-1]} {current.year}',
                        DAYS[current.weekday()],zone)


class ApplicationClock(QWidget):
    def __init__(self,titlebar,host):
        super().__init__(titlebar)
        self.host=host;self.titlebar=titlebar
        self.setObjectName('applicationClock')
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,True)
        self.setAccessibleName('Текущее время TaskTimer')
        titlebar.installEventFilter(self)
        events.timer_tick.connect(self.refresh)
        self.refresh();self.place();self.show()
    def place(self):
        self.setGeometry(self.titlebar.width()-450,5,300,42)
        self.raise_()
    def eventFilter(self,obj,event):
        if obj is self.titlebar and event.type()==QEvent.Type.Resize:self.place()
        return super().eventFilter(obj,event)
    def refresh(self):
        self.reading=clock_reading(getattr(self.host,'tz_offset',3))
        self.setAccessibleDescription(f'{self.reading.time}, {self.reading.date}, {self.reading.zone}. Часовой пояс из настроек.')
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient(p,1,1,298,40,'#33262A','#17171F',8,stroke='#8C5C43')
        line(p,145,9,145,33,'#6D4E43')
        txt(p,self.reading.time,13,1,126,28,23,'#FFE1BF',QFont.Weight.DemiBold)
        txt(p,self.reading.date,14,27,126,13,10,'#D3BBC0')
        txt(p,self.reading.day,153,3,137,17,10,'#E9DBDB',QFont.Weight.DemiBold,align='center')
        pill(p,157,23,133,14,self.reading.zone+(' · WORK' if not getattr(self.host,'is_test_mode',True) else ' · TEST'),'#493027','#FFD7AA','#916247',9,True)
        p.end()
