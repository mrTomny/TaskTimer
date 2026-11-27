"""Existing TaskTimer schema with explicit commits and a persistent undo journal."""
from __future__ import annotations

import json
import sqlite3
import os
from pathlib import Path
from contextlib import closing, contextmanager
from datetime import datetime
from tabs.models import Task, HistoryEvent
from tabs.change_journal import ChangeJournal, ChangeConflict

_UNSET = object()
TASK_COLUMNS = ('id', 'client', 'task', 'deadline', 'agreed_deadline', 'status',
                'notes', 'completed_dates', 'color', 'subtasks', 'history',
                'time_spent', 'active_since', 'updated_at', 'deleted')


class DatabaseManager:
    def __init__(self, db_file, data_file=None, *, test_profile=None):
        self.db_file = str(db_file)
        self.data_file = data_file
        self.test_profile = Path(test_profile).absolute() if test_profile is not None else None
        self.journal = ChangeJournal(self.db_file, self._guard_test_file if self.test_profile is not None else None)
        self.setup_database()

    def _guard_test_file(self):
        profile = self.test_profile
        from unified_v4.profile_mode import working,check_directory,selected
        if working():
            check_directory(profile)
            p=Path(self.db_file)
            if p.is_symlink() or p.resolve()!=profile.resolve()/selected().database:raise OSError('Database redirected')
            return
        appdata = os.environ.get('APPDATA')
        expected = Path(appdata).resolve()/'TaskTimer_TestSandbox' if appdata else None
        if (expected is None or profile.name != 'TaskTimer_TestSandbox' or profile.is_symlink()
                or (hasattr(profile,'is_junction') and profile.is_junction()) or profile.resolve()!=expected):
            raise OSError('TEST database profile boundary changed')
        path = Path(self.db_file).absolute()
        if (path.parent!=profile or path.name!='tasks_test.db' or path.is_symlink()
                or path.resolve().parent!=profile.resolve()):
            raise OSError('TEST database path redirected; access refused')

    def setup_database(self):
        with closing(self.journal.connect()) as conn, conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, client TEXT, task TEXT, deadline TEXT,
                agreed_deadline TEXT, status TEXT, notes TEXT, completed_dates TEXT,
                color TEXT DEFAULT '', subtasks TEXT DEFAULT '[]', history TEXT DEFAULT '[]',
                time_spent INTEGER DEFAULT 0, active_since TEXT DEFAULT '', updated_at TEXT,
                deleted INTEGER DEFAULT 0)''')
            columns = {r[1] for r in conn.execute('PRAGMA table_info(tasks)')}
            for name, spec in [('updated_at', 'TEXT'), ('agreed_deadline', 'TEXT'),
                               ('deleted', 'INTEGER DEFAULT 0')]:
                if name not in columns:
                    conn.execute(f'ALTER TABLE tasks ADD COLUMN {name} {spec}')
            conn.execute('''CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, content TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, task_text TEXT,
                hours REAL, color TEXT)''')
            self.journal.setup(conn)

    @contextmanager
    def command(self, label, actor='user'):
        with self.journal.command(label, actor) as conn:
            yield conn

    @contextmanager
    def _reader(self):
        if self.journal.current is not None:
            yield self.journal.current['conn']
        else:
            with closing(self.journal.connect()) as conn:
                yield conn

    def task_row(self, task_id):
        with self._reader() as conn:
            return self.journal.row(conn, 'tasks', task_id)

    @staticmethod
    def task_values(t):
        if not isinstance(t.id, str) or not t.id:
            raise ValueError('Task ID is required')
        if not isinstance(t.deadline, datetime):
            raise ValueError('Task deadline must be a datetime; task was not saved')
        if type(t.time_spent) is not int or t.time_spent < 0:
            raise ValueError('Task time_spent must be a non-negative integer')
        if not isinstance(t.subtasks, list) or not isinstance(t.completed_dates, list):
            raise ValueError('Task lists are invalid')
        return dict(zip(TASK_COLUMNS, (
            t.id, t.client, t.task, t.deadline.isoformat(),
            t.agreed_deadline.isoformat() if isinstance(t.agreed_deadline, datetime) else None,
            t.status, t.notes, json.dumps(t.completed_dates, ensure_ascii=False), t.color,
            json.dumps(t.subtasks, ensure_ascii=False), json.dumps([
                {'timestamp': h.timestamp.isoformat(), 'action': h.action, 'details': h.details}
                for h in t.history], ensure_ascii=False), t.time_spent, t.active_since,
            t.updated_at.isoformat() if isinstance(t.updated_at, datetime) else datetime.now().isoformat(),
            int(bool(getattr(t, 'deleted', False))))))

    def upsert_task(self, t: Task, *, expected=_UNSET):
        values = self.task_values(t)  # Validate before opening a write transaction.
        with self.command('Изменение задачи') as conn:
            before = self.journal.row(conn, 'tasks', t.id)
            if expected is not _UNSET and before != expected:
                raise ChangeConflict('Задача изменена в другом окне; перечитай данные')
            # Preserve any future columns added by a compatible schema migration.
            after = dict(before or {})
            after.update(values)
            if before is None:
                names = ','.join(TASK_COLUMNS)
                conn.execute(f'INSERT INTO tasks ({names}) VALUES ({",".join("?" for _ in TASK_COLUMNS)})',
                             [values[k] for k in TASK_COLUMNS])
                after = self.journal.row(conn, 'tasks', t.id)
            else:
                self.journal.put_row(conn, 'tasks', t.id, after)
            self.journal.remember('tasks', t.id, before, after)
        return t.id

    def save_tasks(self, tasks_data: list[Task]):
        """Upsert a supplied batch; omitted archive/tombstone rows are retained."""
        with self.command('Сохранение задач'):
            for task in tasks_data:
                self.upsert_task(task)

    @staticmethod
    def _task_from_row(row):
        data = dict(row)
        history = [HistoryEvent(datetime.fromisoformat(h['timestamp']), h['action'], h.get('details', ''))
                   for h in json.loads(data['history'] or '[]')]
        def date(name, default=None):
            return datetime.fromisoformat(data[name]) if data.get(name) else default
        return Task(id=data['id'], client=data['client'] or '', task=data['task'] or '',
            deadline=date('deadline', datetime.now()), agreed_deadline=date('agreed_deadline'),
            status=data['status'] or 'Ожидание', notes=data['notes'] or '',
            completed_dates=json.loads(data['completed_dates'] or '[]'), color=data['color'] or '',
            subtasks=json.loads(data['subtasks'] or '[]'), history=history,
            time_spent=data['time_spent'] or 0, active_since=data['active_since'] or '',
            updated_at=date('updated_at', datetime.now()), deleted=bool(data['deleted']))

    def load_task_rows(self, filter_type='all') -> list[dict]:
        query = 'SELECT * FROM tasks'
        if filter_type == 'active':
            query += " WHERE deleted=0 AND status NOT IN ('Завершено','Успешно','Выполнено')"
        elif filter_type == 'archive':
            query += " WHERE deleted=0 AND (status IN ('Завершено','Успешно','Выполнено') OR (completed_dates IS NOT NULL AND completed_dates NOT IN ('','[]')))"
        elif filter_type != 'all':
            raise ValueError('Unknown task filter')
        with self._reader() as conn:
            return [dict(r) for r in conn.execute(query)]

    def load_tasks(self, filter_type='all') -> list[Task]:
        return [self._task_from_row(row) for row in self.load_task_rows(filter_type)]

    def _rows(self, query):
        with self._reader() as conn:
            return [tuple(r) for r in conn.execute(query)]

    def get_templates(self):
        return self._rows('SELECT id,name,task_text,hours,color FROM templates ORDER BY id')

    def get_notes(self):
        return self._rows('SELECT id,title,content FROM notes ORDER BY id')

    def _insert(self, table, fields, label):
        with self.command(label) as conn:
            names = ','.join(fields)
            cursor = conn.execute(f'INSERT INTO {table} ({names}) VALUES ({",".join("?" for _ in fields)})',
                                  list(fields.values()))
            key = cursor.lastrowid
            self.journal.remember(table, key, None, self.journal.row(conn, table, key))
        return key

    def _update(self, table, key, fields, label):
        with self.command(label) as conn:
            before = self.journal.row(conn, table, key)
            if before is None:
                raise KeyError(f'{table} record does not exist')
            after = dict(before); after.update(fields)
            self.journal.put_row(conn, table, key, after)
            self.journal.remember(table, key, before, after)

    def _delete(self, table, key, label):
        with self.command(label) as conn:
            before = self.journal.row(conn, table, key)
            if before is None:
                return
            self.journal.put_row(conn, table, key, None)
            self.journal.remember(table, key, before, None)

    def add_template(self, name, task_text, hours, color):
        return self._insert('templates', dict(name=name, task_text=task_text, hours=hours, color=color), 'Создание шаблона')

    def update_template(self, t_id, name, task_text, hours, color):
        self._update('templates', t_id, dict(name=name, task_text=task_text, hours=hours, color=color), 'Изменение шаблона')

    def delete_template(self, t_id):
        self._delete('templates', t_id, 'Удаление шаблона')

    def add_note(self, title, content=''):
        return self._insert('notes', dict(title=title, content=content), 'Создание заметки')

    def update_note_content(self, note_id, content):
        self._update('notes', note_id, dict(content=content, updated_at=datetime.now().isoformat()), 'Текст заметки')

    def update_note_title(self, note_id, title):
        self._update('notes', note_id, dict(title=title), 'Название заметки')

    def delete_note(self, note_id):
        self._delete('notes', note_id, 'Удаление заметки')
