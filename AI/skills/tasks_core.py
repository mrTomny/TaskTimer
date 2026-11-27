#tasks_core.py

import re
from datetime import datetime, timedelta
from AI.core.schemas import AthenaCommand, CommandData

def handle_mass_reschedule(
    text_lower: str,
    active_tasks: list,
    selected_client: str = None
) -> AthenaCommand:
    """Массовый перенос только горящих задач."""

    current_time = datetime.now()

    if "послезавтра" in text_lower:
        target_date = current_time + timedelta(days=2)
        target_str = "послезавтра"
    else:
        target_date = current_time + timedelta(days=1)
        target_str = "завтра"

    target_dt = target_date.replace(
        hour=9,
        minute=0,
        second=0,
        microsecond=0
    )

    # =========================================================
    # ОПРЕДЕЛЯЕМ ГОРЯЩИЕ ЗАДАЧИ
    # =========================================================
    # Переносим:
    #   1. просроченные задачи;
    #   2. задачи с дедлайном сегодня.
    #
    # Не переносим:
    #   - задачи на завтра;
    #   - задачи на более поздние даты;
    #   - задачи без дедлайна.
    # =========================================================

    today = current_time.date()

    hot_task_ids = []

    for task in active_tasks:
        deadline = getattr(task, "deadline", None)
        status = str(getattr(task, "status", "") or "")

        # Явно просроченная задача считается горящей.
        if status == "Время вышло":
            task_id = str(getattr(task, "id", "")).strip()

            if task_id:
                hot_task_ids.append(task_id)

            continue

        if not deadline:
            continue

        # Приводим deadline к datetime без timezone.
        if isinstance(deadline, datetime):
            deadline_dt = deadline.replace(tzinfo=None)
        else:
            try:
                deadline_dt = datetime.fromisoformat(
                    str(deadline).replace("Z", "")
                ).replace(tzinfo=None)
            except Exception:
                continue

        # Всё, что относится к сегодняшнему дню, переносим.
        if deadline_dt.date() <= today:
            task_id = str(getattr(task, "id", "")).strip()

            if task_id:
                hot_task_ids.append(task_id)

    # Убираем возможные дубли ID.
    hot_task_ids = list(dict.fromkeys(hot_task_ids))

    # =========================================================
    # НИ ОДНОЙ ГОРЯЩЕЙ ЗАДАЧИ
    # =========================================================
    if not hot_task_ids:
        return AthenaCommand(
            action="chat",
            reply_text="Горящих задач на сегодня нет.",
            ui_text=(
                "<b style='color:#f1c40f'>"
                "Хрона:</b> Горящих задач на сегодня нет."
            ),
            source="skill_mass_reschedule"
        )

    return AthenaCommand(
        action="reschedule",
        reply_text=(
            f"Перенесла {len(hot_task_ids)} горящих задач "
            f"на {target_str}."
        ),
        ui_text=(
            "<b style='color:#2ecc71'>Хрона:</b> "
            f"[МАССОВЫЙ ПЕРЕНОС] "
            f"{len(hot_task_ids)} горящих задач "
            f"перенесены на {target_str}."
        ),
        targets=[],
        target_ids=hot_task_ids,
        data=CommandData(
            date=target_dt.isoformat(),
            note=(
                "распредели по времени"
                if "распредел" in text_lower
                else ""
            )
        ),
        source="skill_mass_reschedule"
    )

def handle_local_create(clean_text: str, active_tasks: list, selected_client: str = None) -> AthenaCommand | None:
    """Мгновенное создание задачи по простому шаблону без интернета."""
    text = clean_text.strip().lower()

    match = re.fullmatch(r"(?:создай|добавь)(?:\s+(?:задачу|контракт))?\s+(.+)", text)
    if not match:
        return None

    rest = match.group(1).strip().strip('\'"«»„“”').strip()
    if not rest:
        return None

    if rest in ["отчет", "заметку", "напоминание"]:
        return None

    target_date = datetime.now()
    hour = None
    minute = None

    # ---------------------------------------------------------
    # ИЩЕМ ВРЕМЯ В КОНЦЕ ФРАЗЫ
    # Поддерживаем:
    #   12:00
    #   12.30
    #   12-30
    #   12 00
    #   1330
    #   730
    # ---------------------------------------------------------

    time_match = re.search(r"(?<!\d)(\d{1,2})[:.\-](\d{2})\s*$", rest)
    if time_match:
        hour = int(time_match.group(1))
        minute = int(time_match.group(2))
        rest = rest[:time_match.start()].strip()
    else:
        time_match = re.search(r"(?<!\d)(\d{1,2})\s+(\d{2})\s*$", rest)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            rest = rest[:time_match.start()].strip()
        else:
            time_match = re.search(r"(?<!\d)(\d{3,4})\s*$", rest)
            if time_match:
                compact = time_match.group(1)
                hour = int(compact[:-2])
                minute = int(compact[-2:])
                rest = rest[:time_match.start()].strip()

    # Убираем служебное "на" / "в" непосредственно перед временем.
    rest = re.sub(r"\s+(?:на|в)\s*$", "", rest, flags=re.IGNORECASE).strip()

    # ---------------------------------------------------------
    # ИЩЕМ ДАТУ
    # Поддерживаем:
    #   завтра
    #   на завтра
    #   завтра в 1330
    #   на завтра в 1330
    #   послезавтра
    #   на послезавтра
    # ---------------------------------------------------------

    date_match = re.search(
        r"\s+(?:(?:на)\s+)?(?P<day>послезавтра|завтра)(?:\s+в)?$",
        rest,
        re.IGNORECASE
    )

    if date_match:
        day = date_match.group("day").lower()

        if day == "послезавтра":
            target_date += timedelta(days=2)
        else:
            target_date += timedelta(days=1)

        rest = rest[:date_match.start()].strip()

    # ---------------------------------------------------------
    # ПРОВЕРЯЕМ, ЧТО ОСТАЛОСЬ ИМЯ КЛИЕНТА
    # ---------------------------------------------------------

    rest = rest.strip().strip('\'"«»„“”').strip()

    if not rest:
        return None

    # ---------------------------------------------------------
    # ВРЕМЯ ПО УМОЛЧАНИЮ
    # ---------------------------------------------------------

    if hour is None or minute is None:
        hour = 10
        minute = 0

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None

    target_date = target_date.replace(
        hour=hour,
        minute=minute,
        second=0,
        microsecond=0
    )

    # ---------------------------------------------------------
    # ИМЯ КЛИЕНТА
    # ---------------------------------------------------------

    client_name = rest.title()

    return AthenaCommand(
        action="create",
        reply_text=f"Создала контракт «{client_name}».",
        ui_text=f"<b style='color:#2ecc71'>Хрона:</b> ⚡ Мгновенно создала задачу «{client_name}» на {target_date.strftime('%d.%m в %H:%M')}.",
        data=CommandData(
            client_name=client_name,
            task_text="Создано быстрой командой Хроны",
            date=target_date.isoformat()
        ),
        source="local_skill"
    )

# ==========================================
# ОПИСАНИЕ НАВЫКОВ МОДУЛЯ
# ==========================================
SKILLS = {
    "mass_reschedule": {
        "keywords": [
            ["все", "перенес"], 
            ["все", "отлож"], 
            ["все", "сдвин"],
            ["все", "на послезавтра"],
            ["все", "на завтра"]
        ], 
        "handler": handle_mass_reschedule
    },
    "local_create": {
        "keywords": [
            ["создай"], 
            ["добавь"]
        ],
        "handler": handle_local_create
    }
}