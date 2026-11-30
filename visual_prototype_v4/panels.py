"""Original Qt Widgets, created solely for TaskTimer V4 Visual First.

All operations stay in local UI state. No TaskTimer data services are imported.
"""
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QUrl
from PyQt6.QtWidgets import QWidget, QScrollBar, QLineEdit, QTextEdit, QToolTip, QInputDialog, QMessageBox
from PyQt6.QtGui import QPainter, QPixmap, QFont, QFontMetrics, QLinearGradient, QPainterPath, QPolygonF, QDesktopServices
from .design_tokens import C, T
from .demo_data import TASKS, CHECKLIST, HISTORY
from .paintkit import rect, gradient, glow, progress, txt, pill, line, icon, color, font as paint_font

SCROLL_STYLE='QScrollBar:vertical {background:#151922;width:8px;} QScrollBar::handle:vertical {background:#58515A;border-radius:4px;min-height:24px;} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}'

ASSETS=Path(__file__).resolve().parent/'assets'

class Surface(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.hits=[]
        self.setMouseTracking(True)

    def begin(self):
        self.hits=[]
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing,True)
        return p

    def hit(self,x,y,w,h,action,label=''):
        self.hits.append((QRectF(float(x),float(y),float(w),float(h)),action,label))

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            for area,action,label in reversed(self.hits):
                if area.contains(event.position()):
                    action();self.update();event.accept();return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        match=next((label for area,action,label in reversed(self.hits)
                    if area.contains(event.position())),None)
        self.setCursor(Qt.CursorShape.PointingHandCursor if match is not None else Qt.CursorShape.ArrowCursor)
        self.setToolTip(match or '')
        super().mouseMoveEvent(event)

    def workspace(self):
        node=self
        while node is not None:
            if hasattr(node,'select_task') and hasattr(node,'toggle_inspector'):
                return node
            node=node.parentWidget()
        return self.window()

    def demo_notice(self):
        QToolTip.showText(self.mapToGlobal(self.rect().center()),
                          'VISUAL DEMO — функция подключается после утверждения дизайна',self)


class TopBar(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setFixedHeight(52)
        self.mark=QPixmap(str(ASSETS/'approved_mark.png'))
        self.drag_offset=None
        self.live_mode=False

    def paintEvent(self,event):
        p=self.begin();w=self.width()
        gradient(p,1,1,w-2,50,'#252026','#0E0F14',12,stroke='#56443F')
        line(p,22,1,w-25,1,'#CC7A49')
        p.save()
        mask=QPainterPath();mask.addRoundedRect(QRectF(1,1,w-2,50),12,12)
        p.setClipPath(mask)
        g=QLinearGradient(w-455,0,w-130,52)
        for at,cl in ((0,'#16151C'),(.33,'#54291F'),(.64,'#CA7346'),(1,'#261C23')):
            g.setColorAt(at,color(cl))
        p.setBrush(g);p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(w-437,2),QPointF(w-150,2),
                                 QPointF(w-207,50),QPointF(w-494,50)]))
        line(p,w-297,2,w-358,50,'#FFA875',1.5)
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
        txt(p,'TaskTimer 4.0',84,5,183,40,22,C.text,QFont.Weight.DemiBold)
        line(p,276,12,276,40,'#736A72')
        if not (self.live_mode and w < 1100):
            txt(p,'TOMNY LABS',293,5,176,40,18,C.muted)
        if self.live_mode and callable(getattr(self, 'on_mini_player', None)):
            px=w-621
            pill(p,px,12,140,28,'МИНИ-ПЛЕЕР','#302336','#E4C9FF','#A775DB',11,True)
            self.hit(px,9,140,34,self.on_mini_player,'Открыть мини-плеер и скрыть TaskTimer в трей')
        if getattr(self,'application_clock',None) is None:
            pill(p,w-450,13,136,27,'TEST MODE' if self.live_mode else 'VISUAL DEMO','#462B26',C.copper_light,'#98582F',11,True)
        for name,x in [('minimize',w-121),('maximize',w-80),('close',w-39)]:
            icon(p,name,x,17,19,C.text,1.7)
            self.hit(x-9,2,35,47,lambda n=name:self.chrome(n),name)
        p.end()

    def chrome(self,name):
        window=self.window()
        if name=='close':window.close()
        elif name=='minimize':window.showMinimized()
        else:window.showNormal() if window.isMaximized() else window.showMaximized()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self.live_mode and callable(getattr(self,'on_mini_player',None)):
            # A real click target, not a drawn ornament: bypass window dragging.
            if self.width()-621 <= event.position().x() <= self.width()-481 and 9 <= event.position().y() <= 43:
                self.on_mini_player()
                event.accept()
                return
        if event.button()==Qt.MouseButton.LeftButton and event.position().x()<self.width()-143:
            self.drag_offset=event.globalPosition().toPoint()-self.window().frameGeometry().topLeft()
            event.accept();return
        super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if not self.window().isMaximized():
                self.window().move(event.globalPosition().toPoint()-self.drag_offset)
            event.accept();return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self,event):
        self.drag_offset=None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self,event):
        if event.position().x()<self.width()-143:self.chrome('maximize')


class NavigationRail(Surface):
    ITEMS=[('home','Рабочая область'),('file','Личные заметки'),
           ('chart','Аналитика'),('calendar','Календарь'),('folder','Архив'),
           ('sparkle','Хрона'),('settings','Настройки')]
    def __init__(self,parent=None):
        super().__init__(parent)
        self.active=0
        self.setFixedWidth(76)

    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height()
        gradient(p,1,0,w-2,h,'#14161B','#090B10',11,stroke='#3C3032')
        step=56 if h>=700 else 48
        side=48 if h>=700 else 40
        for i,(name,label) in enumerate(self.ITEMS):
            x=(w-side)/2;y=17+step*i
            if i==self.active:
                glow(p,x,y,side,side,C.copper,11,2)
                gradient(p,x,y,side,side,'#533123','#261E20',11,C.copper)
            fg=C.copper_light if i==self.active else C.violet if name=='sparkle' else C.muted
            icon(p,name,x+(side-24)/2,y+(side-24)/2,24,fg,1.9)
            self.hit(x,y,side,side,lambda n=i:self.choose(n),label)
        # Footer decoration removed: every visible rail icon is now actionable.
        p.end()

    def choose(self,i):
        if i:
            QToolTip.showText(self.mapToGlobal(self.rect().center()),
                f'{self.ITEMS[i][1]} — вне границ Visual First',self)
        else:self.active=0
        self.update()


class TaskSidebar(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.current=0
        self.tasks=TASKS
        self.live_mode=False
        self.on_add=None
        self.filter='Неделя'
        self.tz_offset=3
        self.scroll=0
        self.scrollbar=QScrollBar(Qt.Orientation.Vertical,self)
        self.scrollbar.setStyleSheet(SCROLL_STYLE)
        self.scrollbar.valueChanged.connect(self._scroll_changed)
        self.indices=[]
        self.search=QLineEdit(self)
        self.search.setPlaceholderText('Поиск по демонстрационным задачам...')
        self.search.setStyleSheet('QLineEdit {background:#1B1D26;color:#F3F1F2;border:1px solid #4A4047;border-radius:9px;padding:3px 9px;font-size:12px;} QLineEdit:focus {border:1px solid #E69B64;}')
        self.search.textChanged.connect(self.filter_items)
        self.filter_items()

    def filter_items(self):
        query=self.search.text().lower().strip()
        self.indices=[i for i,t in enumerate(self.tasks)
                      if self._matches_period(t,i)
                      and (not query or query in (t.title+' '+t.client).lower())]
        self.scroll=0
        self._sync_scrollbar()
        self.update()

    def _matches_period(self, task, index):
        if self.filter == 'Все':
            return True
        if not self.live_mode:
            # Keep standalone visual demo deterministic without a real database.
            return index in (0, 2) if self.filter == 'Сегодня' else True
        from datetime import datetime, timedelta
        from tabs.time_service import now as application_now
        today = application_now(self.tz_offset).date()
        try:
            deadline = datetime.strptime(task.deadline, '%d.%m.%Y %H:%M').date()
        except (ValueError, TypeError, AttributeError):
            return False
        if self.filter == 'Сегодня':
            return deadline == today
        if self.filter == 'Неделя':
            start = today - timedelta(days=today.weekday())
            end = start + timedelta(days=6)
            # Keep overdue unfinished tasks visible until they are resolved.
            return start <= deadline <= end or (
                deadline < today and task.state not in ('Готово',))
        return True

    def _scroll_changed(self,value):
        self.scroll=value;self.update()

    def _sync_scrollbar(self):
        step=108 if self.width()>=350 else 96 if self.width()>=275 else 87
        page=max(0,self.height()-147)
        self.scrollbar.setGeometry(self.width()-11,141,8,page)
        self.scrollbar.setPageStep(page);self.scrollbar.setSingleStep(step)
        self.scrollbar.setRange(0,max(0,len(self.indices)*step-7-page))
        self.scrollbar.setValue(self.scroll)
        self.scrollbar.setVisible(self.scrollbar.maximum()>0)

    def set_filter(self,value):
        self.filter=value;self.filter_items()

    def resizeEvent(self,event):
        self.search.setGeometry(12,57,max(10,self.width()-24),32)
        super().resizeEvent(event)

    def paintEvent(self,event):
        self._sync_scrollbar()
        p=self.begin();w=self.width();h=self.height()
        gradient(p,1,0,w-2,h,'#1A1B24','#0F1218',12,stroke='#413A40')
        txt(p,'Задачи',14,9,w-106,40,T.sidebar_heading,C.text,QFont.Weight.DemiBold)
        count=str(len(self.indices))
        count_width=max(27,QFontMetrics(paint_font(13,QFont.Weight.DemiBold)).horizontalAdvance(count)+14)
        pill(p,99,18,count_width,24,count,'#45424D',C.text,None,13,True)
        icon(p,'plus',w-38,20,22,C.text)
        self.hit(w-48,7,40,42,self.on_add if self.live_mode and self.on_add else self.demo_notice,
                 'Создать задачу' if self.live_mode else 'Создание задачи — только после интеграции')
        filters=[('Неделя',.40),('Сегодня',.31),('Все',.29)]
        x=11;usable=w-22
        for name,fraction in filters:
            bw=usable*fraction-5
            active=self.filter==name
            if active:gradient(p,x,100,bw,32,'#874825','#40271F',10,C.copper)
            else:rect(p,x,100,bw,32,'#262832',9,stroke='#45424B')
            txt(p,name,x+4,101,bw-8,30,T.filter_label,
                C.copper_light if active else C.text,
                QFont.Weight.DemiBold if active else QFont.Weight.Normal,'center',True)
            self.hit(x,100,bw,32,lambda n=name:self.set_filter(n),f'Фильтр: {name}')
            x+=bw+7
        list_top=141
        p.save();p.setClipRect(QRectF(7,list_top,w-14,h-list_top-6))
        y=list_top-self.scroll
        for idx in self.indices:
            task=self.tasks[idx]
            ch=101 if w>=350 else 89 if w>=275 else 80
            x=10;cw=w-(26 if self.scrollbar.isVisible() else 20)
            if y+ch>=list_top-7 and y<h:
                selected=self.current==idx
                tone=('#244C38','#14291F',C.green) if task.state=='В работе' else ('#532A32','#2C181F',C.red) if task.state=='Просрочено' else None
                if tone:
                    gradient(p,x,y,cw,ch,tone[0],tone[1],11,tone[2])
                    if selected:glow(p,x+2,y+2,cw-4,ch-4,tone[2],11,2)
                elif selected:
                    glow(p,x+2,y+2,cw-4,ch-4,C.copper,11,2)
                    gradient(p,x,y,cw,ch,'#513124','#211D24',11,C.copper)
                else:
                    gradient(p,x,y,cw,ch,'#292A32','#171A22',10,stroke='#49424A')
                bar=C.green if task.color=='green' else C.red if task.color=='red' else C.copper
                rect(p,x,y+5,3,ch-10,bar,1)
                dense=ch<88
                tag=getattr(task,'tag_color','')
                if tag and color(tag).isValid():rect(p,x+cw-19,y+10,9,9,tag,3,stroke='#A09AA6')
                txt(p,task.title,x+13,y+(4 if dense else 6),cw-42 if tag else cw-24,20 if dense else 23,
                    T.card_title_dense if dense else T.card_title_compact if w<350 else T.card_title_wide,
                    C.text,QFont.Weight.DemiBold,elide=True)
                client_y=y+(24 if dense else 34)
                icon(p,'user',x+12,client_y,14,C.muted)
                txt(p,task.client,x+31,client_y-3,cw-116,19 if dense else 20,12,C.muted,elide=True)
                labels={'Пауза':'#343139','В работе':'#1A4430','Ожидает':'#343139','Готово':'#1A4430',
                        'План':'#2E2F39','Просрочено':'#602B2F'}
                sw={'Пауза':66,'В работе':75,'Ожидает':71,'Готово':61,'План':51,'Просрочено':86}[task.state]
                pill(p,x+cw-sw-7,client_y-2,sw,18 if dense else 19,task.state,labels[task.state],
                    C.red if task.state=='Просрочено' else C.green if task.state=='Готово' else
                    C.green if task.state=='В работе' else C.muted,None,11)
                meta_y=y+(43 if dense else 54)
                txt(p,task.deadline,x+13,meta_y,cw*.59,17,11,
                    C.copper if selected else C.muted,elide=True)
                txt(p,(task.timer_display if self.live_mode else
                       task.elapsed+((' / '+task.planned) if task.planned else '')), 
                    x+cw-117,meta_y,107,17,11,C.text,align='right')
                if task.percent is not None:
                    progress_y=y+ch-(11 if dense else 15)
                    progress(p,x+13,progress_y,cw-60,5 if dense else 6,task.percent,
                             C.green if task.color=='green' else C.red if task.color=='red' else C.copper)
                    txt(p,str(task.percent)+'%',x+cw-47,progress_y-8,38,19,11,C.text,align='right')
                hit_top=max(y,list_top);hit_bottom=min(y+ch,h-6)
                if hit_bottom>hit_top:self.hit(x,hit_top,cw,hit_bottom-hit_top,lambda j=idx:self.workspace().select_task(j),task.title)
            y+=ch+7
        p.restore()
        if not self.indices:
            txt(p,'Нет задач',16,169,w-32,42,14,C.muted,align='center')
        p.end()

    def wheelEvent(self,event):
        self._sync_scrollbar()
        delta=event.pixelDelta().y() or event.angleDelta().y()/120*self.scrollbar.singleStep()
        self.scrollbar.setValue(self.scrollbar.value()-int(delta))
        event.accept()



class TaskHeader(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.current=0
        self.tasks=TASKS
        self.live_mode=False
        self.on_timer_action=None
        self.on_edit=None

    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height()
        task=self.tasks[self.current] if 0<=self.current<len(self.tasks) else None
        gradient(p,1,1,w-2,h-2,'#25252E','#171820',13,stroke='#584849')
        narrow=w<810
        left=w*(.54 if narrow else .56)
        txt(p,'ЗАДАЧА · '+getattr(self,'profile_badge','TEST MODE') if self.live_mode else 'ЗАДАЧА · VISUAL DEMO',15,9,left-28,21,11,C.copper,QFont.Weight.DemiBold)
        txt(p,task.title if task else 'Выберите задачу',16,32,left-25,38,T.active_title_compact if narrow else T.active_title_wide,C.text,QFont.Weight.Bold,elide=True)
        icon(p,'edit',left-21,41,17,C.muted)
        if self.live_mode and task and self.on_edit:
            self.hit(left-30,32,30,34,self.on_edit,'Редактировать задачу')
        rect(p,w-249,13,108,28,'#2F2830',8,stroke='#574C55')
        icon(p,'list',w-240,18,17,C.muted)
        txt(p,'Инспектор',w-220,15,70,24,11,C.text,align='center')
        self.hit(w-249,13,108,28,self.workspace().toggle_inspector,'Показать или скрыть инспектор')
        pill(p,w-133,14,118,27,task.state if task else 'Нет задачи',
             '#1A4430' if task and task.state=='В работе' else '#602B2F' if task and task.state=='Просрочено' else '#38313A',
             C.green if task and task.state=='В работе' else C.red if task and task.state=='Просрочено' else C.text,'#91512C',12,True)
        y=h-64
        m1=max(170,(left-36)/2)
        gradient(p,14,y,m1,51,'#36313B','#1D1F27',10,stroke='#584A4E')
        icon(p,'user',22,y+16,19,C.muted)
        txt(p,'Клиент',47,y+3,m1-55,17,11,C.muted)
        txt(p,task.client if task else '—',47,y+19,m1-55,25,T.header_client,C.text,QFont.Weight.DemiBold,elide=True)
        mx=m1+22;mw=max(132,left-mx-8)
        gradient(p,mx,y,mw,51,'#36313B','#1D1F27',10,stroke='#584A4E')
        icon(p,'calendar',mx+8,y+16,18,C.muted)
        txt(p,'Срок',mx+33,y+3,mw-41,17,11,C.muted)
        txt(p,task.deadline if task else '—',mx+33,y+19,mw-41,25,T.deadline_compact if narrow else T.deadline_wide,
            C.copper,QFont.Weight.DemiBold,elide=True)
        tx=left+9;remaining=w-tx-14;tw=remaining*.51
        gradient(p,tx,y,tw,51,'#36323B','#1D1F27',10,stroke='#50464B')
        icon(p,'clock',tx+8,y+16,20,C.text)
        txt(p,(task.timer_caption if self.live_mode and task else 'ЗАТРАЧЕНО'),
            tx+34,y+2,tw-41,18,10,C.muted)
        txt(p,(task.timer_display if self.live_mode else task.elapsed+':11') if task else '--:--:--',
            tx+34,y+19,tw-42,27,19,C.text,QFont.Weight.Bold,elide=True)
        bx=tx+tw+7;bw=remaining-tw-7
        gradient(p,bx,y,bw,51,'#5D382A','#231D23',10,stroke='#855638')
        single=min(52,max(22,(bw-20)/3));gap=(bw-3*single)/4
        for i,name in enumerate(('play','check','calendar') if self.live_mode else ('pause','stop','reset')):
            xx=bx+gap+(single+gap)*i
            if i==0:
                glow(p,xx,y+7,single,37,C.copper,9,2)
                gradient(p,xx,y+7,single,37,'#CE8146','#63351F',8,C.copper_light)
            else:gradient(p,xx,y+7,single,37,'#35323D','#1C1B23',8,stroke='#534A52')
            icon(p,name,xx+(single-17)/2,y+17,17,C.text)
            if self.live_mode:
                if task and self.on_timer_action:
                    self.hit(xx,y+7,single,37,lambda n=i:self.on_timer_action(n),
                             ('Взять в работу','Успешно завершить этап','Перенести срок')[i])
            else:self.hit(xx,y+7,single,37,self.demo_notice,'Таймер — только визуальная демонстрация')
        p.end()


class NotesPanel(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.text=QTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setUndoRedoEnabled(False)
        self.text.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.text.setStyleSheet('QTextEdit {background:#151922;color:#F3F1F2;border:none;font-family:"Segoe UI";font-size:13px;selection-background-color:#69452E;padding:3px;} QScrollBar:vertical {background:#151922;width:8px;} QScrollBar::handle:vertical {background:#58515A;border-radius:4px;}')
        self.live_mode=False
        self.on_format=None
        self.set_task(0)

    def resizeEvent(self,event):
        self.text.setGeometry(13,52,max(1,self.width()-26),max(1,self.height()-65))
        super().resizeEvent(event)

    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height()
        gradient(p,1,1,w-2,h-2,'#292832','#151922',13,stroke='#4B434C')
        icon(p,'file',17,12,22,C.text)
        txt(p,'Заметки',47,5,w-165,38,T.section_heading,C.text,QFont.Weight.DemiBold)
        for i,name in enumerate(('list','maximize','more')):
            x=w-114+36*i
            icon(p,name,x,16,18,C.muted)
            self.hit(x-5,8,30,29,
                    (lambda j=i:self.on_format(j)) if self.live_mode and self.on_format else self.demo_notice,
                    'Форматирование заметок' if self.live_mode else 'Панель редактора — визуальная демонстрация')
        line(p,14,46,w-14,46,'#45424B')
        p.end()

    def set_task(self,index):
        if index==0:
            text='''<div style="font-size:15px;line-height:1.5;color:#F3F1F2">
            <p>• &nbsp;<b>Проверил регламентные задания в 1С:</b><br>
            &nbsp;&nbsp;&nbsp;&nbsp;◦ Все ключевые задания на месте.<br>
            &nbsp;&nbsp;&nbsp;&nbsp;◦ Есть 1 задание с ошибками (лог прилагается).</p>
            <p>• &nbsp;<b>Обновил настройки расписания:</b><br>
            &nbsp;&nbsp;&nbsp;&nbsp;◦ Скорректировал периодичность (с 30 на 15 мин).<br>
            &nbsp;&nbsp;&nbsp;&nbsp;◦ Добавил уведомление при ошибке.</p>
            <p>• &nbsp;Осталось протестировать выполнение и<br>
            &nbsp;&nbsp;&nbsp;&nbsp;зафиксировать результат в журнале.</p></div>'''
        else:
            descriptions={1:'Перед обновлением согласовать время резервного копирования и проверить расширения.',
                          2:'Проверена целостность базы. Следующий шаг — анализ фоновых заданий.',
                          3:'Проверить исходящие документы и обмен ЭДО.',
                          4:'Собрать журнал диагностики и проверить подключение к серверу.',
                          5:'Проверить параметры печати и доступность принтеров.'}
            text=f'<div style="font-size:15px;color:#F3F1F2"><p><b>ДЕМО-ЗАПИСЬ</b></p><p>{descriptions.get(index,"")}</p><p>Демонстрационные данные, без сохранения.</p></div>'
        self.text.setHtml(text)


class InspectorPanel(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.current=0
        self.checked=[False,False,False]
        self.tab='Чек-лист'
        self.thumb=QPixmap()
        self.live_mode=False
        self.check_entries=CHECKLIST
        self.history_entries=HISTORY
        self.history_scrollbar=QScrollBar(Qt.Orientation.Vertical,self)
        self.history_scrollbar.setStyleSheet(SCROLL_STYLE)
        self.history_scrollbar.valueChanged.connect(lambda _:self.update())
        self._history_rect=QRectF()
        self.files_entries=[]
        self.on_check_change=None
        self.on_add_check=None
        self.on_open_file=None

    def set_task(self,index):
        self.current=index;self.checked=[False,False,False];self.update()

    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height()
        self.history_scrollbar.setVisible(h>=292 or self.tab=="История")
        if h<292:self.draw_tabs(p,w,h)
        elif h<398:self.draw_tight(p,w,h)
        else:self.draw_full(p,w,h)
        p.end()

    def card(self,p,x,y,w,h,label,ic):
        gradient(p,x,y,w,h,'#282832','#161820',11,stroke='#48424B')
        icon(p,ic,x+12,y+10,20,C.text)
        txt(p,label,x+41,y+3,w-96,34,T.inspector_heading,C.text,QFont.Weight.DemiBold,elide=True)
        line(p,x+12,y+40,x+w-12,y+40,'#45414A')
        return y+43

    def checks(self,p,x,y,w,h,tight):
        base=self.card(p,x,y,w,h,f'Чек-лист  {sum(self.checked)}/{len(self.check_entries)}','check')
        step=23 if tight else 28
        if self.live_mode and self.on_add_check:
            icon(p,'plus',x+w-26,y+11,17,C.copper)
            self.hit(x+w-36,y+5,32,31,self.on_add_check,'Добавить пункт чек-листа')
        for i,label in enumerate(self.check_entries):
            yy=base+i*step
            if yy+step>y+h+4:break
            rect(p,x+14,yy+3,17,17,'#16171D',4,stroke=C.copper_light if self.checked[i] else '#9293A0')
            if self.checked[i]:icon(p,'check',x+15,yy+4,15,C.copper)
            txt(p,label,x+42,yy,w-51,step,12 if tight else 14,C.text,elide=True)
            self.hit(x+11,yy,w-22,step,lambda j=i:self.flip(j),
                     'Изменить пункт чек-листа' if self.live_mode else 'Демонстрационный чек-лист')

    def flip(self,i):
        self.checked[i]=not self.checked[i]
        if self.live_mode and self.on_check_change:
            self.on_check_change(i,self.checked[i])

    def history(self,p,x,y,w,h,tight):
        base=self.card(p,x,y,w,h,'История','history')
        if not tight:txt(p,'Все записи ›',x+w-105,y+4,94,34,11,C.muted,align='right')
        step=19 if tight else 27
        page=max(0,int(y+h-base-7))
        bar=self.history_scrollbar
        bar.setGeometry(int(x+w-12),int(base),8,page)
        bar.setPageStep(page);bar.setSingleStep(step)
        bar.setRange(0,max(0,len(self.history_entries)*step-page))
        bar.setVisible(bar.maximum()>0)
        self._history_rect=QRectF(x,base,w,page)
        p.save();p.setClipRect(QRectF(x+8,base,w-24,page))
        line(p,x+24,base,x+24,base+page,C.copper,1.4)
        for i,(time,name) in enumerate(self.history_entries):
            yy=base+i*step-bar.value()
            if yy+step<base or yy>base+page:continue
            rect(p,x+21,yy+10,7,7,C.copper,4)
            txt(p,time,x+38,yy,42,step,11,C.muted)
            txt(p,name,x+84,yy,w-105,step,11 if tight else 13,C.text,elide=True)
        p.restore()

    def wheelEvent(self,event):
        if self._history_rect.contains(event.position()):
            bar=self.history_scrollbar
            delta=event.pixelDelta().y() or event.angleDelta().y()/120*bar.singleStep()*3
            bar.setValue(bar.value()-int(delta));event.accept();return
        super().wheelEvent(event)

    def files(self,p,x,y,w,h,tight):
        base=self.card(p,x,y,w,h,f'Скриншоты и файлы  {len(self.files_entries)}','image')
        thumbh=max(28,min(62,y+h-base-9))
        thumbw=88 if tight else 108
        if not self.files_entries:
            txt(p,'Нет скриншотов',x+13,base+6,w-26,28,12,C.muted)
            return
        filename,metadata,path=self.files_entries[0]
        if not self.thumb.isNull():
            p.drawPixmap(QRectF(x+13,base+5,thumbw,thumbh),self.thumb,QRectF(self.thumb.rect()))
        tx=x+thumbw+22
        txt(p,filename,tx,base+6,w-(tx-x)-9,22,11 if tight else 13,C.text,QFont.Weight.DemiBold,elide=True)
        txt(p,metadata,tx,base+27,w-(tx-x)-9,21,11,C.muted,elide=True)
        self.hit(x+10,base+5,w-20,max(26,y+h-base-5),
                 (lambda:self.on_open_file(path)) if self.live_mode and self.on_open_file else self.demo_notice,
                 'Открыть скриншот' if self.live_mode else 'Демо-превью. Реального файла нет.')

    def draw_full(self,p,w,h):
        gap=8;avail=h-gap*2
        first=int(avail*.35);second=int(avail*.31);third=avail-first-second
        self.checks(p,0,0,w,first,False)
        self.history(p,0,first+gap,w,second,False)
        self.files(p,0,first+second+2*gap,w,third,False)

    def draw_tight(self,p,w,h):
        gap=7;first=int(h*.38);second=int(h*.29);third=h-first-second-2*gap
        self.checks(p,0,0,w,first,True)
        self.history(p,0,first+gap,w,second,True)
        self.files(p,0,first+second+2*gap,w,third,True)

    def draw_tabs(self,p,w,h):
        labels=['Чек-лист','История','Файлы'];each=(w-10)/3
        for i,label in enumerate(labels):
            x=5+each*i;active=label==self.tab
            rect(p,x,1,each-4,30,'#533422' if active else '#282831',8,
                 stroke=C.copper if active else '#3C3943')
            txt(p,label,x,3,each-4,25,11,C.text,QFont.Weight.Normal,'center',True)
            self.hit(x,1,each-3,31,lambda v=label:self.choose_tab(v),'Переключение демо-панели')
        if self.tab=='Чек-лист':self.checks(p,0,38,w,h-38,True)
        elif self.tab=='История':self.history(p,0,38,w,h-38,True)
        else:self.files(p,0,38,w,h-38,True)

    def choose_tab(self,name):self.tab=name


class AthenaPanel(Surface):
    """Independent, clearly readable Athena visual zone (demonstration only).

    The compact mode keeps the original 87 logical-pixel height: its subtitle
    sits on the first row, never underneath the editable QLineEdit.
    """
    def __init__(self,parent=None):
        super().__init__(parent)
        self.query=QLineEdit(self)
        self.query.setObjectName('v4AthenaVisualQuery')
        self.query.setPlaceholderText('Спросите Хрону: как ускорить проверку заданий?...')
        self.query.setStyleSheet("""QLineEdit#v4AthenaVisualQuery {
            background-color:#21182C;
            color:#F7F0FF;
            selection-background-color:#8555AA;
            border:1px solid #AA78C7;
            border-radius:10px;
            padding:5px 13px;
            font-family:"Segoe UI";
            font-size:14px;
            font-weight:500;
        }
        QLineEdit#v4AthenaVisualQuery:focus {
            background-color:#291B38;
            border:2px solid #D3A6FF;
        }""")
        self.query.setToolTip('VISUAL DEMO — текст остаётся только в этом окне и не отправляется')
        self.live_mode=False
        self.on_query=None

    def resizeEvent(self,event):
        w=self.width();h=self.height()
        if h<110:
            # Fixed at 87 px in compact workspace; row 1 ends at y=39.
            self.query.setGeometry(14,45,max(70,w-28),32)
        else:
            self.query.setGeometry(17,h-57,max(190,int(w*.56)),43)
        super().resizeEvent(event)

    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height();small=h<110
        # The glow is local to Athena, never changes the neighbouring panels.
        glow(p,4,4,w-8,h-8,C.violet,13,2)
        gradient(p,1,1,w-2,h-2,'#42274F','#1A1424',13,stroke='#9867B1')
        rect(p,3,10,3,h-20,'#B77CF5',2)
        line(p,15,2,max(16,w-16),2,'#9360AF',1)
        # Visible amethyst mark and strong product-name hierarchy.
        glow(p,14,11,27 if small else 32,27 if small else 32,C.violet,8,2)
        icon(p,'sparkle',15,10 if small else 15,27 if small else 33,'#D8A6FF',2.0)
        if small:
            txt(p,'Хрона',53,7,94,29,21,'#FFFFFF',QFont.Weight.Bold)
            # Subtitle shares the title row; it no longer intersects the input.
            action_left=w-209
            label_width=(action_left-157) if action_left>=405 else (w-172)
            if label_width>60:
                txt(p,'AI-ПОМОЩНИК · '+getattr(self,'profile_badge','TEST MODE') if self.live_mode else 'AI-ПОМОЩНИК · VISUAL DEMO',153,11,label_width,22,
                    11,'#CEACEC',QFont.Weight.DemiBold,elide=True)
            if action_left>=405:
                for i,(name,symbol) in enumerate((('Анализ','chart'),('Шаги','list'))):
                    x=action_left+i*99
                    gradient(p,x,9,92,28,'#674074','#30233B',9,stroke='#996BB7')
                    icon(p,symbol,x+10,16,15,'#E2B9FF',1.6)
                    txt(p,name,x+31,10,52,26,12,'#F6E8FF',QFont.Weight.DemiBold,elide=True)
                    self.hit(x,9,92,28,lambda value=name:self.suggest(value),
                             f'{name}: локальная демо-подсказка')
            # Top/bottom sections are separated without consuming more height.
            line(p,16,41,max(17,w-16),41,'#61446E',1)
        else:
            txt(p,'Хрона',57,11,164,32,25,'#FFFFFF',QFont.Weight.Bold)
            txt(p,'AI-ПОМОЩНИК · '+getattr(self,'profile_badge','TEST MODE') if self.live_mode else 'AI-ПОМОЩНИК · VISUAL DEMO',57,45,243,21,
                12,'#DAB5F3',QFont.Weight.DemiBold)
            if w>760:
                pill(p,302,18,min(305,max(180,w*.25)),31,
                     'Анализ   ✦   Рекомендации   ✦   Автоматизация',
                     '#4B315A','#E4C4FF','#785493',12,True)
            buttons=[('Проанализируй задачу','bolt'),('Предложи шаги','list'),
                     ('Проверь риски','calendar'),('Оптимизируй время','sparkle')]
            start=max(615,w-477)
            bw=max(65,(w-start-25)/2)
            for i,(label,symbol) in enumerate(buttons):
                x=start+(i%2)*(bw+9);y=11+(i//2)*49
                gradient(p,x,y,bw,38,'#50395F','#292236',11,stroke='#8861A2')
                icon(p,symbol,x+10,y+11,18,'#D7ACFF')
                txt(p,label,x+34,y+2,bw-41,34,12,'#F6E9FF',elide=True)
                self.hit(x,y,bw,38,lambda v=label:self.suggest(v),
                         'Локальная демо-подсказка')
        p.end()

    def suggest(self,text):
        if self.live_mode and self.on_query:
            self.on_query(text)
        else:self.query.setText(text+' — демонстрация, без отправки')


class ActionsBar(Surface):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.live_mode=False
        self.on_action=None

    ACTIONS=[('Завершить задачу','check'),('Отложить','pause'),('Создать подзадачу','arrow'),
             ('Связать','link'),('1С','folder'),('Регламенты','list'),('+ Тег','plus')]
    def paintEvent(self,event):
        p=self.begin();w=self.width();h=self.height()
        gradient(p,1,1,w-2,h-2,'#25242C','#111218',11,stroke='#3C353D')
        small=w<920
        live_actions=[('Успешно','check'),('Перенести','calendar'),
                      ('Скриншот','image'),('Завершить','stop')]
        visible=live_actions if self.live_mode else (self.ACTIONS[:4] if small else self.ACTIONS)
        desired=([173,138,180,117] if small else
                 [208,162,218,126] if self.live_mode else [208,162,218,126,83,146,92])
        gap=7;factor=min(1,(w-20-(len(visible)-1)*gap-35*(1 if small else 0))/sum(desired))
        x=10;bh=min(44,h-12);y=(h-bh)/2
        for i,(label,symbol) in enumerate(visible):
            bw=desired[i]*factor
            if i==0:
                glow(p,x,y,bw,bh,C.copper,9,2)
                gradient(p,x,y,bw,bh,'#B46935','#5B321E',10,C.copper)
            else:gradient(p,x,y,bw,bh,'#34323D','#1D1D25',10,stroke='#514751')
            icon(p,symbol,x+10,y+12,20,C.copper_light if i==0 else C.text)
            txt(p,label,x+35,y,bw-40,bh,T.action_compact if small else T.action_wide,C.text,
                QFont.Weight.DemiBold if i==0 else QFont.Weight.Normal,elide=True)
            self.hit(x,y,bw,bh,(lambda j=i:self.on_action(j)) if self.live_mode and self.on_action else self.demo_notice,
                     'Действие TaskTimer' if self.live_mode else 'Действие будет подключено только после визуальной приёмки')
            x+=bw+gap
        if small:
            txt(p,'⋯',w-39,4,28,h-8,23,C.muted,align='center')
            self.hit(w-42,4,38,h-8,
                     (lambda:self.on_action(4)) if self.live_mode and self.on_action else self.demo_notice,
                     'Дополнительные команды' if self.live_mode else 'Другие команды — позже')
        p.end()
