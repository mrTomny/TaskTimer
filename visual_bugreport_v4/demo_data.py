"""Entirely fictitious preview values; no system inspection or external requests."""
from dataclasses import dataclass


@dataclass(frozen=True)
class DemoSystemInfo:
    app_version: str
    platform: str
    architecture: str


SYSTEM = DemoSystemInfo(
    app_version='TaskTimer 4.0 · VISUAL DEMO',
    platform='Windows 11 · ДЕМО',
    architecture='x64 · ДЕМО',
)

EXAMPLE = (
    'После выбора задачи я открыл окно переноса, изменил дату и нажал «Сохранить».\n'
    'Ожидаемый результат: новое время отображается в карточке задачи.\n'
    'Фактический результат: задача остаётся с прежней датой.\n'
    'Повторяется при повторном открытии окна (пример для оформления).'
)


def format_issue(description: str, system: DemoSystemInfo = SYSTEM) -> str:
    """Generate a local text preview only. No clipboard, browser, or network."""
    text = description.strip() or 'Без описания'
    return (
        '**Описание проблемы:**\n' + text + '\n\n'
        '**Системная информация:**\n```text\n'
        f'Версия TaskTimer: {system.app_version}\n'
        f'Система: {system.platform}\n'
        f'Архитектура: {system.architecture}\n'
        '```'
    )
