"""Fixed, in-memory Chrona V4 visual-first sample dialogues.

No model, tasks repository, settings, persistence, IPC, or background work.
This is deliberately a fictional UI dataset, not an assistant response service.
"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Message:
    role: str
    text: str
    time: str = '14:20'

    def __post_init__(self):
        if self.role not in ('assistant', 'user', 'system'):
            raise ValueError('Unknown message role')


@dataclass
class DemoThread:
    key: str
    title: str
    caption: str
    messages: list[Message] = field(default_factory=list)


def fixed_threads() -> dict[str, DemoThread]:
    return {
        'today': DemoThread('today', 'Задачи на сегодня', 'Сегодня · 14:20', [
            Message('user', 'Хрона, покажи задачи на сегодняшний день.', '14:18'),
            Message('assistant', 'ДЕМО-СВОДКА · 3 ноября 2026\n\n• Обновить конфигурацию 1С — в работе\n• Проверить регламентные задания — ожидание\n• Отправить документы через ЭДО — запланировано\n\nЭто пример отображения ответа. Реальные задачи не загружены.', '14:19'),
            Message('user', 'Что требует внимания в первую очередь?', '14:19'),
            Message('assistant', 'ДЕМО: сначала проверь регламентные задания — у них самый близкий срок. Затем продолжай обновление 1С. Реальный анализ рисков пока не подключён.', '14:20'),
        ]),
        'regulations': DemoThread('regulations', 'Регламентные задания', 'Вчера · 17:45', [
            Message('user', 'Составь краткий порядок проверки регламентных заданий.', '17:42'),
            Message('assistant', 'ДЕМО-ПЛАН\n1. Проверить расписание и активность.\n2. Изучить последние ошибки.\n3. Запустить тестовое выполнение.\n4. Зафиксировать результат в заметках.\n\nДействия в TaskTimer не выполнялись.', '17:45'),
        ]),
        'notes': DemoThread('notes', 'Итоги проверки базы', '30 октября · 11:08', [
            Message('user', 'Помоги оформить итоговую запись после проверки базы.', '11:05'),
            Message('assistant', 'ДЕМО-ЧЕРНОВИК\nПроверены основные механизмы базы 1С. Обнаруженные замечания зафиксированы, дальнейшие действия согласуются отдельно.\n\nЭто пример текста, не изменение заметок.', '11:08'),
        ]),
    }


class DemoSession:
    """RAM-only state: every interaction is intentionally lost at close."""

    def __init__(self):
        self.threads = fixed_threads()
        self.selected = 'today'
        self.next_thread = 1
        self.context_open = True

    @property
    def current(self) -> DemoThread:
        return self.threads[self.selected]

    def select(self, key: str) -> DemoThread:
        if key not in self.threads:
            raise KeyError(key)
        self.selected = key
        return self.current

    def create_thread(self) -> DemoThread:
        key = f'new-{self.next_thread}'
        self.next_thread += 1
        thread = DemoThread(key, 'Новый диалог', 'Только в этой сессии', [
            Message('system', 'VISUAL DEMO · История и контекст не сохраняются. Здесь нет подключения к модели.', ''),
        ])
        self.threads[key] = thread
        self.selected = key
        return thread

    def send(self, text: str) -> bool:
        text = text.strip()
        if not text:
            return False
        if len(text) > 3000:
            raise ValueError('Maximum demo request length is 3000 characters')
        thread = self.current
        thread.messages.append(Message('user', text, 'сейчас'))
        thread.messages.append(Message('assistant', demo_reply(text), 'демо'))
        return True


def demo_reply(text: str) -> str:
    """Clearly labeled deterministic preview; not a model or real task query."""
    text = text.casefold()
    if any(word in text for word in ('сегодня', 'задач', 'список')):
        return ('ДЕМО-ОТВЕТ · Задачи на сегодня\n'
                '• Обновить конфигурацию 1С\n'
                '• Проверить регламентные задания\n'
                '• Отправить документы через ЭДО\n\n'
                'Список вымышленный, к базе TaskTimer обращений нет.')
    if any(word in text for word in ('риск', 'ошиб', 'проверк')):
        return ('ДЕМО-ОТВЕТ · Возможные проверки\n'
                '1. Проверить срок и статус.\n'
                '2. Изучить историю и ошибки.\n'
                '3. Зафиксировать следующий шаг.\n\n'
                'Это не фактический анализ выбранной задачи.')
    if any(word in text for word in ('план', 'шаг', 'порядок')):
        return ('ДЕМО-ОТВЕТ · Пример шагов\n'
                '1. Уточнить текущее состояние.\n'
                '2. Проверить зависимости.\n'
                '3. Выполнить контрольную проверку.\n\n'
                'Реальные действия не выполняются.')
    return ('VISUAL DEMO · ДЕМО-ОТВЕТ: сообщение показано в макете диалога.\n'
            'Модель, память и действия пока не подключены. ' 
            'После визуальной приёмки интегрируем существующую Хрону TaskTimer.')


def search_threads(threads: dict[str, DemoThread], query: str) -> list[str]:
    q = query.strip().casefold()
    return [key for key, thread in threads.items()
            if not q or q in thread.title.casefold() or q in thread.caption.casefold()]
