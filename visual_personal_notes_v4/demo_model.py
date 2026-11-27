"""Deterministic synthetic personal notes model; no persistence or TaskTimer imports."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime

@dataclass
class DemoNote:
    key: int
    title: str
    content: str
    updated: str


SAMPLES = (
    ('Полезные команды', 'PowerShell и служебные заметки\n\nПроверить состояние системы\nПроверить свободное место на дисках\nСохранить результаты диагностики\n\nПолезная ссылка: https://www.python.org/'),
    ('Рабочие заметки', 'Независимые записи для повседневной работы.\n\n• Проверить очередность обновлений\n• Уточнить детали по клиенту\n• Записать результаты звонка\n\nЭти заметки не привязаны ни к одной задаче.'),
    ('Идеи и планы', 'Идеи для будущих улучшений:\n\n• Удобное редактирование нескольких записей\n• Быстрый поиск по заголовку и тексту\n• Клавиатурные сочетания\n\nПроверить отображение длинных заметок.'),
    ('Черновик', 'Быстрые мысли, которые стоит сохранить для себя.\n\nЗдесь можно редактировать текст без переключения на задачу.'),
)


def normalized_title(value: str) -> str:
    return ' '.join(value.strip().split())


def snippet(content: str, limit=84) -> str:
    text = ' '.join(content.split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + '…'


def count_words(content: str) -> int:
    return len(content.split())


class DemoNotes:
    """Pure in-memory store; intentionally has no save/load methods."""
    def __init__(self, now='Сегодня, 12:10'):
        self._items: dict[int, DemoNote] = {}
        self._next_key = 1
        for title, content in SAMPLES:
            self.create(title, content, timestamp=now)

    def all(self) -> list[DemoNote]:
        return list(self._items.values())

    def get(self, key: int) -> DemoNote | None:
        return self._items.get(key)

    def search(self, query: str) -> list[DemoNote]:
        q = ' '.join(query.casefold().split())
        return [note for note in self.all() if q in (note.title + ' ' + note.content).casefold()]

    def create(self, title='Новая заметка', content='', timestamp='Сейчас') -> DemoNote:
        title = normalized_title(title)
        if not title:
            raise ValueError('Заголовок не должен быть пустым')
        key = self._next_key
        self._next_key += 1
        note = DemoNote(key, title, content, timestamp)
        self._items[key] = note
        return note

    def rename(self, key: int, title: str) -> DemoNote:
        title = normalized_title(title)
        if not title:
            raise ValueError('Заголовок не должен быть пустым')
        note = self._items[key]
        note.title = title
        note.updated = 'Сейчас'
        return note

    def edit(self, key: int, content: str) -> DemoNote:
        note = self._items[key]
        note.content = content
        note.updated = 'Сейчас'
        return note

    def delete(self, key: int) -> None:
        del self._items[key]


def seed_for_state(state: str) -> DemoNotes:
    model = DemoNotes()
    if state == 'empty':
        model._items.clear()
    elif state == 'long':
        model.edit(1, ('Запись с большим количеством текста.\n' + ('Один из пунктов заметки, который нельзя обрезать при редактировании.\n' * 40)).strip())
    return model
