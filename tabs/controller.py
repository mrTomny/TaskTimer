"""Shared TaskTimer commands: commit first, then publish Qt notifications."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from functools import wraps
import sqlite3
from PyQt6.QtCore import QObject, pyqtSignal, QTimer, QCoreApplication
from tabs.logger import log
from tabs.events import events
from tabs.services import TaskService
from tabs.utils import NotificationService
from tabs.models import Task
from tabs.change_journal import ChangeConflict


def checked_action(method):
    @wraps(method)
    def checked(self, *args, **kwargs):
        self.last_error = ''
        try:
            return method(self, *args, **kwargs)
        except (sqlite3.Error, ChangeConflict, OSError, ValueError, KeyError) as exc:
            self.last_error = str(exc)
            log.error('TaskTimer command %s failed: %s', method.__name__, type(exc).__name__)
            try:
                self.task_repo.force_reload()
            except (sqlite3.Error, OSError, ValueError):
                log.error('Cannot reload task cache after failed command')
            self.operation_failed.emit(self.last_error)
            return False
    return checked


class AppController(QObject):
    task_started = pyqtSignal(str, object, object)
    task_stopped = pyqtSignal()
    operation_failed = pyqtSignal(str)
    history_changed = pyqtSignal()

    def __init__(self, task_repo, db_manager, get_tz_offset_cb):
        super().__init__()
        self.task_repo, self.db_manager = task_repo, db_manager
        self.get_tz_offset = get_tz_offset_cb
        self.active_task_name = self.task_start_dt = self.task_end_dt = None
        self.active_task_id = None
        self.allow_parallel = False
        self.last_error = ''
        self._connections = []
        for signal_name, method_name in (
            ('action_start_work','handle_start_work'), ('action_pause_task','handle_pause_task'), ('action_mark_success','handle_mark_success'),
            ('action_complete_task','handle_complete_task'), ('action_delete_task','handle_delete_task'),
            ('action_add_task','handle_add_task'), ('action_save_edit_task','handle_save_edit'),
            ('action_save_reschedule','handle_save_reschedule'), ('action_change_color','handle_change_color'),
            ('action_save_screenshot','handle_save_screenshot'), ('action_update_task_notes','handle_update_task_notes'),
            ('action_update_subtasks','handle_update_subtasks'), ('action_add_note','handle_add_note'),
            ('action_update_note_content','handle_update_note_content'), ('action_update_note_title','handle_update_note_title'),
            ('action_delete_note','handle_delete_note'), ('action_add_template','handle_add_template'),
            ('action_edit_template','handle_edit_template'), ('action_delete_template','handle_delete_template'),
            ('action_switch_ui_mode','handle_switch_ui_mode')):
            signal, slot = getattr(events, signal_name), getattr(self, method_name)
            signal.connect(slot); self._connections.append((signal, slot))
        # Refresh pulses do not measure elapsed work. TimeService reads persisted
        # timestamps, so sleep/restart cannot accumulate missed GUI ticks.
        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(1000)
        self.clock_timer.timeout.connect(events.timer_tick.emit)
        self.clock_timer.start()
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)
        self._sync_active_state()

    def shutdown(self):
        self.clock_timer.stop()
        for signal, slot in self._connections:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                continue  # Qt may already have destroyed a receiver at shutdown.
        self._connections.clear()

    def _sync_active_state(self):
        active = [t for t in self.task_repo.get_all() if t.status == 'В работе' and t.active_since]
        if not active:
            self.stop_task(); return
        task = next((t for t in active if t.id == self.active_task_id), active[0])
        from tabs.time_service import register_active_clock
        for running in active:
            register_active_clock(running, self.get_tz_offset())
        self.active_task_id = task.id
        self.active_task_name = f'{task.client} — {task.task}'
        self.task_start_dt = datetime.fromisoformat(task.active_since)
        self.task_end_dt = task.deadline
        self.task_started.emit(self.active_task_name, self.task_start_dt, self.task_end_dt)

    def _changed(self, task=None, *, refresh=True):
        self._sync_active_state()
        self.history_changed.emit()
        if task is not None and not refresh:
            events.task_updated.emit(task)
        elif refresh:
            events.data_changed.emit()

    def _start_in_transaction(self, task):
        if task.deleted:
            raise ValueError('Удалённую задачу нельзя запустить')
        if task.status == 'В работе' and task.active_since:
            return
        for other in self.task_repo.get_all():
            if not self.allow_parallel and other.id != task.id and other.active_since:
                TaskService.stop_timer(other)
                other.status = 'Пауза'
                self.task_repo.update(other)
        TaskService.start_work(task, self.get_tz_offset())
        self.task_repo.update(task)

    @checked_action
    def handle_start_work(self, task):
        if task is None: return False
        item = self.task_repo.get_by_id(task.id)
        if item is None: return False
        with self.db_manager.command('Запуск задачи' if self.allow_parallel else 'Запуск / переключение задачи'):
            self._start_in_transaction(item)
        NotificationService.stop_sound()
        self._changed()
        return True

    @checked_action
    def handle_pause_task(self, task):
        item = self.task_repo.get_by_id(task.id) if task else None
        if item is None or item.status != 'В работе': return False
        with self.db_manager.command('Пауза задачи'):
            TaskService.stop_timer(item)
            item.status = 'Пауза'
            item.history.append(TaskService.generate_history_log('Таймер приостановлен'))
            self.task_repo.update(item)
        self._changed()
        return True

    @checked_action
    def handle_mark_success(self, task):
        item = self.task_repo.get_by_id(task.id) if task else None
        if item is None: return False
        with self.db_manager.command('Завершение этапа задачи'):
            TaskService.mark_success(item); self.task_repo.update(item)
        NotificationService.stop_sound(); self._changed()
        return True

    @checked_action
    def handle_complete_task(self, task):
        item = self.task_repo.get_by_id(task.id) if task else None
        if item is None: return False
        with self.db_manager.command('Завершение задачи'):
            TaskService.complete_task(item); self.task_repo.update(item)
        NotificationService.stop_sound(); self._changed()
        return True

    @checked_action
    def handle_delete_task(self, task):
        item = self.task_repo.get_by_id(task.id) if task else None
        if item is None: return False
        with self.db_manager.command('Удаление задачи'):
            TaskService.stop_timer(item); item.deleted = True
            self.task_repo.update(item)
        NotificationService.stop_sound(); self._changed()
        return True

    @checked_action
    def handle_add_task(self, data_dict):
        deadline = datetime.strptime(f"{data_dict['date']} {data_dict['time']}", '%d.%m.%Y %H:%M')
        if not str(data_dict.get('task', '')).strip():
            raise ValueError('Название задачи обязательно')
        item = Task(client=data_dict.get('client',''), task=data_dict['task'], deadline=deadline,
                    color=data_dict.get('color',''), subtasks=data_dict.get('subtasks',[]))
        with self.db_manager.command('Создание задачи'):
            self.task_repo.add(item)
            if data_dict.get('start_immediately', False):
                self._start_in_transaction(item)
        self._changed()
        return item.id

    @checked_action
    def handle_save_edit(self, task_id, raw_data):
        item = self.task_repo.get_by_id(task_id)
        if item is None: return False
        if not isinstance(raw_data, dict): raise ValueError('Invalid edit payload')
        expected=raw_data.get('_expected_updated_at')
        if expected is not None and expected!=item.updated_at.isoformat():
            raise ChangeConflict('Задача изменилась, пока был открыт редактор; сохрани текст и перечитай данные')
        item.client, item.task = raw_data.get('client',item.client), raw_data.get('task',item.task)
        if not item.task.strip(): raise ValueError('Название задачи обязательно')
        if raw_data.get('date') and raw_data.get('time'):
            new_dt = datetime.strptime(f"{raw_data['date']} {raw_data['time']}", '%d.%m.%Y %H:%M')
            from tabs.time_service import normalize_datetime
            if normalize_datetime(new_dt,self.get_tz_offset()) != normalize_datetime(item.deadline,self.get_tz_offset()):
                TaskService.stop_timer(item)
                item.status = 'Ожидание'; item.deadline = item.agreed_deadline = new_dt
        item.color = raw_data.get('color',item.color)
        item.history.append(TaskService.generate_history_log('Отредактированы данные контракта'))
        self.task_repo.update(item); self._changed()
        return True

    @checked_action
    def handle_save_reschedule(self, task_id, new_dt):
        item = self.task_repo.get_by_id(task_id)
        if item is None: return False
        if not isinstance(new_dt, datetime): raise ValueError('Invalid deadline')
        TaskService.reschedule_task(item, new_dt)
        self.task_repo.update(item); self._changed()
        return True

    @checked_action
    def handle_change_color(self, task_id, color_hex):
        item = self.task_repo.get_by_id(task_id)
        if item is None: return False
        item.color = color_hex; self.task_repo.update(item); self._changed()
        return True

    @checked_action
    def handle_save_screenshot(self, task_id, file_path):
        item = self.task_repo.get_by_id(task_id)
        if item is None or not file_path: return False
        item.notes = (item.notes + f'\n[Скриншот-отчет: {file_path}]').strip()
        item.history.append(TaskService.generate_history_log('Прикреплен скриншот'))
        self.task_repo.update(item); self._changed()
        return True

    def stop_task(self):
        existed = self.active_task_id is not None
        self.active_task_id = self.active_task_name = self.task_start_dt = self.task_end_dt = None
        if existed: self.task_stopped.emit()

    def has_active_task(self):
        return self.active_task_id is not None

    @checked_action
    def handle_update_task_notes(self, task_id, notes_text):
        item = self.task_repo.get_by_id(task_id)
        if item is None: return False
        if item.notes != notes_text:
            item.notes = notes_text; self.task_repo.update(item)
            self.history_changed.emit()
        return True

    @checked_action
    def handle_update_subtasks(self, task_id, subtasks_list, *, expected_updated_at=None):
        item = self.task_repo.get_by_id(task_id)
        if item is None: return False
        if expected_updated_at is not None and expected_updated_at != item.updated_at.isoformat():
            raise ChangeConflict('Задача изменилась. Открой чек-лист заново; введённый текст сохранён в окне.')
        if any(not isinstance(x,dict) or not isinstance(x.get('text'),str) for x in subtasks_list):
            raise ValueError('Invalid checklist entries')
        item.subtasks = subtasks_list; self.task_repo.update(item); self._changed()
        return True

    def get_notes(self): return self.db_manager.get_notes()
    def get_templates(self): return self.db_manager.get_templates()

    @checked_action
    def handle_add_note(self, title, content):
        key=self.db_manager.add_note(title,content)
        events.notes_changed.emit(); self.history_changed.emit()
        return key

    @checked_action
    def handle_update_note_content(self, note_id, content):
        self.db_manager.update_note_content(note_id,content)
        events.note_content_updated.emit(note_id,content); self.history_changed.emit()
        return True

    @checked_action
    def handle_update_note_title(self, note_id, title):
        self.db_manager.update_note_title(note_id,title)
        events.notes_changed.emit(); self.history_changed.emit()
        return True

    @checked_action
    def handle_delete_note(self, note_id):
        self.db_manager.delete_note(note_id)
        events.notes_changed.emit(); self.history_changed.emit()
        return True

    @checked_action
    def handle_add_template(self, name, task_text, hours, color):
        key=self.db_manager.add_template(name,task_text,hours,color)
        events.templates_changed.emit(); self.history_changed.emit()
        return key

    @checked_action
    def handle_edit_template(self, t_id, name, task_text, hours, color):
        self.db_manager.update_template(t_id,name,task_text,hours,color)
        events.templates_changed.emit(); self.history_changed.emit()
        return True

    @checked_action
    def handle_delete_template(self, t_id):
        self.db_manager.delete_template(t_id)
        events.templates_changed.emit(); self.history_changed.emit()
        return True

    def _replay(self, redo=False, expected_id=None):
        result=self.db_manager.journal.redo() if redo else self.db_manager.journal.undo(expected_id=expected_id)
        if result is None: return False
        self.task_repo.force_reload(); self._changed()
        events.notes_changed.emit(); events.templates_changed.emit()
        for note_id, _, content in self.get_notes():
            events.note_content_updated.emit(note_id, content)
        return True

    @checked_action
    def handle_undo(self, expected_id=None): return self._replay(expected_id=expected_id)

    @checked_action
    def handle_redo(self): return self._replay(redo=True)

    def handle_switch_ui_mode(self, mode_index):
        events.ui_mode_changed.emit(mode_index)
        events.data_changed.emit()


    @checked_action
    def handle_athena_proposal(self, proposal):
        """Commit one confirmed proposal with row/version checks and one Undo entry."""
        from tabs.time_service import now
        if proposal['offset']!=self.get_tz_offset():raise ChangeConflict('Часовой пояс изменился. Запроси новый предпросмотр.')
        due=proposal['deadline']
        if not isinstance(due,datetime) or due<=now(self.get_tz_offset()):raise ValueError('Срок уже прошёл. Укажи будущую дату.')
        self.task_repo.force_reload()
        with self.db_manager.command('Хрона: '+proposal['action'],actor='athena') as conn:
            command=self.db_manager.journal.current
            if proposal['action']=='create':
                item=Task(task=proposal['title'],client=proposal['client'],deadline=due)
                if not item.task.strip():raise ValueError('Пустое название задачи')
                self.task_repo.add(item)
            elif proposal['action']=='reschedule':
                ident=proposal['id']
                if self.db_manager.journal.row(conn,'tasks',ident)!=proposal['expected']:
                    raise ChangeConflict('Задача изменилась после предпросмотра. Повтори запрос.')
                item=self.task_repo.get_by_id(ident)
                if item is None or item.deleted:raise ChangeConflict('Задача больше недоступна.')
                TaskService.reschedule_task(item,due);self.task_repo.update(item)
            else:raise ValueError('Неподдерживаемое действие')
        journal_id=command.get('journal_id')
        self._changed()
        return {'task_id':item.id,'journal_id':journal_id}
