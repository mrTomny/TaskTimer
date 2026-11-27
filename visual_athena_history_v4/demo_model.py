"""In-memory example messages. Never accesses Chrona history or user files."""
from dataclasses import dataclass
from typing import Tuple

@dataclass(frozen=True)
class DemoMessage:
    role: str
    time: str
    text: str

STANDARD: Tuple[DemoMessage, ...] = (
    DemoMessage('Хрона', '09:14', 'Доброе утро. Готова показать задачи на сегодня.'),
    DemoMessage('Вы', '09:15', 'Покажи задачи на сегодня.'),
    DemoMessage('Хрона', '09:15', 'На сегодня запланировано 4 задачи. Две в ожидании, одна в работе и одна требует внимания.'),
    DemoMessage('Вы', '09:18', 'Что сейчас в работе?'),
    DemoMessage('Хрона', '09:18', 'Сейчас открыта задача «Обновление тестовой базы». До срока осталось 1 час 20 минут.'),
    DemoMessage('Вы', '11:42', 'Покажи завершённые за день.'),
    DemoMessage('Хрона', '11:42', 'За сегодня завершена 1 демонстрационная задача. Данные в этом окне — только пример.'),
)
LONG: Tuple[DemoMessage, ...] = STANDARD + tuple(
    DemoMessage('Вы' if i % 2 else 'Хрона', f'{12 + i//8:02d}:{i%60:02d}',
                ('Контроль читаемости длинной записи. ' * 4) + f'Сообщение {i+1}.')
    for i in range(24)
)

def get_demo(state='standard') -> Tuple[DemoMessage, ...]:
    if state == 'empty': return ()
    if state == 'long': return LONG
    if state == 'standard': return STANDARD
    raise ValueError('Unknown demo state')

def filter_messages(messages, query='', role='Все'):
    needle = query.casefold().strip()
    if role not in ('Все', 'Вы', 'Хрона'):
        raise ValueError('Unsupported role filter')
    return tuple(m for m in messages if
                 (role == 'Все' or m.role == role) and
                 (not needle or needle in m.text.casefold()))

