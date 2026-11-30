"""Deterministic, in-memory illustrative archive records. Nothing is persisted."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, timedelta

DEMO_TODAY = date(2026, 11, 5)


@dataclass(frozen=True)
class ArchiveRecord:
    key: str
    completed: date
    client: str
    task: str
    minutes: int


# These are NOT user records. Only supported legacy archive columns are shown:
# completion date, client, task, time spent.
RECORDS: tuple[ArchiveRecord, ...] = (
    ArchiveRecord('a01', date(2026, 11, 5), 'ООО «Север»', 'Обновление конфигурации Бухгалтерия 3.0', 95),
    ArchiveRecord('a02', date(2026, 11, 5), 'ИП Ларина', 'Проверка обмена электронными документами', 44),
    ArchiveRecord('a03', date(2026, 11, 4), 'АО «Вектор»', 'Настройка прав пользователей', 82),
    ArchiveRecord('a04', date(2026, 11, 3), 'ООО «Север»', 'Разбор ошибки синхронизации', 138),
    ArchiveRecord('a05', date(2026, 11, 2), 'Группа «Меридиан»', 'Обновление типовой базы', 67),
    ArchiveRecord('a06', date(2026, 10, 31), 'ИП Ларина', 'Подготовка копии для тестирования', 36),
    ArchiveRecord('a07', date(2026, 10, 29), 'АО «Вектор»', 'Проверка регламентных заданий', 58),
    ArchiveRecord('a08', date(2026, 10, 27), 'ООО «Север»', 'Восстановление параметров печати', 29),
    ArchiveRecord('a09', date(2026, 10, 24), 'Группа «Меридиан»', 'Контроль последовательности документов', 74),
    ArchiveRecord('a10', date(2026, 10, 21), 'ООО «Восток»', 'Проверка обновления справочников', 107),
    ArchiveRecord('a11', date(2026, 10, 14), 'АО «Вектор»', 'Диагностика обмена', 122),
    ArchiveRecord('a12', date(2026, 10, 9), 'ООО «Восток»', 'Настройка резервного копирования', 51),
    ArchiveRecord('a13', date(2026, 9, 26), 'ИП Ларина', 'Подготовка тестовых данных', 45),
    ArchiveRecord('a14', date(2026, 9, 11), 'Группа «Меридиан»', 'Проверка отчёта после обновления', 63),
    ArchiveRecord('a15', date(2026, 8, 16), 'ООО «Север»', 'Архивная проверка конфигурации', 32),
)


def spent_label(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    return f'{hours} ч {mins:02d} мин' if hours else f'{mins} мин'


def total_label(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    return f'{hours} ч {mins:02d} мин'


def filter_records(query: str = '', period: int = 0, client: str = 'Все клиенты') -> list[ArchiveRecord]:
    query = query.casefold().strip()
    cutoff = DEMO_TODAY - timedelta(days=period - 1) if period else None
    records = [item for item in RECORDS if
        (cutoff is None or item.completed >= cutoff) and
        (client == 'Все клиенты' or item.client == client) and
        (not query or query in f'{item.task} {item.client} {item.completed:%d.%m.%Y}'.casefold())]
    return sorted(records, key=lambda record: (record.completed, record.key), reverse=True)
