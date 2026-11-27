"""Live V4 main-screen integration. Never loaded in the visual-only launcher.

Uses the existing TaskRepository, AppController and events from TaskTimer.
There is deliberately no new persistence layer or timer scheduler here.
"""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QPixmap, QDesktopServices, QTextListFormat
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QMenu

from tabs.events import events
from tabs.task_context import task_context
from tabs.dialogs import ClassicTaskDialog
from .workspace import NewVisualWorkspaceV4
from .live_adapter import view_task, order_live_task_views, history_rows, screenshot_paths, file_info
from unified_v4.profile_mode import ui_text


class LiveWorkspaceV4(NewVisualWorkspaceV4):
    """Only a view; TaskTimer host continues to own all services and persistence."""
    dialog_class = ClassicTaskDialog

    def __init__(self, task_repo, controller, main_win):
        self._live_ready=False
        super().__init__(screen_size='compact')
        self.task_repo=task_repo
        self.controller=controller
        self.main_win=main_win
        self.setParent(main_win)
        self.setWindowFlags(Qt.WindowType.Widget)
        self.setWindowTitle('TaskTimer 4.0 — Рабочая область')
        self._task_id=None
        self._raw_task=None
        self._loaded_notes=''
        self._dirty=False
        self._loading_notes=False
        self._live_ready=True
        from unified_v4.profile_mode import working
        for panel in (self.header,self.athena):panel.profile_badge='РАБОЧИЙ РЕЖИМ' if working() else 'TEST MODE'
        self.sidebar.search.setPlaceholderText('Поиск по задачам…')
        self.top.live_mode=True
        self.sidebar.live_mode=True
        self.sidebar.tz_offset=self.main_win.tz_offset
        self.header.live_mode=True
        self.inspector.live_mode=True
        self.notes.live_mode=True
        self.athena.live_mode=True
        self.actions.live_mode=True
        self.sidebar.on_add=self._add_task
        self.header.on_timer_action=self._timer_action
        self.header.on_edit=self._edit_task
        self.notes.on_format=self._notes_action
        self.inspector.on_check_change=self._change_check
        self.inspector.on_add_check=self._add_check
        self.inspector.on_open_file=self._open_file
        self.actions.on_action=self._action
        self.athena.on_query=self._ask_athena
        self.athena.query.setToolTip(ui_text('Открывает встроенную Хрону TaskTimer в тестовом профиле'))
        self.athena.query.returnPressed.connect(self._ask_query)
        self.notes.text.setReadOnly(False)
        self.notes.text.setUndoRedoEnabled(True)
        self.notes.text.textChanged.connect(self._schedule_notes)
        self._save_timer=QTimer(self)
        self._save_timer.setInterval(850)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self.flush_notes)
        events.data_changed.connect(self.refresh_data)
        events.task_updated.connect(self._task_updated)
        events.timer_tick.connect(self._tick)
        self._athena_dialog=None
        self._athena_widget=None
        # Existing GlobalEventBus provides ticks; no second timer runs.
        self.refresh_data()

    def _ensure_selected(self):
        if not self._task_id:return None
        return self.task_repo.get_by_id(self._task_id)

    def get_current_task(self):
        return self._ensure_selected()

    def select_task(self,index):
        if not getattr(self,'_live_ready',False):
            return super().select_task(index)
        if self.flush_notes() is False:
            return False
        if not 0<=index<len(self.sidebar.tasks):
            self._select_none()
            return
        view=self.sidebar.tasks[index]
        self._select_real(view.id,index)
        return True

    def _select_none(self):
        self._task_id=None
        self._raw_task=None
        task_context.clear()
        self.sidebar.current=-1
        self.header.current=-1
        self.notes.text.blockSignals(True)
        self.notes.text.clear()
        self.notes.text.blockSignals(False)
        self.notes.text.setEnabled(False)
        self.inspector.check_entries=[]
        self.inspector.checked=[]
        self.inspector.history_entries=[]
        self.inspector.files_entries=[]
        self.inspector.thumb=QPixmap()
        for part in (self.sidebar,self.header,self.notes,self.inspector,self.actions):part.update()

    def _select_real(self,task_id,index):
        task=self.task_repo.get_by_id(task_id)
        if task is None:return self._select_none()
        old=self._task_id
        self._task_id=str(task_id)
        self._raw_task=task
        task_context.select_task(self._task_id,source='v4')
        self.sidebar.current=index
        self.header.current=index
        if old!=self._task_id or getattr(task,'notes','')!=self._loaded_notes:
            self._show_notes(task)
        self._show_inspector(task)
        for widget in (self.sidebar,self.header,self.notes,self.inspector):widget.update()

    def _show_notes(self,task):
        self._save_timer.stop()
        self._loaded_notes=str(getattr(task,'notes','') or '')
        self._dirty=False
        self._loading_notes=True
        self.notes.text.blockSignals(True)
        self.notes.text.setEnabled(True)
        self.notes.text.setHtml(self._loaded_notes)
        self.notes.text.document().setModified(False)
        self.notes.text.blockSignals(False)
        self._loading_notes=False

    def _schedule_notes(self):
        if self._loading_notes or not self._task_id:return
        self._dirty=True
        self._save_timer.start()

    def flush_notes(self):
        self._save_timer.stop()
        if not self._dirty or not self._task_id:return True
        task_id=self._task_id
        new_html=self.notes.text.toHtml()
        # Capture exactly which task was edited before a selection change.
        events.action_update_task_notes.emit(task_id,new_html)
        saved=self.task_repo.get_by_id(task_id)
        if saved is None or saved.notes != new_html:
            return False
        self._loaded_notes=new_html
        self._dirty=False
        return True

    def _show_inspector(self,task):
        identity=getattr(task,'id',None)
        if getattr(self.inspector,'_history_task_id',None)!=identity:
            self.inspector.history_scrollbar.setValue(0)
            self.inspector._history_task_id=identity
        subtasks=list(getattr(task,'subtasks',[]) or [])
        self.inspector.check_entries=[str(st.get('text','')) for st in subtasks if isinstance(st,dict)]
        self.inspector.checked=[bool(st.get('completed',False)) for st in subtasks if isinstance(st,dict)]
        self.inspector.history_entries=history_rows(task,limit=None,tz_offset=self.main_win.tz_offset)
        files=list(reversed(screenshot_paths(task)))
        self.inspector.files_entries=[]
        self.inspector.thumb=QPixmap()
        for path in files:
            name,meta,exists=file_info(path)
            self.inspector.files_entries.append((name,meta,path))
        if files and Path(files[0]).is_file():
            pix=QPixmap(files[0])
            if not pix.isNull():self.inspector.thumb=pix
        self.inspector.update()

    def refresh_data(self):
        if not self._live_ready:return
        if self.flush_notes() is False:
            return
        tasks=list(self.task_repo.get_all())
        self.sidebar.tasks=order_live_task_views(
            view_task(t, tz_offset=self.main_win.tz_offset) for t in tasks
        )
        self.sidebar.tz_offset=self.main_win.tz_offset
        self.header.tasks=self.sidebar.tasks
        self.sidebar.filter_items()
        if self._task_id:
            current_index=next((i for i,v in enumerate(self.sidebar.tasks) if v.id==self._task_id),-1)
            if current_index>=0:
                self._select_real(self._task_id,current_index)
            else:
                self._select_none()
        elif tasks:
            # No manufactured task: select the first real one.
            self._select_real(self.sidebar.tasks[0].id,0)
        else:self._select_none()
        self.update()

    def _task_updated(self,task):
        self.refresh_data()

    def _tick(self):
        if not self._live_ready:return
        tasks=list(self.task_repo.get_all())
        existing_id=self._task_id
        from tabs.time_service import now as application_now
        current_day = application_now(self.main_win.tz_offset).date()
        previous_day = getattr(self, '_filter_day', None)
        self._filter_day = current_day
        previous_order = [(view.id, view.state, view.is_today, view.deadline) for view in self.sidebar.tasks]
        self.sidebar.tasks=order_live_task_views(
            view_task(t, tz_offset=self.main_win.tz_offset) for t in tasks
        )
        self.header.tasks=self.sidebar.tasks
        current_order = [(view.id, view.state, view.is_today, view.deadline) for view in self.sidebar.tasks]
        if current_order != previous_order or current_day != previous_day or self.sidebar.tz_offset != self.main_win.tz_offset:
            # Update filtered indexes only when order / status actually changes.
            # Avoid resetting the scroll position on every timer tick.
            self.sidebar.tz_offset=self.main_win.tz_offset
            self.sidebar.filter_items()
        self.sidebar.current=next((i for i,v in enumerate(self.sidebar.tasks) if v.id==existing_id),-1)
        self.header.current=self.sidebar.current
        self.sidebar.update()
        self.header.update()

    def _change_check(self,index,completed):
        task=self._ensure_selected()
        if task is None:return
        subtasks=[dict(st) for st in getattr(task,'subtasks',[]) or []]
        if not 0<=index<len(subtasks):return
        subtasks[index]['completed']=bool(completed)
        events.action_update_subtasks.emit(task.id,subtasks)

    def _add_check(self):
        task=self._ensure_selected()
        if task is None:return
        # Reuse the approved visual dialog. It returns text or None and
        # never writes to task storage, so only this existing event mutates data.
        from visual_checklist_entry_v4.live_integration import prompt_live_checklist_entry
        text = prompt_live_checklist_entry(self, task)
        if not text or not text.strip():return
        # Do not update a stale task if it disappeared while the dialog was open.
        current = self.task_repo.get_by_id(task.id)
        if current is None or self._task_id != str(task.id):return
        subtasks=[dict(st) for st in getattr(current,'subtasks',[]) or []]
        subtasks.append({'text':text.strip(),'completed':False})
        events.action_update_subtasks.emit(current.id,subtasks)

    def _manage_checklist(self):
        if self.flush_notes() is False:
            return False
        task = self._ensure_selected()
        if task is None:
            return False
        from unified_v4.checklist_manager import ChecklistManager
        return ChecklistManager(task, self.controller, self).exec()

    def _open_file(self,path):
        if not Path(path).is_file():
            # Keep the original missing-file guard; only replace its message UI.
            from unified_v4.system_messages_integration import show_v4_information
            show_v4_information(self, 'Файл недоступен', 'Исходный файл скриншота не найден.')
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _timer_action(self,index):
        task=self._ensure_selected()
        if task is None:return
        if index==0:
            if str(task.status)=='В работе':
                events.action_pause_task.emit(task)
            else:
                events.action_start_work.emit(task)
        elif index==1:
            self._confirm_success(task)
        elif index==2:events.action_reschedule_task.emit(task)

    def _confirm_success(self,task):
        # Replace only the old QMessageBox; the original action stays on the
        # existing event bus and cannot run on cancel, Escape or titlebar X.
        from visual_task_confirm_v4.live_integration import confirm_live_task
        from visual_task_confirm_v4.demo_model import MODE_SUCCESS
        if confirm_live_task(self, task, MODE_SUCCESS):
            events.action_mark_success.emit(task)

    def _confirm_complete(self,task):
        from visual_task_confirm_v4.live_integration import confirm_live_task
        from visual_task_confirm_v4.demo_model import MODE_COMPLETE
        if confirm_live_task(self, task, MODE_COMPLETE):
            events.action_complete_task.emit(task)

    def _action(self,index):
        task=self._ensure_selected()
        if index==4:
            menu=QMenu(self)
            if task:
                a=menu.addAction('Редактировать задачу')
                b=menu.addAction('Взять в работу')
                c=menu.addAction('Добавить пункт чек-листа')
                picked=menu.exec(self.mapToGlobal(self.rect().center()))
                if picked==a:self._edit_task()
                elif picked==b:self._timer_action(0)
                elif picked==c:self._add_check()
            return
        if task is None:return
        if index==0:self._confirm_success(task)
        elif index==1:events.action_reschedule_task.emit(task)
        elif index==2:events.action_screenshot.emit(task)
        elif index==3:self._confirm_complete(task)

    def _add_task(self):
        self.main_win.add_task()

    def _edit_task(self):
        task=self._ensure_selected()
        if task:self.main_win.edit_task(task)

    def _notes_action(self,index):
        editor=self.notes.text
        if index==0:
            editor.textCursor().createList(QTextListFormat.Style.ListDisc)
        elif index==1:
            editor.setFocus()
        else:
            menu=QMenu(editor)
            bold=menu.addAction('Полужирный (Ctrl+B)')
            italic=menu.addAction('Курсив (Ctrl+I)')
            underline=menu.addAction('Подчёркнутый (Ctrl+U)')
            select=menu.addAction('Выделить всё')
            chosen=menu.exec(editor.mapToGlobal(editor.rect().topRight()))
            if chosen==bold:editor.setFontWeight(700)
            elif chosen==italic:editor.setFontItalic(not editor.fontItalic())
            elif chosen==underline:editor.setFontUnderline(not editor.fontUnderline())
            elif chosen==select:editor.selectAll()
        editor.setFocus()

    def _ask_query(self):
        self._ask_athena(self.athena.query.text().strip())

    def _ask_athena(self,query):
        # Existing AI core and executor handle commands: no duplicate chat brain.
        try:
            if self._athena_dialog is None:
                from AI.widget import SmartAssistantWidget
                dlg=QDialog(self.main_win)
                dlg.setWindowTitle('Хрона · TaskTimer [ТЕСТОВЫЙ РЕЖИМ]')
                dlg.resize(560,560)
                layout=QVBoxLayout(dlg)
                widget=SmartAssistantWidget(self.task_repo,lambda:self.main_win.tz_offset,dlg)
                widget.data_updated.connect(self.refresh_data)
                layout.addWidget(widget)
                self._athena_dialog=dlg
                self._athena_widget=widget
            if query.strip():
                self._athena_widget.chat_input.setText(query.strip())
                self.athena.query.clear()
                self._athena_widget.process_input()
            self._athena_dialog.show()
            self._athena_dialog.raise_()
            self._athena_dialog.activateWindow()
        except Exception as exc:
            # Preserve exception handling; show the same warning in V4 chrome.
            from unified_v4.system_messages_integration import show_v4_warning
            show_v4_warning(self, 'Хрона', f'Не удалось открыть встроенную Хрону: {exc}')

    def closeEvent(self,event):
        if self.flush_notes() is False:
            event.ignore()
            return
        super().closeEvent(event)
