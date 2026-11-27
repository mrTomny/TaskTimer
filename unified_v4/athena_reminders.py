"""Persistent task reminders. No model, network or task mutation is involved."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import re
import sqlite3
import uuid
from types import SimpleNamespace

from tabs.time_service import normalize_datetime, now

TABLE = 'v4_athena_reminders'
FIELDS = {'id','task_id','deadline','kind','due_at','state','last_notified_at'}
TERMINAL = ('Завершено','Успешно','Выполнено')
LIST_COMMAND = 'Напоминания Хроны'
# Legacy typed commands remain local; only the current name is shown in UI.
_LIST_COMMANDS = frozenset(name.casefold() for name in (LIST_COMMAND, 'Напоминания Эйры', 'Напоминания Афины'))


def utc_text(value):
    if value.tzinfo is None:raise ValueError('Reminder time must include a timezone')
    return value.astimezone(timezone.utc).isoformat()


def validate_row(row):
    if not FIELDS <= row.keys():raise ValueError('Неполная запись напоминания')
    for key in ('id','task_id','deadline','kind','due_at','state','last_notified_at'):
        if not isinstance(row[key],str):raise ValueError('Некорректная запись напоминания: '+key)
    if not re.fullmatch('[0-9a-f]{32}',row['id']) or not row['task_id']:
        raise ValueError('Некорректный ID напоминания')
    if row['kind'] not in ('soon','overdue','manual') or row['state'] not in ('pending','notified','dismissed'):
        raise ValueError('Некорректное состояние напоминания')
    for field in ('deadline','due_at','last_notified_at'):
        if row[field]:
            value=datetime.fromisoformat(row[field])
            if value.tzinfo is None:raise ValueError('Напоминание без часового пояса')
    if not row['due_at'] or (row['kind']!='manual' and not row['deadline']):
        raise ValueError('Не задано время напоминания')


def quiet_time(current, values):
    if not values.get('athena_reminder_quiet_enabled',True):return False
    start=values.get('athena_reminder_quiet_start',22)
    end=values.get('athena_reminder_quiet_end',8)
    if start==end:return True
    return start<=current.hour<end if start<end else current.hour>=start or current.hour<end


class ReminderEngine:
    """Notifications have their own state; acknowledging never completes a task.

    The additive table travels with existing DB/full/cloud snapshots. Legacy
    TaskTimer ignores it; no existing rows or task schema are rewritten.
    """
    def __init__(self,db):
        self.db=db
        with closing(db.journal.connect()) as conn,conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS v4_athena_reminders (
                id TEXT PRIMARY KEY, task_id TEXT NOT NULL, deadline TEXT NOT NULL,
                kind TEXT NOT NULL, due_at TEXT NOT NULL, state TEXT NOT NULL,
                last_notified_at TEXT NOT NULL)''')

    def tasks(self):
        # Do not deserialize every task's notes/checklist/history on a periodic UI tick.
        with self.db._reader() as conn:
            rows=conn.execute("SELECT id,task,client,deadline FROM tasks WHERE deleted=0 "
                              "AND status NOT IN ('Завершено','Успешно','Выполнено')").fetchall()
        return {r['id']:SimpleNamespace(id=r['id'],task=r['task'] or '',client=r['client'] or '',
                                       deadline=datetime.fromisoformat(r['deadline']) if r['deadline'] else None) for r in rows}

    @staticmethod
    def live(row,tasks,offset,current):
        task=tasks.get(row['task_id'])
        if task is None:return False
        if row['kind']=='manual':return True
        deadline=normalize_datetime(task.deadline,offset)
        return (deadline is not None and utc_text(deadline)==row['deadline']
                and (row['kind']!='soon' or deadline>current or
                     (row['state']=='pending' and row['last_notified_at'] and datetime.fromisoformat(row['due_at'])>current)))

    def rows(self):
        with closing(self.db.journal.connect()) as conn:
            rows=[dict(row) for row in conn.execute('SELECT * FROM '+TABLE)]
        for row in rows:validate_row(row)
        return rows

    def outstanding(self,offset,current=None):
        current=current or now(offset);tasks=self.tasks()
        return sorted([r for r in self.rows() if r['state']!='dismissed' and self.live(r,tasks,offset,current)],
                      key=lambda r:(r['due_at'],r['id']))

    def scan(self,current,offset,values):
        """Run at most every 30 seconds in the UI adapter; return a bounded batch."""
        if not values.get('athena_reminders_enabled',True):return []
        lead=values.get('athena_reminder_lead_minutes',5)
        tasks=self.tasks();stamp=utc_text(current)
        with closing(self.db.journal.connect()) as conn,conn:
            for task in tasks.values():
                deadline=normalize_datetime(task.deadline,offset)
                if deadline is None or deadline>current+timedelta(minutes=lead):continue
                kind='overdue' if deadline<=current else 'soon'
                due=utc_text(deadline)
                ident=hashlib.sha256((task.id+'|'+due+'|'+kind).encode()).hexdigest()[:32]
                conn.execute('INSERT OR IGNORE INTO '+TABLE+' VALUES (?,?,?,?,?,?,?)',
                             (ident,task.id,due,kind,stamp,'pending',''))
        if quiet_time(current,values):return []
        rows=self.rows()
        snoozed={r['task_id'] for r in rows if r['state']=='pending' and r['last_notified_at']
                 and datetime.fromisoformat(r['due_at'])>current}
        delivered=[datetime.fromisoformat(r['last_notified_at']) for r in rows if r['last_notified_at']]
        # Persisted cooldown also survives restarts and guards a backward wall-clock jump.
        ready=[r for r in rows if r['state']=='pending' and datetime.fromisoformat(r['due_at'])<=current
               and r['task_id'] not in snoozed and self.live(r,tasks,offset,current)
               and (r['kind']!='soon' or r['last_notified_at'] or
                    datetime.fromisoformat(r['deadline'])<=current+timedelta(minutes=lead))]
        if delivered and current<max(delivered)+timedelta(minutes=10):
            # Advance warnings and deadline escalation must not miss their time
            # because an unrelated backlog batch was delivered recently.
            warned={(r['task_id'],r['deadline']) for r in rows if r['kind']=='soon' and r['last_notified_at']}
            ready=[r for r in ready if r['kind'] in ('manual','soon') or r['last_notified_at']
                   or (r['task_id'],r['deadline']) in warned]
        ready.sort(key=lambda r:(r['kind']!='manual',r['kind']!='overdue',r['due_at'],r['id']))
        # One reminder per task per batch, even when a snoozed manual reminder coincides with its deadline.
        batch=[];seen=set()
        for row in ready:
            if row['task_id'] not in seen:batch.append(row);seen.add(row['task_id'])
            if len(batch)==5:break
        return batch

    def notified(self,rows,current):
        with closing(self.db.journal.connect()) as conn,conn:
            for row in rows:
                conn.execute('UPDATE '+TABLE+" SET state='notified',last_notified_at=? WHERE id=? AND state='pending'",
                             (utc_text(current),row['id']))

    def act(self,ids,action,current):
        if action not in ('snooze','dismiss'):raise ValueError('Unknown reminder action')
        with closing(self.db.journal.connect()) as conn,conn:
            for ident in ids:
                if action=='snooze':
                    conn.execute('UPDATE '+TABLE+" SET state='pending',due_at=? WHERE id=? AND state!='dismissed'",
                                 (utc_text(current+timedelta(minutes=15)),ident))
                else:conn.execute('UPDATE '+TABLE+" SET state='dismissed' WHERE id=?",(ident,))

    def manual(self,task_id,due):
        if task_id not in self.tasks():raise ValueError('Задача недоступна или завершена')
        ident=uuid.uuid4().hex
        with closing(self.db.journal.connect()) as conn,conn:
            conn.execute('INSERT INTO '+TABLE+' VALUES (?,?,?,?,?,?,?)',
                         (ident,task_id,'','manual',utc_text(due),'pending',''))
        return ident

    def describe(self,rows,offset):
        tasks=self.tasks();lines=[]
        for row in rows:
            task=tasks.get(row['task_id'])
            if task is None:continue
            deadline=normalize_datetime(task.deadline,offset)
            reason={'soon':'Приближается срок','overdue':'Срок уже наступил','manual':'Ты просил напомнить'}[row['kind']]
            lines.append(f'{reason}: {task.task[:120]} · {task.client[:60]}\n'
                         f'Срок задачи: {deadline:%d.%m.%Y %H:%M} · #{row["id"][:8]}')
        return '\n\n'.join(lines)


class ReminderCommands:
    def __init__(self,bridge,engine,on_action=None):
        self.bridge=bridge;self.engine=engine;self.on_action=on_action

    def hint(self):
        rows=self.engine.outstanding(self.bridge.host.tz_offset)
        notified=[r for r in rows if r['state']=='notified']
        if not notified:return '',[LIST_COMMAND]
        key=notified[-1]['id'][:8]
        return f'Напоминаний Хроны: {len(rows)}. Принято скрывает только напоминание.',[
            'Позже 15 мин · '+key,'Принято · '+key,LIST_COMMAND]

    def handle(self,value):
        lower=value.casefold()
        if not (lower in _LIST_COMMANDS or lower.startswith(('позже 15 мин · ','принято · ','напомни о '))):return False
        self.bridge._append('user',value)
        try:response=self.execute(value)
        except (ValueError,OSError,RuntimeError,sqlite3.Error) as exc:response='Не удалось выполнить запрос напоминаний: '+str(exc)
        self.bridge._append('athena',response);return True

    def execute(self,value):
        offset=self.bridge.host.tz_offset;current=now(offset)
        if value.casefold() in _LIST_COMMANDS:
            rows=self.engine.outstanding(offset,current)
            if not rows:return ('Активных напоминаний пока нет. Я сама проверяю сроки, пока TaskTimer работает. '
                                'Можно попросить: «Напомни о выбранной задаче через 30 минут» или «Напомни о выбранной задаче завтра в 15:00».')
            parts=[]
            for row in rows[:10]:
                due=normalize_datetime(datetime.fromisoformat(row['due_at']),offset)
                parts.append(self.engine.describe([row],offset)+f'\nСледующий сигнал: {due:%d.%m %H:%M}' if row['state']=='pending'
                             else self.engine.describe([row],offset)+'\nУже сообщила; жду твоего решения.')
            text='\n\n'.join(parts)
            return (text[:2900]+f'\nВсего: {len(rows)}. «Позже 15 мин · ID» или «Принято · ID» — ID после #. '
                    'Принято не завершает задачу. Тихие часы и выключение инициативы — в Уведомлениях.')
        m=re.fullmatch(r'(Позже 15 мин|Принято) · ([0-9a-f]{8})',value,re.I)
        if m:
            rows=[r for r in self.engine.outstanding(offset,current) if r['id'].startswith(m[2])]
            if len(rows)!=1:raise ValueError('Кнопка напоминания устарела. Открой «Напоминания Хроны».')
            snooze=m[1].casefold().startswith('позже')
            ids=[rows[0]['id']]
            self.engine.act(ids,'snooze' if snooze else 'dismiss',current)
            if self.on_action is not None:self.on_action(ids)
            return 'Напомню через 15 минут с учётом тихих часов.' if snooze else 'Принято. Напоминание скрыто; сама задача не изменена.'
        m=re.fullmatch(r'напомни о выбранной задаче (?:через (\d{1,5}) минут[уы]?|(?:на )?(.+))',value,re.I)
        if not m:raise ValueError('Например: «Напомни о выбранной задаче через 30 минут» или «Напомни о выбранной задаче завтра в 15:00».')
        task=self.bridge.context_provider() if self.bridge.context_provider else None
        if task is None:raise ValueError('Сначала выбери задачу.')
        if m[1]:
            minutes=int(m[1])
            if not 1<=minutes<=10080:raise ValueError('Укажи от 1 до 10080 минут.')
            due=current+timedelta(minutes=minutes)
        else:due=self.bridge.commands().date(m[2],offset)
        key=self.engine.manual(task.id,due)
        from .settings_live_access import read_test_settings
        enabled=read_test_settings(self.bridge.host)['athena_reminders_enabled']
        warning='' if enabled else ' Напоминания сейчас выключены: включи инициативу Хроны в Уведомлениях.'
        return f'Напомню {due:%d.%m.%Y в %H:%M} (UTC{offset:+g}), с учётом тихих часов. ID: {key[:8]}. Срок задачи не изменён.'+warning
