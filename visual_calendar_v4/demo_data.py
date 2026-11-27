"""Fixed, labeled DEMO-only calendar events; zero persistence and zero app imports."""
from dataclasses import dataclass
from datetime import date
from typing import Sequence

@dataclass(frozen=True)
class DemoEvent:
    id: str
    day: date
    time: str
    title: str
    client: str
    state: str  # active, due, complete, planned
    detail: str

DEMO_TODAY = date(2026, 11, 3)
EVENTS: tuple[DemoEvent, ...] = (
    DemoEvent("cal-01",date(2026,11,2),"09:30","Обновление 1С","МКС Групп","complete","Проверено обновление конфигурации и доступ пользователей"),
    DemoEvent("cal-02",date(2026,11,3),"10:00","Отправка ЭДО","Бизнес Технологии","active","Проверить очередь документов и результат отправки"),
    DemoEvent("cal-03",date(2026,11,3),"15:30","Проверка резервных копий","Инфраструктура","due","Сверить журнал резервного копирования"),
    DemoEvent("cal-04",date(2026,11,4),"11:00","Проверить базу","СнабИнструмент","planned","Проверить индексы и целостность базы"),
    DemoEvent("cal-05",date(2026,11,5),"13:15","Регламентные задания","Системы","due","Проверить периодичность и уведомления об ошибках"),
    DemoEvent("cal-06",date(2026,11,6),"16:20","Обновление платформы","МКС Групп","planned","Подготовить резервную копию и окно обслуживания"),
    DemoEvent("cal-07",date(2026,11,9),"09:00","Сверка обновлений","Бизнес Технологии","planned","Согласовать версии и план работ"),
    DemoEvent("cal-08",date(2026,11,12),"14:45","Диагностика сервера","Инфраструктура","due","Проверить журналы и нагрузку"),
    DemoEvent("cal-09",date(2026,11,17),"10:00","Проверка ЭДО","Бизнес Технологии","planned","Сверить статусы отправки"),
    DemoEvent("cal-10",date(2026,11,23),"12:30","Тестовое восстановление","Системы","planned","Восстановить учебную базу из резервной копии"),
    DemoEvent("cal-11",date(2026,11,27),"16:00","Закрытие задач месяца","МКС Групп","planned","Проверить открытые работы"),
    DemoEvent("cal-12",date(2026,12,2),"09:30","Обслуживание базы","СнабИнструмент","planned","Плановое техническое обслуживание"),
)

STATE_LABELS = {"active":"В работе","due":"Срок","complete":"Готово","planned":"План"}
STATE_COLORS = {"active":"#F3A163","due":"#FF807C","complete":"#61D899","planned":"#91B7E9"}

def select_events(events: Sequence[DemoEvent], *, day: date | None = None, search: str = "", state: str = "all") -> list[DemoEvent]:
    q = search.casefold().strip()
    found = []
    for item in events:
        if day is not None and item.day != day:
            continue
        if state != "all" and item.state != state:
            continue
        if q and q not in (item.title + " " + item.client + " " + item.detail).casefold():
            continue
        found.append(item)
    return sorted(found, key=lambda e:(e.day,e.time,e.id))

def month_title(day: date) -> str:
    months = ("январь","февраль","март","апрель","май","июнь","июль","август","сентябрь","октябрь","ноябрь","декабрь")
    return f"{months[day.month-1].capitalize()} {day.year}"

def long_day(day: date) -> str:
    months = ("января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря")
    weekdays = ("понедельник","вторник","среда","четверг","пятница","суббота","воскресенье")
    return f"{day.day} {months[day.month-1]}, {weekdays[day.weekday()]}"

def shift_month(day: date, delta: int) -> date:
    year = day.year + (day.month - 1 + delta)//12
    month = (day.month - 1 + delta)%12+1
    import calendar
    return date(year,month,min(day.day,calendar.monthrange(year,month)[1]))
