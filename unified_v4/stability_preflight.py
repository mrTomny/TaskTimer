"""Read-only integrity gate for the isolated TaskTimer V4 TEST profile.

This check is intentionally separate from legacy tabs.* modules, as those may
initialize services or create writable files when imported. No repairs, copies,
network operations or new profile files are performed here.
"""
from __future__ import annotations

import json
import math
from contextlib import closing
import os
import sqlite3
from datetime import datetime
from pathlib import Path


class TestProfileIntegrityError(RuntimeError):
    """Startup refused to avoid treating damaged TEST data as empty data."""
    __test__ = False  # helper, not a pytest test class


def _expected_test_profile() -> Path:
    appdata = os.environ.get('APPDATA')
    if not appdata:
        raise TestProfileIntegrityError('APPDATA не задана: нельзя подтвердить TEST-профиль.')
    return Path(appdata).absolute() / 'TaskTimer_TestSandbox'


def _check_file(path: Path) -> bool:
    if path.is_symlink() or (hasattr(path,"is_junction") and path.is_junction()):
        raise TestProfileIntegrityError(f'Символьная ссылка вместо файла TEST: {path.name}')
    if not path.exists():
        return False
    if not path.is_file():
        raise TestProfileIntegrityError(f'Ожидался файл TEST: {path.name}')
    return True



def _iso_date(value, field):
    if value is None or value == '':
        return  # Existing nullable fields remain migration-compatible.
    if not isinstance(value, str):
        raise TestProfileIntegrityError('Некорректная дата TEST: ' + field)
    try:
        datetime.fromisoformat(value)
    except ValueError as exc:
        raise TestProfileIntegrityError('Некорректная дата TEST: ' + field) from exc


def _row_content(row, table):
    key = row.get('id')
    if table == 'tasks':
        if not isinstance(key, str) or not key:
            raise TestProfileIntegrityError('Некорректный ID TEST-задачи')
        for field in ('deadline', 'agreed_deadline', 'updated_at', 'active_since'):
            if field in row:
                _iso_date(row[field], field)
        spent = row.get('time_spent')
        if spent is not None and (type(spent) is not int or spent < 0):
            raise TestProfileIntegrityError('Некорректное затраченное время TEST')
        if row.get('deleted') not in (None, 0, 1):
            raise TestProfileIntegrityError('Некорректный признак удаления TEST')
        text_fields = ('client', 'task', 'status', 'notes', 'color')
        for column in ('completed_dates', 'subtasks', 'history'):
            raw = row.get(column)
            if raw is None or raw == '':
                continue
            try:
                parsed = json.loads(raw)
            except (TypeError, ValueError) as exc:
                raise TestProfileIntegrityError('tasks_test.db: недопустимый JSON в ' + column) from exc
            if not isinstance(parsed, list):
                raise TestProfileIntegrityError('tasks_test.db: ожидался список JSON в ' + column)
            if column == 'history':
                for event in parsed:
                    if (not isinstance(event, dict) or not isinstance(event.get('timestamp'), str)
                            or not event['timestamp'] or not isinstance(event.get('action'), str)):
                        raise TestProfileIntegrityError('Некорректный элемент истории TEST-задачи')
                    _iso_date(event['timestamp'], 'history.timestamp')
            elif column == 'subtasks':
                if any(not isinstance(x, dict) or not isinstance(x.get('text'), str) for x in parsed):
                    raise TestProfileIntegrityError('Некорректный пункт чек-листа TEST')
            else:
                for value in parsed:
                    if not isinstance(value, str) or not value:
                        raise TestProfileIntegrityError('Некорректная дата завершения TEST')
                    try:
                        datetime.strptime(value, '%d.%m.%Y')
                    except ValueError:
                        _iso_date(value, 'completed_dates')
    else:
        if type(key) is not int or key <= 0:
            raise TestProfileIntegrityError('Некорректный ID TEST: ' + table)
        if table == 'notes':
            text_fields = ('title', 'content')
            if 'updated_at' in row:
                _iso_date(row['updated_at'], 'notes.updated_at')
        else:
            text_fields = ('name', 'task_text', 'color')
            hours = row.get('hours')
            if hours is not None and (type(hours) not in (int, float) or not math.isfinite(hours) or hours < 0):
                raise TestProfileIntegrityError('Некорректная длительность TEST-шаблона')
    for field in text_fields:
        if row.get(field) is not None and not isinstance(row[field], str):
            raise TestProfileIntegrityError('Некорректное текстовое поле TEST: ' + field)


def _journal_image(raw, table, key):
    if raw is None:
        return
    if not isinstance(raw, dict) or 'id' not in raw or str(raw['id']) != str(key):
        raise TestProfileIntegrityError('Некорректный снимок строки в журнале Undo/Redo')
    _row_content(raw, table)

def _check_settings(path: Path) -> None:
    if not _check_file(path):
        return  # Empty first-run profile is valid.
    if path.stat().st_size > 2_000_000:
        raise TestProfileIntegrityError('TEST settings exceed the safe size limit')
    try:
        with path.open('r', encoding='utf-8') as source:
            contents = json.load(source)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise TestProfileIntegrityError(
            'Настройки TEST повреждены или недоступны (settings_test.json). '
            'Запуск остановлен, чтобы не затереть их настройками по умолчанию.'
        ) from exc
    if not isinstance(contents, dict):
        raise TestProfileIntegrityError('settings_test.json: ожидается объект JSON, а не список/строка.')
    for field in ('athena_reminders_enabled','athena_reminder_quiet_enabled'):
        if field in contents and type(contents[field]) is not bool:
            raise TestProfileIntegrityError('Некорректный переключатель напоминаний: '+field)
    for field,allowed in (('athena_reminder_lead_minutes',(5,15,30,60)),
                          ('athena_reminder_quiet_start',range(24)),('athena_reminder_quiet_end',range(24))):
        if field in contents and (type(contents[field]) is not int or contents[field] not in allowed):
            raise TestProfileIntegrityError('Некорректное время напоминаний: '+field)
    for field in ('show_exit_warning', 'auto_backup', 'dev_mode', 'beta_channel'):
        if field == 'beta_channel' and contents.get(field) is None:
            # Older DEV save_settings wrote null when its legacy checkbox was
            # absent. The host normalizes this known missing value to False.
            continue
        if field in contents and type(contents[field]) is not bool:
            raise TestProfileIntegrityError('settings_test.json: ожидается bool в ' + field)
    if 'volume_level' in contents and (type(contents['volume_level']) is not int or not 0 <= contents['volume_level'] <= 100):
        raise TestProfileIntegrityError('settings_test.json: volume_level вне диапазона 0..100')
    if 'tz_offset' in contents:
        value = contents['tz_offset']
        try:
            offset = float(value)
        except (TypeError, ValueError) as exc:
            raise TestProfileIntegrityError('settings_test.json: некорректный tz_offset') from exc
        if type(value) is bool or not math.isfinite(offset) or not -14 <= offset <= 14:
            raise TestProfileIntegrityError('settings_test.json: tz_offset вне диапазона -14..14')


def _check_sqlite(path: Path) -> None:
    if not _check_file(path):
        return  # DatabaseManager is responsible for first creation.
    if path.stat().st_size == 0:
        raise TestProfileIntegrityError('tasks_test.db пуста (0 байт); запуск остановлен.')
    try:
        # URI mode=ro refuses to create/replace the database. No checkpoint,
        # VACUUM, REINDEX or journal mode changes are attempted.
        uri = path.absolute().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=3.0)) as db:
            rows = db.execute('PRAGMA quick_check').fetchall()
            if rows != [('ok',)]:
                raise TestProfileIntegrityError('tasks_test.db: SQLite quick_check НЕ OK.')
            db.row_factory = sqlite3.Row
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'tasks' not in tables:
                raise TestProfileIntegrityError('TEST SQLite has no tasks table; startup refused')
            required = {
                'tasks': {'id', 'client', 'task', 'deadline', 'status', 'notes', 'completed_dates',
                          'color', 'subtasks', 'history', 'time_spent', 'active_since'},
                'notes': {'id', 'title', 'content', 'updated_at'},
                'templates': {'id', 'name', 'task_text', 'hours', 'color'},
            }
            if 'v4_athena_reminders' in tables:
                fields={'id','task_id','deadline','kind','due_at','state','last_notified_at'}
                schema=list(db.execute('PRAGMA table_info(v4_athena_reminders)'))
                if not fields<={r['name'] for r in schema} or not any(r['name']=='id' and r['pk'] for r in schema):
                    raise TestProfileIntegrityError('Несовместимая схема напоминаний Хроны')
                # This pure policy module has no DB/profile initialization side effects.
                from .athena_reminders import validate_row
                for row in db.execute('SELECT * FROM v4_athena_reminders'):
                    try:validate_row(dict(row))
                    except (TypeError,ValueError) as exc:
                        raise TestProfileIntegrityError('Повреждены напоминания Хроны') from exc
            for table, columns in required.items():
                if table not in tables:
                    continue  # Notes/templates may be created by a legacy migration.
                schema = list(db.execute('PRAGMA table_info(' + table + ')'))
                if (not columns <= {r['name'] for r in schema}
                        or not any(r['name'] == 'id' and r['pk'] for r in schema)):
                    raise TestProfileIntegrityError('Несовместимая схема TEST: ' + table)
                for row in db.execute('SELECT * FROM ' + table):
                    _row_content(dict(row), table)
            if 'v4_change_journal' in tables:
                for row in db.execute('SELECT actor,created_at,state,changes FROM v4_change_journal'):
                    if row['actor'] not in ('user', 'athena', 'system') or row['state'] not in ('done', 'undone', 'system', 'abandoned'):
                        raise TestProfileIntegrityError('Некорректное состояние журнала Undo/Redo')
                    _iso_date(row['created_at'], 'journal.created_at')
                    try:
                        changes = json.loads(row['changes'])
                    except (TypeError, ValueError) as exc:
                        raise TestProfileIntegrityError('Журнал Undo/Redo повреждён') from exc
                    if not isinstance(changes, list) or not changes:
                        raise TestProfileIntegrityError('Некорректная запись журнала Undo/Redo')
                    for change in changes:
                        if (not isinstance(change, dict) or change.get('table') not in required
                                or not {'key', 'before', 'after'} <= set(change)):
                            raise TestProfileIntegrityError('Некорректная запись журнала Undo/Redo')
                        for field in ('before', 'after'):
                            _journal_image(change[field], change['table'], change['key'])
            if 'v4_journal_heads' in tables:
                for table, key, raw in db.execute('SELECT table_name,record_key,image FROM v4_journal_heads'):
                    if table not in required:
                        raise TestProfileIntegrityError('Некорректная таблица в журнале Undo/Redo')
                    try:
                        image = json.loads(raw)
                    except (TypeError, ValueError) as exc:
                        raise TestProfileIntegrityError('Состояние Undo/Redo повреждено') from exc
                    _journal_image(image, table, key)
    except TestProfileIntegrityError:
        raise
    except (sqlite3.Error, OSError) as exc:
        raise TestProfileIntegrityError(
            'TEST-база не прошла проверку SQLite (или занята/недоступна). '
            'Никаких исправлений и перезаписи не выполнялось.'
        ) from exc


def ensure_test_profile_ready(profile: str | os.PathLike[str]) -> None:
    """Raise on unsafe/corrupted TEST profile. Does not mutate any files."""
    path = Path(profile).absolute()
    expected = _expected_test_profile()
    if (os.path.normcase(str(path)) != os.path.normcase(str(expected))
            or path.name != 'TaskTimer_TestSandbox'):
        raise TestProfileIntegrityError('Отказ: проверка разрешена только для APPDATA/TaskTimer_TestSandbox.')
    if path.is_symlink() or (hasattr(path,"is_junction") and path.is_junction()):
        raise TestProfileIntegrityError('TEST-профиль является символьной ссылкой: запуск запрещён.')
    if path.exists() and not path.is_dir():
        raise TestProfileIntegrityError('TEST-профиль не является каталогом.')
    if not path.exists():
        return  # First launch, profile directory not yet created.
    _check_settings(path / 'settings_test.json')
    _check_sqlite(path / 'tasks_test.db')


def ensure_profile_ready(spec):
    if spec.test:return ensure_test_profile_ready(spec.directory)
    path=spec.verify()
    if not path.exists():return
    _check_settings(path/spec.settings)
    _check_sqlite(path/spec.database)


if __name__ == '__main__':
    import sys
    try:
        ensure_test_profile_ready(_expected_test_profile())
    except TestProfileIntegrityError as error:
        print('FAIL  ' + str(error), file=sys.stderr)
        sys.exit(1)
    print('PASS  TEST settings and SQLite read-only preflight (no changes).')
