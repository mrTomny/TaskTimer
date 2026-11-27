"""Deterministic confirmed task commands; model output can never execute them."""
import re,secrets,time
from datetime import datetime,timedelta
from tabs.time_service import now,get_timezone

HELP='Команды Хроны'
_HELP_COMMANDS = frozenset(name.casefold() for name in (HELP, 'Команды Эйры', 'Команды Афины'))
_UNDO_PREFIXES = ('отменить изменение хроны ', 'отменить изменение эйры ', 'отменить изменение афины ')
HELP_TEXT=('Создай задачу "Название" для "Клиент" на завтра в 15:00\n'
           'Перенеси выбранную задачу на 20.11.2026 в 16:30\n'
           'Вместо выбранной задачи можно указать "Точное название" или #ID. '
           'Покажу предпросмотр; сохраню только после отдельного подтверждения.')


class AthenaCommands:
    def __init__(self,bridge):self.bridge=bridge;self.pending=None;self.undo_id=None
    def hint(self):
        if self.pending:
            p=self.pending
            return p['preview'],['Подтвердить действие '+p['token'],'Отменить действие '+p['token']]
        if self.undo_id:return 'Последнее подтверждённое действие можно отменить.',['Отменить изменение Хроны '+str(self.undo_id)]
        return 'Создание и перенос задач доступны после подтверждения.',[HELP]
    def flush(self):
        ws=getattr(self.bridge.host,'_v4_crystal_workspace',None)
        if ws is not None and (ws.screens['home'].flush_notes() is False or ws.screens['notes'].flush_pending() is False):raise ValueError('Сначала сохрани текущий текст.')
    def date(self,text,offset):
        m=re.fullmatch(r'(сегодня|завтра|\d{2}\.\d{2}\.\d{4})\s+в\s+(\d{1,2}:\d{2})',text,re.I)
        if not m:raise ValueError('Укажи точную дату и время: на завтра в 15:00 или на 20.11.2026 в 15:00.')
        current=now(offset)
        day=current.date()+timedelta(days=1 if m[1].lower()=='завтра' else 0) if m[1].lower() in ('сегодня','завтра') else datetime.strptime(m[1],'%d.%m.%Y').date()
        hour,minute=map(int,m[2].split(':'));due=datetime(day.year,day.month,day.day,hour,minute,tzinfo=get_timezone(offset))
        if due<=current:raise ValueError('Укажи будущий срок.')
        return due
    def handle(self,value):
        lower=value.casefold();bridge=self.bridge
        recognized=lower in _HELP_COMMANDS or lower.startswith(('создай задачу','создать задачу','перенеси ','перенести ','подтвердить действие ','отменить действие ')+_UNDO_PREFIXES)
        if not recognized:return False
        bridge._append('user',value)
        try:
            response=self.execute(value)
        except (ValueError,RuntimeError,OSError) as exc:response=str(exc)
        bridge._append('athena',response);return True
    def execute(self,value):
        if value.casefold() in _HELP_COMMANDS:return HELP_TEXT
        controller=getattr(self.bridge.host,'controller',None)
        if controller is None:raise ValueError('Контроллер задач недоступен.')
        if value.casefold().startswith(_UNDO_PREFIXES):
            if self.undo_id is None or value.rsplit(' ',1)[-1]!=str(self.undo_id):raise ValueError('Эта кнопка Undo устарела.')
            ident=self.undo_id;self.undo_id=None
            if not controller.handle_undo(expected_id=ident):raise ValueError(controller.last_error or 'Действие уже отменено.')
            return 'Изменение Хроны отменено.'
        if value.startswith(('Подтвердить действие ','Отменить действие ')):
            p=self.pending
            if p is None or value.split()[-1]!=p['token']:raise ValueError('Предпросмотр устарел. Повтори запрос.')
            if value.startswith('Отменить'):self.pending=None;return 'Действие отменено без сохранения.'
            self.pending=None
            if time.monotonic()-p['created']>300:raise ValueError('Предпросмотр старше пяти минут. Повтори запрос.')
            self.flush()
            result=controller.handle_athena_proposal(p)
            if not result:raise ValueError(controller.last_error or 'Не удалось сохранить действие.')
            self.undo_id=result['journal_id']
            return 'Сохранено. ID задачи: '+str(result['task_id'])+'. Доступна отмена изменения.'
        self.pending=None;self.flush();offset=self.bridge.host.tz_offset
        m=re.fullmatch(r'созда[йт][ь]? задачу\s+"([^"]{1,600})"(?:\s+для\s+"([^"]{1,300})")?\s+на\s+(.+)',value,re.I)
        if m:
            due=self.date(m[3],offset);p={'action':'create','title':m[1].strip(),'client':(m[2] or '').strip(),'deadline':due}
            preview=f'Создать задачу: {p["title"]}\nКлиент: {p["client"] or "не указан"}'
        else:
            m=re.fullmatch(r'перен(?:еси|ести)\s+(.+?)\s+на\s+(.+)',value,re.I)
            if not m:raise ValueError(HELP_TEXT)
            due=self.date(m[2],offset);target=m[1].strip()
            self.bridge.repo.force_reload()
            if target.casefold()=='выбранную задачу':task=self.bridge.context_provider() if self.bridge.context_provider else None
            else:
                matches=[t for t in self.bridge.repo.get_all() if ('#'+t.id==target or ('"'+t.task+'"').casefold()==target.casefold())]
                if len(matches)!=1:raise ValueError('Нужно точное название единственной задачи или #ID. Совпадений: '+str(len(matches)))
                task=matches[0]
            if task is None:raise ValueError('Сначала выбери задачу.')
            task=self.bridge.repo.get_by_id(task.id)
            if task is None or task.deleted:raise ValueError('Задача больше недоступна.')
            if task.status in ('Завершено','Успешно','Выполнено'):raise ValueError('Завершённую задачу переносить нельзя.')
            expected=controller.db_manager.task_row(task.id)
            if any(expected.get(k)!=v for k,v in controller.db_manager.task_values(task).items()):raise ValueError('Задача изменилась. Повтори запрос.')
            p={'action':'reschedule','id':task.id,'expected':expected,'deadline':due}
            preview=f'Перенести: {task.task}\nКлиент: {task.client}\nID: {task.id}'
            if task.status=='В работе':preview+='\nТекущий таймер будет остановлен; задача перейдёт в ожидание.'
        p.update(offset=offset,token=secrets.token_hex(4),created=time.monotonic())
        p['preview']=preview+f'\nСрок: {due:%d.%m.%Y %H:%M} (UTC{offset:+g})\nПодтверди сохранение.'
        self.pending=p
        return p['preview']
