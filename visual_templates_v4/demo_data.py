"""Illustrative templates. No production TaskTimer records are read or saved."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class DemoTemplate:
    key: int
    name: str
    task: str
    hours: float
    color_name: str
    color: str


COLORS = (
    ('Без цвета', ''),
    ('Красный', '#e74c3c'),
    ('Оранжевый', '#f39c12'),
    ('Зелёный', '#2ecc71'),
    ('Синий', '#3498db'),
    ('Фиолетовый', '#9b59b6'),
)


DEMO_TEMPLATES = (
    DemoTemplate(1, 'Плановое обновление 1С', 'Обновить конфигурацию и проверить запуск базы', 1.5, 'Оранжевый', '#f39c12'),
    DemoTemplate(2, 'Проверка резервной копии', 'Проверить целостность архивной копии информационной базы', 0.5, 'Зелёный', '#2ecc71'),
    DemoTemplate(3, 'Разбор ошибки обмена', 'Изучить журнал регистрации и проверить обмен данными', 2.0, 'Красный', '#e74c3c'),
    DemoTemplate(4, 'Настройка пользователя', 'Проверить учётную запись и права доступа', 1.0, 'Синий', '#3498db'),
    DemoTemplate(5, 'Проверка обновлений', 'Проверить доступные релизы и подготовить рекомендации', 0.5, 'Фиолетовый', '#9b59b6'),
    DemoTemplate(6, 'Консультация клиента', 'Зафиксировать вопрос и итоговые рекомендации', 1.0, 'Без цвета', ''),
    DemoTemplate(7, 'Регламентное обслуживание', 'Проверить фоновые задания и состояние базы', 2.5, 'Оранжевый', '#f39c12'),
)


def as_duration(hours):
    """Stable Russian hours display for demo labels, without timer logic."""
    v = f'{hours:g}'.replace('.', ',')
    return f'{v} ч'


def search_templates(records, query):
    query = query.casefold().strip()
    return [r for r in records if query in r.name.casefold() or query in r.task.casefold()]


def with_updates(item, name, task, hours, color_name, color):
    """Return a new immutable demo record; never write into application data."""
    return replace(item, name=name, task=task, hours=hours, color_name=color_name, color=color)
