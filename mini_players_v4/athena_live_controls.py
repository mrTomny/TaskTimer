"""Functional controls over approved Athena artwork. No extra task timers."""
from datetime import timedelta
from html import escape
from urllib.parse import quote, unquote
from PyQt6.QtCore import Qt, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QPolygonF
from PyQt6.QtWidgets import QPushButton, QMenu, QLabel
from tabs.time_service import now, normalize_datetime
from visual_prototype_v4.live_adapter import view_task, hms

MINI_MENU_STYLE = '''QMenu {background:#21182F;color:#F0E5FA;border:1px solid #9F72BA;padding:5px;}
QMenu::item {padding:7px 18px;border-radius:5px;} QMenu::item:selected {background:#603B7E;}
QMenu::separator {height:1px;background:#644975;margin:4px;}'''


class AthenaRailButton(QPushButton):
    """Paint a real selected state over the baked-in chat selection."""
    def __init__(self, key, parent):
        super().__init__(parent);self.key=key

    def paintEvent(self,event):
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(),QColor('#21162F'))
        painter.setBrush(QColor('#693C83' if self.isChecked() else '#33223F' if self.underMouse() else '#21162F'))
        painter.setPen(QPen(QColor('#C798DF' if self.isChecked() else '#21162F'),1))
        painter.drawRoundedRect(QRectF(1,1,self.width()-2,self.height()-2),8,8)
        size=max(16,round(self.height()*.55))
        painter.translate((self.width()-size)/2,(self.height()-size)/2);painter.scale(size/20,size/20)
        if self.key in ('chat','tasks'):
            painter.setPen(QPen(QColor('#EEE0FA'),1.5));painter.setBrush(Qt.BrushStyle.NoBrush)
            if self.key=='chat':
                painter.drawRoundedRect(QRectF(2,3,16,12),2,2)
                painter.drawPolyline(QPolygonF([QPointF(6,15),QPointF(6,19),QPointF(10,15)]))
            else:
                for y in (4,9,14):
                    painter.drawPolyline(QPolygonF([QPointF(2,y),QPointF(10,y+4),QPointF(18,y),QPointF(10,y-4),QPointF(2,y)]))
        else:
            from visual_prototype_v4.paintkit import icon
            icon(painter,{'calendar':'calendar','analytics':'chart','settings':'settings'}[self.key],0,0,20,'#EEE0FA',1.5)
        painter.end()


class AthenaLiveControls:
    def _init_live_controls(self):
        self._panel = 'chat'
        self._panel_day = now(getattr(self._host, 'tz_offset', 3)).date()
        self._live_buttons = {}
        self._live_status = QLabel('Локальный помощник',self)
        self._live_status.setStyleSheet('color:#DED0EE;background:#100D1C;font:12px "Segoe UI";')
        self._live_status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,True)
        def button(key, tip, callback):
            widget = AthenaRailButton(key,self) if key in ('chat','calendar','tasks','analytics','settings') else QPushButton(self)
            widget.setObjectName('athenaControl_' + key)
            widget.setAccessibleName(tip); widget.setToolTip(tip)
            widget.setCursor(Qt.CursorShape.PointingHandCursor)
            widget.setStyleSheet('QPushButton {background:transparent;border:0;border-radius:8px;}'
                                'QPushButton:hover {background:rgba(185,129,224,55);}'
                                'QPushButton:checked {border:1px solid #C29BE8;background:rgba(119,68,164,65);}')
            widget.clicked.connect(callback)
            self._live_buttons[key] = widget
        for key, title in [('chat','Диалог'),('calendar','Календарь'),('tasks','Задачи'),
                           ('analytics','Сводка'),('settings','Настройки Хроны')]:
            button(key,title,lambda checked=False,k=key:self.open_panel(k))
            self._live_buttons[key].setCheckable(True)
        button('pin','Закрепить поверх окон',self.toggle_topmost)
        button('gear','Настройки мини-плеера',self._mini_settings)
        button('compact','Свернуть в капсулу',lambda:self.set_mode('capsule'))
        button('quick','Показать задачи на сегодня',lambda:self.send_query('Покажи задачи на сегодня'))
        self._live_buttons['quick'].setText('Покажи задачи на сегодня')
        self._live_buttons['quick'].setStyleSheet('QPushButton {color:#F1E8FF;background:#503163;border:1px solid #A477BD;border-radius:9px;} QPushButton:hover {background:#71458C;}')
        button('capsule_chat','Открыть диалог',lambda:self.open_panel('chat'))
        button('overview_chat','Открыть диалог',lambda:self.open_panel('chat'))
        for i, panel in enumerate(('tasks','calendar','analytics')):
            button('card'+str(i),'Открыть '+{'tasks':'задачи','calendar':'календарь','analytics':'сводку'}[panel],lambda checked=False,k=panel:self.open_panel(k))
        self._dialog_messages.anchorClicked.connect(self._panel_link)
        self._layout_live_controls()

    def _layout_live_controls(self):
        if not hasattr(self,'_live_buttons'):return
        for widget in self._live_buttons.values():widget.hide()
        self._live_status.setVisible(self._mode=='dialog')
        if self._mode=='dialog':
            self._live_status.setGeometry(*(round(v*self._scale) for v in (230,40,280,23)))
            self._live_status.raise_()
        boxes={}
        if self._mode=='dialog':
            boxes.update({k:(3,52+i*48,61,46) for i,k in enumerate(('chat','calendar','tasks','analytics','settings'))})
            boxes.update(pin=(512,8,33,39),gear=(547,8,33,39),compact=(582,8,32,39),quick=(389,74,251,40))
        elif self._mode=='capsule':
            boxes.update(pin=(359,6,34,29),capsule_chat=(383,37,43,39))
        elif self._mode=='overview':
            boxes.update(pin=(334,10,33,35),gear=(369,10,33,35),overview_chat=(18,184,415,39))
            boxes.update({f'card{i}':(135+i*106,81,95,87) for i in range(3)})
        for key,box in boxes.items():
            w=self._live_buttons[key];w.setGeometry(*(round(v*self._scale) for v in box));w.show();w.raise_()
            if key in ('chat','calendar','tasks','analytics','settings'):w.setChecked(key==self._panel or (key=='tasks' and self._panel=='detail'))
        self._mini_close_button.raise_()

    def open_panel(self, panel):
        if panel not in ('chat','calendar','tasks','analytics','settings'):raise ValueError('Unknown Athena panel')
        self._panel=panel
        if self._mode!='dialog':self.set_mode('dialog')
        self._layout_chat();self._layout_live_controls()
        self._render_chat()

    def _render_panel(self):
        tasks=list(self._task_repo.get_all())
        tz=getattr(self._host,'tz_offset',3)
        views=[view_task(t,tz_offset=tz) for t in tasks]
        link=lambda key,title:'<a style="color:#D7B6FF" href="athena:'+key+'">'+escape(title)+'</a>'
        if self._panel=='detail':
            task=self._task_repo.get_by_id(self._detail_id)
            if task is None or getattr(task,'deleted',False):
                rows=['Задача недоступна.',link('tasks','К списку задач')]
            else:
                view=view_task(task,tz_offset=tz)
                from unified_v4.athena_task_context import selected_task_context
                import json
                data=json.loads(selected_task_context(task))
                rows=['<b>'+escape(view.title)+'</b>',escape(view.client)+' · '+escape(view.state),
                      'Срок: '+escape(view.deadline), 'Затрачено: '+escape(view.elapsed),
                      escape(data['notes']).replace('\n','<br>')]
                rows += [('✓ ' if x['completed'] else '□ ')+escape(x['text']) for x in data['checklist']]
                rows += [escape(x['action']) for x in data['history'][-5:]]
                if task.status not in ('Завершено','Успешно','Выполнено'):
                    rows.append(link('toggle/'+quote(str(task.id),safe=''),'Пауза' if task.status=='В работе' else 'Начать'))
                rows.append(link('tasks','К списку задач'))
        elif self._panel=='calendar':
            rows=['<b>Календарь · '+self._panel_day.strftime('%d.%m.%Y')+'</b>',
                  link('prev','← День')+' · '+link('today','Сегодня')+' · '+link('next','День →')]
            from unified_v4.calendar_live_model import project_calendar_tasks
            entries=project_calendar_tasks(tasks,getattr(self._task_repo,'get_archive',lambda:[])(),now=now(tz))
            selected=sorted((entry for entry in entries if entry.day==self._panel_day),key=lambda entry:entry.time)
            rows += [escape(entry.time)+' · '+link('open/'+quote(entry.task_id,safe=''),entry.title)+
                     ' — '+escape('Завершённый этап' if entry.archived else next((v.state for v in views if v.id==entry.task_id),entry.raw_status))
                     for entry in selected]
            if not selected:rows.append('На эту дату задач нет.')
        elif self._panel=='tasks':
            rows=['<b>Задачи · '+str(len(tasks))+'</b>']
            for task,view in zip(tasks,views):
                ident=quote(str(task.id),safe='')
                rows.append(link('open/'+ident,view.title)+'<br>'+escape(view.state)+' · '+escape(view.timer_display)+
                            ' · '+link('toggle/'+ident,'Пауза' if task.status=='В работе' else 'Начать'))
            if not tasks:rows.append('Активных задач нет.')
        elif self._panel=='analytics':
            from collections import Counter
            counts=Counter(v.state for v in views)
            rows=['<b>Текущая сводка</b>']+[escape(key)+': '+str(value) for key,value in sorted(counts.items())]
            rows.append('Накоплено в активных задачах: '+hms(sum(max(0,t.time_spent) for t in tasks)))
            rows.append('Сводка по текущим активным задачам.')
        else:
            rows=['<b>Настройки Хроны</b>',link('options','Размер, режим, текст и закрепление'),
                  link('cancel','Отменить текущий запрос'),link('context','Включить/выключить контекст выбранной задачи')]
            if self._shared_conversation:
                rows.append('Контекст задачи: '+('включён' if self._shared_conversation.use_task_context else 'выключен'))
        markup='<div style="color:#F1E8FF">'+''.join('<p>'+row+'</p>' for row in rows)+'</div>'
        if markup != getattr(self,'_panel_html',None):
            bar=self._dialog_messages.verticalScrollBar();position=bar.value()
            self._dialog_messages.setHtml(markup);bar.setValue(position)
            self._panel_html=markup

    def _panel_link(self, url):
        if url.scheme()!='athena':return
        key=url.toString()[len('athena:'):]
        if key.startswith('model/'):
            if self._shared_conversation:self._shared_conversation.submit(unquote(key.split('/',1)[1]))
            return
        if key=='tasks':self.open_panel('tasks');return
        if key in ('prev','next','today'):
            self._panel_day=now(getattr(self._host,'tz_offset',3)).date() if key=='today' else self._panel_day+timedelta(days=1 if key=='next' else -1)
            self._render_panel();return
        if key=='options':self._mini_settings();return
        if key=='cancel':
            self.cancel_query()
            self.refresh_shared_history();return
        if key=='context':
            if self._shared_conversation:self._shared_conversation.use_task_context=not self._shared_conversation.use_task_context
            self._render_panel();return
        if '/' not in key:return
        action,ident=key.split('/',1);ident=unquote(ident)
        task=self._task_repo.get_by_id(ident)
        if task is None or getattr(task,'deleted',False):self._render_panel();return
        if action=='open':
            self._detail_id=ident;self._panel='detail';self._render_panel()
        elif action=='toggle':
            if task.status in ('Завершено','Успешно','Выполнено'):return
            if self._home.flush_notes() is False:return
            control=getattr(self._host,'controller',None)
            if control:
                method=control.handle_pause_task if task.status=='В работе' else control.handle_start_work
                if not method(task):self._save_warning=control.last_error
            self._render_panel()

    def _mini_settings(self):
        from .athena_reference import MODES,MODE_LABELS,SCALES
        menu=QMenu(self)
        menu.setStyleSheet(MINI_MENU_STYLE)
        for mode in MODES:
            item=menu.addAction(MODE_LABELS[mode]);item.setCheckable(True);item.setChecked(self._mode==mode)
            item.triggered.connect(lambda checked=False,m=mode:self.set_mode(m))
        size=menu.addMenu('Размер окна')
        for value in SCALES:
            item=size.addAction(f'{round(value*100)}%');item.triggered.connect(lambda checked=False,v=value:self.set_scale(v))
        text=menu.addMenu('Размер текста')
        for value in (12,14,16):text.addAction(str(value)+' px',lambda v=value:self.set_chat_font_px(v))
        menu.addAction('Открепить' if self._pinned else 'Поверх всех окон',self.toggle_topmost)
        if self._busy:menu.addAction('Отменить запрос',self.cancel_query)
        menu.exec(self.mapToGlobal(self.rect().center()))

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and self._press_point is not None:
            click=(event.position().toPoint()-self._press_point).manhattanLength()<6
            self._press_point=None;self._drag_offset=None
            if click:
                if self._mode=='orb':self.open_panel('chat')
                elif self._mode=='capsule':self.set_mode('overview')
            event.accept()
        else:super().mouseReleaseEvent(event)
