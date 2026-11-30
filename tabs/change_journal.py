"""Durable, transactional undo journal for existing TaskTimer SQLite rows.

The row preimage is the version token (optimistic compare-and-swap).  Undo never
replaces the whole database, settings, files, or cloud state. Nested commands
are one SQLite transaction and one undo entry. No background connection lives
past the end of a command.
"""
from __future__ import annotations

from contextlib import contextmanager, closing
from datetime import datetime, timezone
import json
import sqlite3
import threading
from types import SimpleNamespace


class ChangeConflict(RuntimeError):
    """A stored row changed since it was read or since the recorded command."""


TABLE_KEYS = {'tasks': 'id', 'notes': 'id', 'templates': 'id'}


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


class ChangeJournal:
    def __init__(self, db_file, guard=None):
        self.db_file = str(db_file)
        self.guard = guard
        self._local = threading.local()
        self._lock = threading.RLock()

    def connect(self):
        if self.guard is not None:
            self.guard()
        conn = sqlite3.connect(self.db_file, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA synchronous=FULL')
        return conn

    def setup(self, conn):
        conn.execute('''CREATE TABLE IF NOT EXISTS v4_change_journal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL, actor TEXT NOT NULL,
            created_at TEXT NOT NULL, state TEXT NOT NULL,
            changes TEXT NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS v4_journal_heads (
            table_name TEXT NOT NULL, record_key TEXT NOT NULL, image TEXT NOT NULL,
            PRIMARY KEY(table_name,record_key))''')

    @property
    def current(self):
        return getattr(self._local, 'command', None)

    @contextmanager
    def command(self, label='Изменение данных', actor='user'):
        if actor not in ('user', 'athena', 'system'):
            raise ValueError('Unknown change actor')
        nested = self.current
        if nested is not None:
            try:
                yield nested['conn']
            except BaseException:
                nested['failed'] = True
                raise
            return
        from tabs.time_service import active_session_seconds, active_clock_transaction
        with self._lock, closing(self.connect()) as conn, active_clock_transaction():
            conn.execute('BEGIN IMMEDIATE')
            timers = {r['id']: active_session_seconds(SimpleNamespace(**dict(r)))
                      for r in conn.execute("SELECT * FROM tasks WHERE active_since IS NOT NULL AND active_since != ''")}
            state = {'conn': conn, 'changes': {}, 'failed': False, 'timer_before': timers,
                     'after_commit': []}
            self._local.command = state
            try:
                yield conn
                if state['failed']:
                    raise ChangeConflict('Nested command failed; transaction rolled back')
                changes = [v for v in state['changes'].values() if v['before'] != v['after']]
                if changes:
                    # A new branch invalidates redo, retaining its audit trail.
                    if actor != 'system':
                        conn.execute("UPDATE v4_change_journal SET state='abandoned' WHERE state='undone'")
                    cursor=conn.execute('''INSERT INTO v4_change_journal
                        (label,actor,created_at,state,changes) VALUES (?,?,?,?,?)''',
                        (label, actor, datetime.now(timezone.utc).isoformat(), 'system' if actor=='system' else 'done', encoded(changes)))
                    state['journal_id']=cursor.lastrowid
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
            finally:
                self._local.command = None
            # Only non-I/O cache publication happens here, after SQL commit.
            for publish in state['after_commit']:
                publish()

    @staticmethod
    def row(conn, table, key):
        if table not in TABLE_KEYS:
            raise ValueError('Unsupported journal table')
        row = conn.execute(f'SELECT * FROM {table} WHERE id=?', (key,)).fetchone()
        return dict(row) if row is not None else None

    def remember(self, table, key, before, after):
        if self.current is None:
            raise RuntimeError('Changes require an active command')
        token = (table, str(key))
        previous = self.current['changes'].get(token)
        self.current['changes'][token] = {'table': table, 'key': key,
            'before': previous['before'] if previous else before, 'after': after}
        if table == 'tasks':
            from tabs.time_service import active_session_seconds
            self.current['changes'][token]['before_elapsed'] = (previous.get('before_elapsed') if previous
                else self.current['timer_before'].get(key))
            self.current['changes'][token]['after_elapsed'] = active_session_seconds(SimpleNamespace(**after)) if after else None
        self._head(self.current['conn'], table, key, after)

    @staticmethod
    def _head(conn, table, key, image):
        conn.execute('''INSERT INTO v4_journal_heads VALUES (?,?,?)
            ON CONFLICT(table_name,record_key) DO UPDATE SET image=excluded.image''',
            (table, str(key), encoded(image)))

    @staticmethod
    def _resume_timer(target, current, created_at, elapsed_at_boundary=None):
        """Do not charge the interval spent in an undone/stopped state.

        A data edit of a continuously running timer preserves its live session.
        Undo of stop/delete resumes the time recorded at the command boundary.
        This is state restoration, not an extra independent timer.
        """
        if target is None or not target.get('active_since'):
            return target
        target = dict(target)
        if current and current.get('active_since') and not current.get('deleted'):
            target['active_since'] = current['active_since']
            target['time_spent'] = current['time_spent']
            return target
        started = datetime.fromisoformat(target['active_since'])
        boundary = datetime.fromisoformat(created_at).astimezone().replace(tzinfo=None)
        if started.tzinfo is not None:
            started = started.astimezone().replace(tzinfo=None)
        target['time_spent'] += (max(0,int(elapsed_at_boundary)) if elapsed_at_boundary is not None
                                  else max(0, int((boundary - started).total_seconds())))
        target['active_since'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        return target

    @staticmethod
    def put_row(conn, table, key, row):
        if table not in TABLE_KEYS:
            raise ValueError('Unsupported journal table')
        if row is None:
            conn.execute(f'DELETE FROM {table} WHERE id=?', (key,))
            return
        columns = {r[1] for r in conn.execute(f'PRAGMA table_info({table})')}
        if not isinstance(row, dict) or set(row) != columns or str(row['id']) != str(key):
            raise ValueError('Invalid journal row schema')
        keys = list(row)
        names = ','.join('"'+k+'"' for k in keys)
        updates = ','.join('"'+k+'"=excluded."'+k+'"' for k in keys if k != 'id')
        conn.execute(f'INSERT INTO {table} ({names}) VALUES ({",".join("?" for _ in keys)}) '
                     f'ON CONFLICT(id) DO UPDATE SET {updates}', [row[k] for k in keys])

    def available(self):
        with closing(self.connect()) as conn:
            states = {r['state'] for r in conn.execute(
                "SELECT DISTINCT state FROM v4_change_journal WHERE state IN ('done','undone')")}
        return {'undo': 'done' in states, 'redo': 'undone' in states}

    def replay(self, redo=False, expected_id=None):
        if self.current is not None:
            raise RuntimeError('Undo/redo cannot run inside another command')
        state, order = ('undone', 'ASC') if redo else ('done', 'DESC')
        with self._lock, closing(self.connect()) as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                item = conn.execute(f'SELECT * FROM v4_change_journal WHERE state=? ORDER BY id {order} LIMIT 1',
                                    (state,)).fetchone()
                if item is None:
                    conn.rollback()
                    return None
                if expected_id is not None and item['id']!=expected_id:
                    raise ChangeConflict('После действия Хроны были другие изменения. Используй общую историю Undo.')
                changes = json.loads(item['changes'])
                # Validate every row BEFORE changing any row, including deletions.
                for change in changes:
                    expected = change['before'] if redo else change['after']
                    head = conn.execute('SELECT image FROM v4_journal_heads WHERE table_name=? AND record_key=?',
                        (change['table'], str(change['key']))).fetchone()
                    if head is not None:
                        expected = json.loads(head['image'])
                    if self.row(conn, change['table'], change['key']) != expected:
                        raise ChangeConflict('Данные изменились после команды; отмена остановлена без записи')
                for change in (changes if redo else reversed(changes)):
                    target = change['after'] if redo else change['before']
                    if change['table'] == 'tasks':
                        target = self._resume_timer(target, self.row(conn, 'tasks', change['key']), item['created_at'],
                            change.get('after_elapsed' if redo else 'before_elapsed'))
                    self.put_row(conn, change['table'], change['key'], target)
                    self._head(conn, change['table'], change['key'], target)
                conn.execute('UPDATE v4_change_journal SET state=? WHERE id=?',
                             ('done' if redo else 'undone', item['id']))
                conn.commit()
                return {'id': item['id'], 'label': item['label'], 'changes': changes}
            except BaseException:
                conn.rollback()
                raise

    def undo(self, expected_id=None):
        return self.replay(expected_id=expected_id)

    def redo(self):
        return self.replay(redo=True)
