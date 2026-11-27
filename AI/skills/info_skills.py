#info_skills.py

from datetime import datetime, timedelta
from AI.core.schemas import AthenaCommand

def handler_period_summary(clean_text: str, active_tasks: list, selected_client: str) -> AthenaCommand | None:
    """Умная сводка задач: понимает 'сегодня', 'завтра' и 'на неделю'"""
    today = datetime.now().date()
    
    # Определяем период из текста запроса
    text_lower = clean_text.lower()
    if "завтра" in text_lower:
        target_date = today + timedelta(days=1)
        target_tasks = [t for t in active_tasks if hasattr(t, 'deadline') and t.deadline and t.deadline.date() == target_date]
        title = "🔥 Ваш план на завтра:"
        empty_msg = "На завтра горящих дедлайнов нет! Можно выдохнуть ☕"
        show_date = False
    elif "недел" in text_lower: # ловит "неделю", "неделе"
        end_of_week = today + timedelta(days=7)
        target_tasks = [t for t in active_tasks if hasattr(t, 'deadline') and t.deadline and today <= t.deadline.date() <= end_of_week]
        title = "📅 Ваш план на ближайшие 7 дней:"
        empty_msg = "На этой неделе пока пусто. Отличное время для планирования!"
        show_date = True
    else:
        # По умолчанию берем сегодня
        target_tasks = [t for t in active_tasks if hasattr(t, 'deadline') and t.deadline and t.deadline.date() == today]
        title = "🔥 Ваш план на сегодня:"
        empty_msg = "На сегодня горящих дедлайнов нет! Можно выдохнуть ☕"
        show_date = False
    
    if not target_tasks:
        return AthenaCommand(
            action="chat", 
            reply_text=empty_msg, 
            ui_text=f"<b style='color:#3498db'>Хрона:</b> {empty_msg}", 
            source="local"
        )
        
    # Сортируем задачи по времени
    target_tasks.sort(key=lambda x: x.deadline)
    
    lines = [f"<b>{title}</b>"]
    for t in target_tasks:
        # Если смотрим неделю, добавляем день и месяц. Иначе только часы и минуты.
        time_format = '%d.%m в %H:%M' if show_date else '%H:%M'
        time_str = t.deadline.strftime(time_format)
        client = getattr(t, 'client', 'Без клиента')
        lines.append(f"• <b>{time_str}</b> — {client}")
        
    reply_html = "<br>".join(lines)
    reply_plain = reply_html.replace("<b>", "").replace("</b>", "").replace("<br>", "\n")
    
    return AthenaCommand(
        action="chat", 
        reply_text=reply_plain, 
        ui_text=f"<span style='color:#2ecc71'>{reply_html}</span>", 
        source="local"
    )
    
def handler_task_list(clean_text: str, active_tasks: list, selected_client: str) -> AthenaCommand | None:
    """Показывает список активных задач без обращения к Gemini."""
    text_lower = clean_text.lower()

    if not any(
        phrase in text_lower
        for phrase in (
            "покажи мои задачи",
            "покажи задачи",
            "покажи активные задачи",
            "список задач",
            "список активных задач",
            "какие у меня задачи",
            "что у меня осталось",
        )
    ):
        return None

    if not active_tasks:
        reply = "Сейчас у тебя нет активных задач."
        return AthenaCommand(
            action="chat",
            reply_text=reply,
            ui_text=f"<b style='color:#2ecc71'>Хрона:</b> {reply}",
            source="local",
        )

    sorted_tasks = sorted(
        active_tasks,
        key=lambda task: getattr(task, "deadline", None) or datetime.max,
    )

    lines = ["<b>Твои активные задачи:</b>"]

    for task in sorted_tasks[:20]:
        deadline = getattr(task, "deadline", None)
        client = getattr(task, "client", "Без клиента")
        task_name = getattr(task, "task", "Без названия")

        if deadline:
            time_str = deadline.strftime("%d.%m в %H:%M")
        else:
            time_str = "без дедлайна"

        lines.append(f"• <b>{time_str}</b> — {client} — {task_name}")

    if len(sorted_tasks) > 20:
        lines.append(f"<i>Показаны первые 20 из {len(sorted_tasks)} задач.</i>")

    reply_html = "<br>".join(lines)
    reply_plain = (
        reply_html
        .replace("<b>", "")
        .replace("</b>", "")
        .replace("<i>", "")
        .replace("</i>", "")
        .replace("<br>", "\n")
    )

    return AthenaCommand(
        action="chat",
        reply_text=reply_plain,
        ui_text=f"<b style='color:#2ecc71'>Хрона:</b><br>{reply_html}",
        source="local",
    )

def handler_help_info(clean_text: str, active_tasks: list, selected_client: str) -> AthenaCommand | None:
    """Выводит шпаргалку по командам"""
    reply = (
        "<b>Я — Хрона, ваш ИИ-ассистент. Вот что я умею понимать из текста:</b><br><br>"
        "• <i>«Создай задачу [Имя] на завтра в 15:00»</i> — создам новый контракт.<br>"
        "• <i>«Перенеси [Имя] на 2 часа»</i> — сдвину дедлайн.<br>"
        "• <i>«Что на сегодня/завтра/неделю?»</i> — покажу сводку дел.<br>"
        "• <i>«Начни работу по [Имя]»</i> — запущу таймер.<br>"
        "• <i>«Удали все задачи»</i> — очищу список."
    )
    return AthenaCommand(
        action="chat", 
        reply_text="Вывела справку по командам.", 
        ui_text=reply, 
        source="local"
    )

# ==========================================
# ЭКСПОРТ НАВЫКОВ
# ==========================================
SKILLS = {
    "period_summary": {
        "keywords": [
            ["что", "сегодня"], ["план", "сегодня"], ["задачи", "сегодня"],
            ["что", "завтра"], ["план", "завтра"], ["задачи", "завтра"],
            ["что", "неделю"], ["план", "неделю"], ["задачи", "неделю"]
        ],
        "handler": handler_period_summary
    },
    "task_list": {
        "keywords": [
            ["покажи", "мои", "задачи"],
            ["покажи", "задачи"],
            ["покажи", "активные", "задачи"],
            ["список", "задач"],
            ["список", "активных", "задач"],
            ["какие", "у", "меня", "задачи"],
            ["что", "у", "меня", "осталось"]
        ],
        "handler": handler_task_list
    },
    "help_command": {
        "keywords": [
            ["что", "умеешь"], 
            ["список", "команд"], 
            ["помощь"], 
            ["как", "работать"]
        ],
        "handler": handler_help_info
    }
}