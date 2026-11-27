"""Immutable visual-demo settings definitions and ephemeral UI state.

No persistence or TaskTimer application imports. All values are visual demos.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

Kind = Literal['switch', 'choice', 'slider', 'info']

@dataclass(frozen=True)
class Setting:
    key: str
    title: str
    description: str
    kind: Kind
    initial: object
    choices: tuple[str, ...] = ()
    limits: tuple[int,int] = (0,100)
    unit: str = ''

@dataclass(frozen=True)
class Section:
    key: str
    name: str
    caption: str
    eyebrow: str
    intro: str
    items: tuple[Setting,...]

SECTIONS = (
    Section('appearance','Интерфейс','Тема · плотность · текст','ВНЕШНИЙ ВИД',
        'Точный визуальный баланс для компактной работы рядом с 1С.',(
        Setting('density','Плотность элементов','Расстояния между карточками и списками','choice','Компактная',('Компактная','Стандартная','Свободная')),
        Setting('ui_scale','Масштаб интерфейса','Демонстрационный масштаб элементов','slider',100,limits=(85,125),unit='%'),
        Setting('notes_size','Размер текста заметок','Настройка текста в основном редакторе','slider',14,limits=(12,18),unit=' px'),
        Setting('animations','Мягкие переходы','Анимация подсветки и переключений','switch',True),
    )),
    Section('tasks','Задачи и таймер','Время · поведение · действия','РАБОЧИЙ ПРОЦЕСС',
        'Управление рабочими сценариями без лишних действий.',(
        Setting('show_seconds','Отображать секунды','Точное время в карточке выбранной задачи','switch',True),
        Setting('confirm_finish','Подтверждать завершение','Защита от случайного завершения задачи','switch',True),
        Setting('task_sort','Порядок задач','Как упорядочиваются задачи в списке','choice','По сроку',('По сроку','По активности','По названию')),
        Setting('resume_last','Последняя выбранная задача','Открывать ранее выбранную задачу','switch',True),
    )),
    Section('notifications','Уведомления','Сроки · звуки · внимание','СИГНАЛЫ И НАПОМИНАНИЯ',
        'Уведомления должны помогать работать, а не отвлекать.',(
        Setting('toast','Всплывающие уведомления','Напоминания поверх других окон','switch',True),
        Setting('notice_early','Предупреждать заранее','Задержка до срока задачи','choice','15 минут',('5 минут','15 минут','30 минут','1 час')),
        Setting('notice_sound','Звуковое сопровождение','Проигрывать сигнал напоминания','switch',False),
        Setting('highlight_due','Выделять просроченные','Цветовое обозначение пропущенных сроков','switch',True),
    )),
    Section('data','Данные и резервирование','Копии · файлы · безопасность','СОХРАННОСТЬ',
        'Прозрачные операции с данными без скрытых действий.',(
        Setting('backup_enabled','Резервные копии','Показывать сценарий автокопирования','switch',True),
        Setting('backup_frequency','Периодичность','Интервал создания копий в будущей версии','choice','Каждый день',('Каждый день','Каждую неделю','Вручную')),
        Setting('archive_location','Каталог данных','Не подключено в визуальной демонстрации','info','Только после интеграции'),
        Setting('backup_status','Последняя копия','Демонстрационная сборка не создаёт файлов','info','Операции отключены'),
    )),
    Section('integrations','Хрона и интеграции','Помощник · подключение · права','ИНТЕГРАЦИИ',
        'Персональный ассистент и его разрешения — под твоим контролем.',(
        Setting('assistant_enabled','Панель Хроны','Показывать помощника в рабочей области','switch',True),
        Setting('assistant_context','Контекст выбранной задачи','Показывать помощнику текущую задачу','switch',True),
        Setting('confirm_ai','Подтверждать изменения','Не менять задачи без разрешения','switch',True),
        Setting('athenacore','AthenaCore','Внешнее ядро не подключено в прототипе','info','Не подключено'),
    )),
    Section('about','О приложении','Версия · информация · проект','TOMNY LABS',
        'TaskTimer объединяет задачи, заметки, таймер и инструменты рабочего дня.',(
        Setting('product','Продукт','Визуальное направление','info','TaskTimer 4.0'),
        Setting('build','Сборка','Изолированный экран для визуальной оценки','info','VISUAL FIRST'),
        Setting('storage','Хранилища','База и пользовательские настройки не используются','info','Не подключены'),
        Setting('profile','Профиль','Только локальное демонстрационное состояние','info','Без записи'),
    )),
)

SECTION_BY_KEY = {section.key:section for section in SECTIONS}
DEFAULTS = {item.key:item.initial for section in SECTIONS for item in section.items}

class DemoState:
    """Values live in RAM. Restarting the preview discards every change."""
    def __init__(self):
        self.values=dict(DEFAULTS)

    def reset(self):
        self.values=dict(DEFAULTS)

    def set_value(self,key:str,value:object):
        spec=next((item for section in SECTIONS for item in section.items if item.key==key),None)
        if spec is None:raise KeyError(key)
        if spec.kind=='info':raise ValueError('Information-only field')
        if spec.kind=='switch' and type(value) is not bool:raise ValueError('Expected bool')
        if spec.kind=='choice' and value not in spec.choices:raise ValueError('Invalid choice')
        if spec.kind=='slider' and (type(value) is not int or not (spec.limits[0]<=value<=spec.limits[1])):
            raise ValueError('Outside slider range')
        self.values[key]=value

    def changed(self):
        return sum(self.values[k]!=v for k,v in DEFAULTS.items())


def matching_sections(query:str):
    text=query.strip().casefold()
    if not text:return [s.key for s in SECTIONS]
    return [s.key for s in SECTIONS if text in (s.name+' '+s.caption+' '+s.intro+' '+
        ' '.join(i.title+' '+i.description for i in s.items)).casefold()]
