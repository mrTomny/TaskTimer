#engine.py

import os
import json
import re
from datetime import datetime, timedelta

from AI.network.transport import patch_dns_if_needed
from AI.core.schemas import AthenaCommand, CommandData
from AI.brain import LocalBrain
from AI.core.local_classifier import LocalActionClassifier, LocalQwenResponder
from AI.skills import skill_registry

def is_direct_today_request(text: str) -> bool:
    """Only unambiguous read-only summaries bypass model-based routing."""
    normalized = re.sub(r"[?.!…]+$", "", text.strip().lower()).strip()
    return re.fullmatch(
        r"(?:покажи(?: мне| мои)? задачи на сегодня|"
        r"задачи на сегодня|что (?:у меня )?на сегодня|"
        r"план на сегодня|мой план на сегодня)",
        normalized,
    ) is not None


def get_api_key():
    from tabs.utils import get_app_dir
    settings_path = os.path.join(get_app_dir(), 'set.json')
    
    if os.path.exists(settings_path):
        try:
            with open(settings_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get("GEMINI_API_KEY", "")
        except Exception:
            return ""
    else:
        # Создаем шаблон, если файла нет
        try:
            with open(settings_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "GEMINI_API_KEY": "ВСТАВЬТЕ_ВАШ_КЛЮЧ_СЮДА",
                    "_comment": "Получите ключ на https://aistudio.google.com/"
                }, f, indent=4, ensure_ascii=False)
        except: pass
        return ""

def get_app_time():
    """Высчитывает точное время программы на основе настроек часового пояса (tz_offset)"""
    from tabs.utils import get_app_dir
    settings_path = os.path.join(get_app_dir(), 'set.json')
    tz_offset = 3  # По умолчанию +3 (Москва)
    
    if os.path.exists(settings_path):
        try:
            with open(settings_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                tz_offset = data.get("tz_offset", 3)
        except Exception:
            pass
            
    # Берем чистое мировое время (UTC) и прибавляем часы из настроек программы
    return datetime.utcnow() + timedelta(hours=tz_offset)
    

class AthenaCore:
    def __init__(self):
        self.dialog_history = []
        self.api_key = get_api_key()
        self.brain = LocalBrain()  # Оставляем для обратной совместимости и обучения.
        # Основной классификатор команд теперь Qwen через local_classifier.py.
        # Llama-server запускается лениво при первом реальном запросе.
        self.local_classifier = LocalActionClassifier()
        self.local_responder = LocalQwenResponder()
        
        # Ожидающее уточнение от пользователя.
        # Например: "у БЕБИ+ несколько задач — какую перенести?"
        self.pending_clarification = None
        self.last_executed_command = None
    
    def _filter_relevant_tasks(self, user_text: str, active_tasks: list) -> list:
        """Отбирает только релевантные задачи для контекста нейросети, экономя токены."""
        if not active_tasks:
            return []

        # Если запрос общий, отдаем топ-10 ближайших по дедлайну
        general_keywords = ["что", "какие", "список", "все", "сегодня", "завтра", "расскажи"]
        text_lower = user_text.lower()
        if any(w in text_lower for w in general_keywords):
            sorted_tasks = sorted(active_tasks, key=lambda x: getattr(x, 'deadline').replace(tzinfo=None) if hasattr(x, 'deadline') and getattr(x, 'deadline') else datetime.max)
            return sorted_tasks[:10]

        # Иначе делаем скоринг (поиск пересечений по словам) - ИЩЕМ ОТ 2 СИМВОЛОВ
        query_words = set(re.findall(r'\b\w{2,}\b', text_lower))
        
        scored_tasks = []
        for t in active_tasks:
            score = 0
            client_lower = str(getattr(t, 'client', '')).lower()
            desc_lower = str(getattr(t, 'task', '')).lower()
            
            # Точное совпадение имени клиента (самый высокий приоритет) - ОТ 2 СИМВОЛОВ
            if len(client_lower) >= 2 and client_lower in text_lower:
                score += 50
                
            # Пересечение по словам (клиент + суть задачи)
            task_words = set(re.findall(r'\b\w{2,}\b', client_lower + " " + desc_lower))
            overlap = query_words.intersection(task_words)
            score += len(overlap) * 5
            
            scored_tasks.append((score, t))
            
        # Сортируем по убыванию релевантности и берем топ-5
        scored_tasks.sort(key=lambda x: x[0], reverse=True)
        return [t for score, t in scored_tasks[:5]]

    def _load_system_prompt(self):
        # Получаем точное время в момент вызова
        now = get_app_time().strftime("%Y-%m-%d %H:%M")
        
        return f"""
Ты — Хрона, умный агент для управления делами в TaskTimer.
Твоя цель — понять намерение, проанализировать задачи и ответить строго в формате JSON (без Markdown).

🕰 ВАЖНО: ТЕКУЩЕЕ ВРЕМЯ ПОЛЬЗОВАТЕЛЯ — {now}.
Всегда используй это время как точку отсчета для слов "сегодня", "завтра", "через час", "сейчас" и для генерации поля "date".

Доступные действия (параметр "action"):

1. "chat" — обычное общение, вопрос или ответ без изменения данных.

2. "create" — создание новой задачи.
   Обязательно укажи:
   - client
   - task_text
   - date, если указано время начала.

3. "reschedule" — перенос существующей задачи.
   Для конкретной задачи обязательно используй её точный ID в "target_ids".

4. "add_note" — добавление заметки к СУЩЕСТВУЮЩЕЙ задаче.
   НИКОГДА не используй action="create" для добавления заметки.
   Для конкретной задачи обязательно используй её точный ID в "target_ids".
   Текст заметки укажи в поле "note".
   
5. "add_subtask" — добавление пункта в чек-лист существующей задачи.
   Для конкретной задачи обязательно используй её точный ID в "target_ids".
   Текст нового пункта укажи в поле "task_text".

6. "merge" — объединение дублей.

7. "delete" — удаление задачи.
   Для конкретной задачи обязательно используй её точный ID в "target_ids".

8. "start" — взять существующую задачу в работу.
   Обязательно используй точный ID задачи из списка "Текущие задачи"
   в массиве "target_ids".

9. "success" — успешно завершить текущий этап задачи.
   Обязательно используй точный ID задачи в "target_ids".

10. "archive" — окончательно закрыть задачу и отправить её в архив.
   Обязательно используй точный ID задачи в "target_ids".

11. "screenshot" — сделать скриншот существующей задачи.
    Обязательно используй точный ID задачи в "target_ids".

Правила выбора задачи:

- Никогда не придумывай task_id.
- task_id можно брать только из списка "Текущие задачи".
- Если пользователь называет клиента сокращенно,
  сопоставь его с клиентом из списка задач.
- Если у клиента одна подходящая задача — используй её ID.
- Если найдено несколько подходящих задач и нельзя однозначно определить нужную,
  не выполняй действие автоматически. Верни action="chat" и попроси уточнить.
- Для действий start, success, archive, screenshot всегда предпочитай target_ids.
- Поле clients можно использовать как дополнительную информацию,
  но оно не является надежным идентификатором задачи.

Формат JSON (обрати внимание на двойные скобки для f-строки):
{{
  "action": "chat",
  "target_ids": ["точный-id-задачи"],
  "client": "Имя клиента",
  "clients": ["Клиент 1", "Клиент 2"],
  "task_text": "Описание задачи",
  "date": "YYYY-MM-DDTHH:MM:SS",
  "note": "Текст заметки...",
  "reply": "Естественный ответ пользователю"
}}
"""

    def _try_local_reschedule(self, clean_text: str, active_tasks: list, selected_task_id: str | None = None,) -> AthenaCommand | None:
        #"""Полностью локальный перенос существующей задачи."""

        # Явное создание новой задачи не должно попадать сюда.
        if any(
            phrase in clean_text
            for phrase in (
                "создай",
                "создать",
                "добавь задачу",
                "добавить задачу",
                "новая задача",
            )
        ):
            return None

        explicit_reschedule = (
            "перенеси" in clean_text
            or "перенести" in clean_text
            or "отложи" in clean_text
            or "отложить" in clean_text
            or "сдвинь" in clean_text
            or "сдвинуть" in clean_text
        )

        # ---------------------------------------------------------
        # 1. ИЩЕМ ЗАДАЧИ
        # ---------------------------------------------------------

        candidate_tasks = []

        selected_reference = any(
            phrase in clean_text
            for phrase in (
                "её",
                "ее",
                "эту",
                "этой",
                "данную",
                "выбранную",
                "выбранной",
            )
        )

        if selected_reference and selected_task_id:
            selected_task = next(
                (
                    task
                    for task in active_tasks
                    if str(getattr(task, "id", "")).strip()
                    == str(selected_task_id).strip()
                ),
                None,
            )

            if selected_task:
                candidate_tasks.append(selected_task)

        if not candidate_tasks:
            for task in active_tasks:
                status = str(getattr(task, "status", "")).strip()

                if status in (
                    "Завершено",
                    "Выполнено",
                    "Архив",
                ):
                    continue

                client_name = str(getattr(task, "client", "")).strip()

                if client_name and self._client_mentions_text(client_name, clean_text):
                    candidate_tasks.append(task)

        # Убираем дубли по ID.
        unique_tasks = []
        seen_ids = set()

        for task in candidate_tasks:
            task_id = str(getattr(task, "id", "")).strip()

            if task_id and task_id not in seen_ids:
                seen_ids.add(task_id)
                unique_tasks.append(task)

        candidate_tasks = unique_tasks

        if not candidate_tasks:
            return None

        # ---------------------------------------------------------
        # 2. ОПРЕДЕЛЯЕМ ДАТУ И ВРЕМЯ
        # ---------------------------------------------------------

        current_time = get_app_time()
        requested_date = None

        # "через 30 минут"
        # "через 2 часа"
        rel_match = re.search(
            r"через\s+(\d+)\s*"
            r"(мин(?:ут(?:у|ы)?)?|м|"
            r"ч(?:ас(?:а|ов)?)?)",
            clean_text,
        )

        if rel_match:
            value = int(rel_match.group(1))
            unit = rel_match.group(2)

            if unit.startswith(("м", "мин")):
                requested_date = current_time + timedelta(minutes=value)
            else:
                requested_date = current_time + timedelta(hours=value)

        # "через час"
        if (
            requested_date is None
            and re.search(r"\bчерез\s+час\b", clean_text)
        ):
            requested_date = current_time + timedelta(hours=1)

        # ---------------------------------------------------------
        # Абсолютное время:
        # 16:30
        # 16.30
        # 16-30
        # 16 30
        # 1630
        # 930
        # ---------------------------------------------------------

        if requested_date is None:
            time_match = re.search(
                r"(?<!\d)(\d{1,2})[:.\-](\d{2})(?!\d)",
                clean_text,
            )

            if not time_match:
                time_match = re.search(
                    r"(?<!\d)(\d{1,2})\s+(\d{2})(?!\d)",
                    clean_text,
                )

            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2))
            else:
                compact_match = re.search(
                    r"(?<!\d)(\d{3,4})(?!\d)",
                    clean_text,
                )

                if compact_match:
                    compact = compact_match.group(1)
                    hour = int(compact[:-2])
                    minute = int(compact[-2:])
                else:
                    hour = None
                    minute = None

            if hour is not None and minute is not None:
                if not (0 <= hour <= 23 and 0 <= minute <= 59):
                    return None

                requested_date = current_time.replace(
                    hour=hour,
                    minute=minute,
                    second=0,
                    microsecond=0,
                )

                if "послезавтра" in clean_text:
                    requested_date += timedelta(days=2)
                elif "завтра" in clean_text:
                    requested_date += timedelta(days=1)
        
            # Только дата: «перенеси ... на завтра/послезавтра».
            # Сохраняем исходное время задачи.
            if (
                requested_date is None
                and len(candidate_tasks) == 1
                and (
                    "завтра" in clean_text
                    or "послезавтра" in clean_text
                )
            ):
                task_deadline = getattr(candidate_tasks[0], "deadline", None)

                if isinstance(task_deadline, datetime):
                    base_time = task_deadline
                else:
                    try:
                        base_time = datetime.fromisoformat(
                            str(task_deadline).replace("Z", "")
                        )
                    except (TypeError, ValueError):
                        base_time = current_time

                task_deadline = getattr(candidate_tasks[0], "deadline", None)

                if isinstance(task_deadline, datetime):
                    task_hour = task_deadline.hour
                    task_minute = task_deadline.minute
                else:
                    task_hour = current_time.hour
                    task_minute = current_time.minute

                days_ahead = 2 if "послезавтра" in clean_text else 1

                requested_date = (current_time + timedelta(days=days_ahead)).replace(
                    hour=task_hour,
                    minute=task_minute,
                    second=0,
                    microsecond=0,
                )

        # Если времени нет — это не перенос.
        if requested_date is None:
            return None

        # Если перед нами не явный "перенеси", разрешаем только
        # короткую естественную форму:
        # "Триал ТСЖ на 16.00"
        # "Триал ТСЖ в 16:00"
        if not explicit_reschedule:
            if not re.search(
                r"\b(?:на|в)\s+\d{1,2}(?:[:.\-]\d{2}|\s+\d{2}|\d{3,4})\b",
                clean_text,
            ):
                return None

        display_time = requested_date.strftime(
            "%d.%m.%Y %H:%M"
        )

        # ---------------------------------------------------------
        # 3. ОДНА ЗАДАЧА
        # ---------------------------------------------------------

        if len(candidate_tasks) == 1:
            task = candidate_tasks[0]

            return AthenaCommand(
                action="reschedule",
                reply_text=(
                    f"Переношу задачу "
                    f"«{task.client} — {task.task}» "
                    f"на {display_time}."
                ),
                ui_text=(
                    "<b style='color:#2ecc71'>"
                    "Хрона:</b> "
                    f"Переношу «{task.client} — "
                    f"{task.task}» "
                    f"на {display_time}."
                ),
                targets=[task.client],
                target_ids=[str(task.id)],
                data=CommandData(
                    date=requested_date.isoformat()
                ),
                source="local_reschedule",
            )

        # ---------------------------------------------------------
        # 4. НЕСКОЛЬКО ЗАДАЧ — УТОЧНЕНИЕ
        # ---------------------------------------------------------

        candidate_ids = [
            str(task.id)
            for task in candidate_tasks
            if getattr(task, "id", None)
        ]

        client_display = str(
            getattr(candidate_tasks[0], "client", "клиента")
        )

        task_names = []

        for index, task in enumerate(candidate_tasks, start=1):
            task_name = str(
                getattr(task, "task", "Без названия")
            ).strip()

            deadline = str(
                getattr(task, "deadline", "")
            ).strip()

            status = str(
                getattr(task, "status", "")
            ).strip()

            line = f"{index}. {task_name}"

            if deadline:
                line += f" — срок: {deadline}"

            if status:
                line += f" — статус: {status}"

            task_names.append(line)

        self.pending_clarification = {
            "type": "reschedule",
            "client_name": client_display,
            "candidate_ids": candidate_ids,
            "date": requested_date.isoformat(),
            "display_time": display_time,
        }

        options_text = "\n".join(task_names)

        return AthenaCommand(
            action="chat",
            reply_text=(
                f'У клиента "{client_display}" '
                f"найдено несколько задач: "
                f"{', '.join(task_names)}. "
                f"Какую именно задачу нужно "
                f"перенести на {display_time}?"
            ),
            ui_text=(
                "<b style='color:#f1c40f'>"
                f"Хрона:</b> У клиента "
                f"«{client_display}» несколько задач:<br>"
                f"{options_text.replace(chr(10), '<br>')}<br>"
                f"Какую именно перенести на {display_time}?"
            ),
            source="local_reschedule",
        )

    @staticmethod
    def _extract_quoted_text(text: str) -> str | None:
        """Извлекает содержимое последних кавычек."""
        patterns = (r"«([^»]+)»", r"“([^”]+)”", r'"([^"]+)"', r"'([^']+)'",)

        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                value = matches[-1].strip()
                if value:
                    return value

        return None
        
    
        
    @staticmethod
    def _normalize_client_text(text: str) -> str:
        text = str(text or "").lower().replace("ё", "е")
        text = re.sub(r"[^0-9a-zа-я]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _client_aliases(cls, client_name: str) -> set[str]:
        normalized = cls._normalize_client_text(client_name)
        if not normalized:
            return set()

        legal_forms = {
            "ооо", "ао", "зао", "оао",
            "пао", "ип", "нко", "муп", "гуп",
        }

        tokens = [
            token
            for token in normalized.split()
            if token not in legal_forms
        ]

        if not tokens:
            return set()

        aliases = {" ".join(tokens)}

        if len(tokens) >= 2:
            aliases.add(
                "".join(token[0] for token in tokens)
            )

        if len(tokens) >= 3:
            for split_index in range(1, len(tokens) - 1):
                head = "".join(
                    token[0]
                    for token in tokens[:split_index + 1]
                )
                tail = " ".join(tokens[split_index + 1:])
                aliases.add(f"{head} {tail}")

        return {
            alias.strip()
            for alias in aliases
            if len(alias.strip()) >= 3
        }

    @classmethod
    def _client_mentions_text(cls, client_name: str, text: str) -> bool:
        normalized_text = cls._normalize_client_text(text)

        if not normalized_text:
            return False

        for alias in cls._client_aliases(client_name):
            pattern = rf"(?<!\w){re.escape(alias)}(?!\w)"

            if re.search(pattern, normalized_text):
                return True

        return False

    def _find_local_mutation_task(self, clean_text: str, active_tasks: list, selected_task_id: str | None,):
        """
        Определяет одну конкретную задачу для локальной мутации.

        Приоритет:
        1. Явно указанный клиент + его задача.
        2. Явно указанная задача.
        3. Выбранная пользователем задача.
        4. Если выбор неоднозначен — None.
        """

        active_candidates = [
            task
            for task in active_tasks
            if getattr(task, "status", "") not in (
                "Завершено",
                "Выполнено",
                "Архив",
            )
        ]

        if not active_candidates:
            return None
            
                # ---------------------------------------------------------
        # 0. Контекстная ссылка на выбранную задачу
        # ---------------------------------------------------------
        # Если пользователь явно говорит «эту/данную/выбранную задачу»,
        # используем задачу из глобального контекста.
        # Нельзя в таком случае сначала искать совпадения по тексту,
        # иначе содержимое команды может случайно совпасть с другой задачей.
        contextual_reference = any(
            phrase in clean_text
            for phrase in (
                "эту задачу",
                "этом задаче",
                "этой задаче",
                "данную задачу",
                "данной задаче",
                "выбранную задачу",
                "выбранной задаче",
            )
        )

        if contextual_reference and selected_task_id:
            selected_task = next(
                (
                    task
                    for task in active_candidates
                    if str(getattr(task, "id", "")).strip()
                    == str(selected_task_id).strip()
                ),
                None,
            )

            if selected_task:
                return selected_task

        # Убираем содержимое кавычек:
        # внутри заметки/пункта может случайно встретиться имя клиента
        # или название другой задачи.
        target_text = re.sub(r"«[^»]*»|“[^”]*”|\"[^\"]*\"|'[^']*'", "", clean_text,).strip()
        
        print(
            f"[Athena][TARGET DEBUG] "
            f"text={clean_text!r} | "
            f"target_text={target_text!r} | "
            f"selected_task_id={selected_task_id!r}"
        )

        # ---------------------------------------------------------
        # 1. Ищем явно указанный клиент
        # ---------------------------------------------------------
        client_tasks = []

        for task in active_candidates:
            client_name = str(getattr(task, "client", "")).strip()

            if client_name and self._client_mentions_text(client_name, target_text):
                client_tasks.append(task)

        # Убираем дубли по ID.
        unique_client_tasks = []
        seen_ids = set()

        for task in client_tasks:
            task_id = str(getattr(task, "id", "")).strip()

            if task_id and task_id not in seen_ids:
                seen_ids.add(task_id)
                unique_client_tasks.append(task)

        client_tasks = unique_client_tasks

        if client_tasks:
            # Если выбрана конкретная задача этого клиента —
            # используем именно её.
            if selected_task_id:
                selected_task = next(
                    (
                        task
                        for task in client_tasks
                        if str(getattr(task, "id", ""))
                        == str(selected_task_id)
                    ),
                    None,
                )

                if selected_task:
                    return selected_task

            # Ищем явно названную задачу среди задач клиента.
            named_tasks = []

            for task in client_tasks:
                task_name = str(
                    getattr(task, "task", "")
                ).strip().lower()

                if (task_name and len(task_name) >= 4 and task_name in target_text):
                    named_tasks.append(task)

            if len(named_tasks) == 1:
                return named_tasks[0]

            # Единственная задача клиента.
            if len(client_tasks) == 1:
                return client_tasks[0]

            # Несколько задач и однозначно выбрать нельзя.
            return None

        # ---------------------------------------------------------
        # 2. Ищем явно названную задачу без клиента
        # ---------------------------------------------------------
        named_tasks = []

        for task in active_candidates:
            task_name = str(getattr(task, "task", "")).strip().lower()

            if (task_name and len(task_name) >= 4 and task_name in target_text):
                named_tasks.append(task)

        if len(named_tasks) == 1:
            return named_tasks[0]

        # ---------------------------------------------------------
        # 3. Используем глобально выбранную задачу
        # ---------------------------------------------------------
        if selected_task_id:
            selected_task = next(
                (
                    task
                    for task in active_candidates
                    if str(getattr(task, "id", ""))
                    == str(selected_task_id)
                ),
                None,
            )

            if selected_task:
                return selected_task

        return None

    def _try_local_add_note(self, user_text: str, clean_text: str, active_tasks: list, selected_task_id: str | None,) -> AthenaCommand | None:
        """Локально формирует команду add_note."""

        note_request = any(
            word in clean_text
            for word in (
                "заметк",
                "запиши",
                "записать",
                "добавь запись",
                "комментар",
            )
        )

        if not note_request:
            return None

        target_task = self._find_local_mutation_task(clean_text, active_tasks, selected_task_id,)

        if not target_task:
            return None

        # Основной вариант — текст в кавычках.
        note_text = self._extract_quoted_text(user_text)

        # Поддерживаем и вариант без кавычек:
        # "добавь заметку проверить резервную копию"
        if not note_text:
            match = re.search(
                r"(?:заметк\w*|запиши|записать|добавь запись)"
                r"\s*[:\-–]?\s*(.+)$",
                user_text,
                re.IGNORECASE,
            )

            if match:
                note_text = match.group(1).strip()

        if not note_text:
            return None

        # Удаляем служебную часть из некавычного варианта.
        client_name = str(getattr(target_task, "client", "")).strip()

        cleanup_patterns = (rf"^(?:к|для)\s+{re.escape(client_name)}\s*[:\-–]?\s*", r"^в\s+эту\s+задачу\s*[:\-–]?\s*", r"^в\s+данную\s+задачу\s*[:\-–]?\s*",)

        for pattern in cleanup_patterns:
            note_text = re.sub(
                pattern,
                "",
                note_text,
                flags=re.IGNORECASE,
            ).strip()

        if not note_text:
            return None

        reply = (f'Добавляю заметку в задачу ' f'«{target_task.client} — {target_task.task}».')

        return AthenaCommand(action="add_note", reply_text=reply, ui_text=(f"<b style='color:#2ecc71'>Хрона:</b> " f"{reply}"),
            targets=[str(target_task.client)],
            target_ids=[str(target_task.id)],
            data=CommandData(client_name=str(target_task.client), note=note_text,),
            source="local_note",
        )

    def _try_local_mass_add_subtask(
        self,
        user_text: str,
        clean_text: str,
        active_tasks: list,
    ) -> AthenaCommand | None:
        """Массово добавляет один пункт во все активные задачи."""

        mass_request = re.search(
            r"\bво\s+все(?:\s+активные)?\s+задач[аи]?\b",
            clean_text,
            re.IGNORECASE,
        )

        if not mass_request:
            return None

        if not any(
            phrase in clean_text
            for phrase in (
                "добавь",
                "добавить",
            )
        ):
            return None

        subtask_text = self._extract_quoted_text(user_text)

        if not subtask_text:
            match = re.search(
                r"(?:пункт|подзадач\w*)"
                r"\s*[:\-–]?\s*(.+)$",
                user_text,
                re.IGNORECASE,
            )

            if match:
                subtask_text = match.group(1).strip()

        if not subtask_text:
            return AthenaCommand(
                action="chat",
                reply_text=(
                    "Не указано, какой пункт нужно добавить "
                    "в активные задачи."
                ),
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    "Не указано, какой пункт нужно добавить "
                    "в активные задачи."
                ),
                source="local_mass_subtask",
            )

        target_ids = []

        for task in active_tasks:
            status = str(
                getattr(task, "status", "")
            ).strip()

            if status in (
                "Завершено",
                "Выполнено",
                "Архив",
            ):
                continue

            task_id = str(
                getattr(task, "id", "")
            ).strip()

            if task_id:
                target_ids.append(task_id)

        target_ids = list(dict.fromkeys(target_ids))

        if not target_ids:
            return AthenaCommand(
                action="chat",
                reply_text="Нет активных задач для добавления пункта.",
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    "Нет активных задач для добавления пункта."
                ),
                source="local_mass_subtask",
            )

        reply = (
            f"Добавляю пункт «{subtask_text}» "
            f"во все активные задачи."
        )

        return AthenaCommand(
            action="add_subtask",
            reply_text=reply,
            ui_text=(
                "<b style='color:#2ecc71'>Хрона:</b> "
                f"{reply}"
            ),
            targets=["все"],
            target_ids=target_ids,
            data=CommandData(
                task_text=subtask_text,
            ),
            source="local_mass_subtask",
        )

    def _try_local_add_subtask(self, user_text: str, clean_text: str, active_tasks: list, selected_task_id: str | None,) -> AthenaCommand | None:
        """Локально формирует команду add_subtask."""

        subtask_request = ("добавь в задачу" in clean_text or "добавь в эту задачу" in clean_text or "добавь в данную задачу" in clean_text or "добавь в выбранную задачу" in clean_text or "добавь в чек-лист" in clean_text or "добавь подзадачу" in clean_text or "добавь пункт" in clean_text)

        if not subtask_request:
            return None

        target_task = self._find_local_mutation_task(clean_text, active_tasks, selected_task_id,)

        if not target_task:
            return None

        # Основной вариант — текст в кавычках.
        subtask_text = self._extract_quoted_text(user_text)

        # Вариант без кавычек:
        # "добавь пункт проверить резервную копию"
        if not subtask_text:
            match = re.search(r"(?:пункт|подзадач\w*)" r"\s*[:\-–]?\s*(.+)$", user_text, re.IGNORECASE,)

            if match:
                subtask_text = match.group(1).strip()

        if not subtask_text:
            return None

        reply = (f'Добавляю пункт в задачу ' f'«{target_task.client} — {target_task.task}».')

        return AthenaCommand(action="add_subtask", reply_text=reply, ui_text=(f"<b style='color:#2ecc71'>Хрона:</b> " f"{reply}"),
            targets=[str(target_task.client)],
            target_ids=[str(target_task.id)],
            data=CommandData(client_name=str(target_task.client), task_text=subtask_text,),
            source="local_subtask",
        )
    def _try_local_nearest_task(self, clean_text: str, active_tasks: list) -> AthenaCommand | None:
        #"""Локально отвечает, какая активная задача имеет ближайший будущий дедлайн."""

        nearest_request = any(
            phrase in clean_text
            for phrase in (
                "кто у меня ближайший",
                "кто ближайший",
                "что у меня ближайшее",
                "какая задача ближайшая",
                "какая ближайшая задача",
                "ближайшая задача",
                "ближайший дедлайн",
                "что ближайшее",
            )
        )

        if not nearest_request:
            return None

        current_time = get_app_time()

        candidates = []

        for task in active_tasks:
            deadline = getattr(task, "deadline", None)

            if not deadline:
                continue

            try:
                if isinstance(deadline, datetime):
                    deadline_dt = deadline.replace(tzinfo=None)
                else:
                    deadline_dt = datetime.fromisoformat(
                        str(deadline).replace("Z", "")
                    ).replace(tzinfo=None)
            except Exception:
                continue

            # Нас интересуют только будущие дедлайны.
            if deadline_dt >= current_time.replace(tzinfo=None):
                candidates.append((deadline_dt, task))

        if not candidates:
            return AthenaCommand(
                action="chat",
                reply_text="Активных задач с будущим дедлайном нет.",
                ui_text=(
                    "<b style='color:#2ecc71'>Хрона:</b> "
                    "Активных задач с будущим дедлайном нет."
                ),
                source="local_nearest",
            )

        candidates.sort(key=lambda item: item[0])
        deadline_dt, task = candidates[0]

        client = str(
            getattr(task, "client", "Без клиента")
        ).strip()

        task_text = str(
            getattr(task, "task", "Без названия")
        ).strip()

        display_time = deadline_dt.strftime(
            "%d.%m.%Y в %H:%M"
        )

        return AthenaCommand(
            action="chat",
            reply_text=(
                f"Ближайшая задача — «{client} — {task_text}», "
                f"срок {display_time}."
            ),
            ui_text=(
                "<b style='color:#2ecc71'>Хрона:</b> "
                f"Ближайшая задача — «{client} — {task_text}», "
                f"срок {display_time}."
            ),
            targets=[client],
            target_ids=[str(getattr(task, "id", ""))],
            source="local_nearest",
        )
        
    def _try_local_client_query(self, clean_text: str, active_tasks: list) -> AthenaCommand | None:
        #"""Показывает активные задачи указанного клиента."""

        mutation_words = (
            "создай",
            "создать",
            "добавь",
            "добавить",
            "перенеси",
            "перенести",
            "отложи",
            "отложить",
            "сдвинь",
            "сдвинуть",
            "запусти",
            "запустить",
            "начни",
            "начать",
            "удали",
            "удалить",
            "сотри",
            "стереть",
            "заверши",
            "завершить",
            "выполни",
            "выполнить",
            "архивируй",
            "заархивируй",
        )

        if any(word in clean_text for word in mutation_words):
            return None

        matching_clients = {}

        for task in active_tasks:
            status = str(
                getattr(task, "status", "")
            ).strip()

            if status in (
                "Завершено",
                "Выполнено",
                "Архив",
            ):
                continue

            client_name = str(
                getattr(task, "client", "")
            ).strip()

            if (
                client_name
                and self._client_mentions_text(
                    client_name,
                    clean_text,
                )
            ):
                matching_clients[client_name] = True

        client_names = list(matching_clients)

        if not client_names:
            return None

        if len(client_names) > 1:
            names_text = ", ".join(
                f"«{name}»"
                for name in client_names
            )

            return AthenaCommand(
                action="chat",
                reply_text=(
                    f"Нашла несколько подходящих клиентов: "
                    f"{names_text}. Уточните, какого именно клиента "
                    f"вы имеете в виду."
                ),
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    f"Нашла несколько подходящих клиентов: "
                    f"{names_text}. Уточните, какого именно."
                ),
                source="local_client_query",
            )

        client_name = client_names[0]

        client_tasks = [
            task
            for task in active_tasks
            if (
                str(getattr(task, "client", "")).strip().lower()
                == client_name.lower()
                and str(getattr(task, "status", "")).strip()
                not in ("Завершено", "Выполнено", "Архив")
            )
        ]

        if not client_tasks:
            return AthenaCommand(
                action="chat",
                reply_text=(
                    f'У клиента «{client_name}» '
                    f"активных задач нет."
                ),
                ui_text=(
                    "<b style='color:#2ecc71'>Хрона:</b> "
                    f"У клиента «{client_name}» "
                    f"активных задач нет."
                ),
                source="local_client_query",
            )

        def deadline_key(task):
            deadline = getattr(task, "deadline", None)

            if not deadline:
                return datetime.max

            try:
                if isinstance(deadline, datetime):
                    return deadline.replace(tzinfo=None)

                return datetime.fromisoformat(
                    str(deadline).replace("Z", "")
                ).replace(tzinfo=None)
            except Exception:
                return datetime.max

        client_tasks.sort(key=deadline_key)

        lines = []

        for index, task in enumerate(client_tasks, start=1):
            task_text = str(
                getattr(task, "task", "Без названия")
            ).strip()

            deadline = getattr(task, "deadline", None)

            if deadline:
                try:
                    if isinstance(deadline, datetime):
                        deadline_dt = deadline.replace(tzinfo=None)
                    else:
                        deadline_dt = datetime.fromisoformat(
                            str(deadline).replace("Z", "")
                        ).replace(tzinfo=None)

                    deadline_text = deadline_dt.strftime(
                        "%d.%m.%Y %H:%M"
                    )
                except Exception:
                    deadline_text = str(deadline)
            else:
                deadline_text = "без дедлайна"

            lines.append(
                f"{index}. {task_text} — {deadline_text}"
            )

        tasks_text = "\n".join(lines)

        return AthenaCommand(
            action="chat",
            reply_text=(
                f'У клиента «{client_name}» '
                f"{len(client_tasks)} активных задач:\n"
                f"{tasks_text}"
            ),
            ui_text=(
                "<b style='color:#2ecc71'>Хрона:</b> "
                f'У клиента «{client_name}» '
                f"{len(client_tasks)} активных задач:<br>"
                f"{tasks_text.replace(chr(10), '<br>')}"
            ),
            targets=[client_name],
            target_ids=[
                str(getattr(task, "id", ""))
                for task in client_tasks
            ],
            source="local_client_query",
        )
    def remember_executed_command(self, command):
        """Запоминает последнюю реально выполненную обратимую операцию."""
        if not command:
            self.last_executed_command = None
            return

        if command.action == "correct_create":
            self.last_executed_command = AthenaCommand(
                action="create",
                reply_text=command.reply_text,
                ui_text=command.ui_text,
                targets=list(command.targets),
                target_ids=list(command.target_ids),
                data=command.data,
                source="local_correction",
            )
            return

        if command.action in (
            "create",
            "reschedule",
            "add_note",
            "add_subtask",
            "delete",
        ):
            self.last_executed_command = command
        else:
            self.last_executed_command = None

    def _try_local_correction(self, clean_text: str, active_tasks: list) -> AthenaCommand | None:
        """Обрабатывает простые исправления последнего действия."""

        correction_only = clean_text in (
            "неправильно",
            "не то",
            "это неправильно",
            "исправь",
        )

        compound_match = re.match(
            r"^(?:нет[,:]?\s*)?"
            r"(?:я\s+имел\s+в\s+виду|я\s+имела\s+в\s+виду|исправь\s*[:\-]?)"
            r"\s*(.+)$",
            clean_text,
            re.IGNORECASE,
        )

        if not correction_only and not compound_match:
            return None

        last_command = self.last_executed_command

        if not last_command:
            return AthenaCommand(
                action="chat",
                reply_text="Не вижу последнего действия, которое можно исправить.",
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    "Не вижу последнего действия, которое можно исправить."
                ),
                source="local_correction",
            )

        # Простое "Неправильно" = отменяем последнее действие.
        if correction_only:
            return AthenaCommand(
                action="undo",
                reply_text="Отменяю последнее действие.",
                ui_text=(
                    "<b style='color:#e67e22'>"
                    "Хрона:</b> Отменяю последнее действие."
                ),
                source="local_correction",
            )

        # На первом этапе поддерживаем составное исправление только создания.
        if last_command.action != "create":
            return None

        corrected_text = compound_match.group(1).strip()

        if not corrected_text:
            return AthenaCommand(
                action="chat",
                reply_text="Скажи, что именно нужно исправить.",
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    "Скажи, что именно нужно исправить."
                ),
                source="local_correction",
            )

        # Используем тот же детерминированный parser local_create.
        create_skill = skill_registry.get("local_create")

        if not create_skill:
            return None

        handler = create_skill.get("handler")

        if not handler:
            return None

        parser_text = corrected_text

        if not re.match(
            r"^(?:создай|добавь)(?:\s+(?:задачу|контракт))?\b",
            parser_text,
            re.IGNORECASE,
        ):
            parser_text = f"создай задачу {parser_text}"

        corrected_command = handler(
            parser_text,
            active_tasks,
            None,
        )

        if not corrected_command or corrected_command.action != "create":
            return AthenaCommand(
                action="chat",
                reply_text=(
                    "Не смогла однозначно разобрать, "
                    "как исправить созданную задачу."
                ),
                ui_text=(
                    "<b style='color:#f1c40f'>Хрона:</b> "
                    "Не смогла однозначно разобрать, "
                    "как исправить созданную задачу."
                ),
                source="local_correction",
            )

        return AthenaCommand(
            action="correct_create",
            reply_text=(
                f"Исправляю созданную задачу на "
                f"«{corrected_command.data.client_name}»."
            ),
            ui_text=(
                "<b style='color:#2ecc71'>Хрона:</b> "
                f"Исправляю созданную задачу на "
                f"«{corrected_command.data.client_name}»."
            ),
            targets=list(last_command.targets),
            target_ids=list(last_command.target_ids),
            data=corrected_command.data,
            source="local_correction",
        )

    def process_request(self, user_text: str, active_tasks: list, selected_client: str = None, selected_task_id: str = None, progress_callback=None) -> AthenaCommand:
        clean_text = user_text.strip().lower()
        # Убираем декоративные кавычки вокруг ответа пользователя.
        clean_text = clean_text.strip(' "\'«»„“”')
        clean_text = re.sub(
            r"^(?:привет|здравствуйте|добрый\s+(?:день|вечер|утро))[,\s!:.-]+",
            "",
            clean_text,
            flags=re.IGNORECASE,
        )
        if not clean_text:
            return AthenaCommand(action="ignore", reply_text="", ui_text="")
            
        # =========================================================
        # ОТВЕТ НА ПРЕДЫДУЩЕЕ УТОЧНЕНИЕ
        # =========================================================
        if self.pending_clarification:
            pending = self.pending_clarification

            candidate_ids = [
                str(x).strip()
                for x in pending.get("candidate_ids", [])
                if str(x).strip()
            ]

            pending_date = pending.get("date")
            display_time = pending.get("display_time", "")

            # Находим кандидатов среди актуальных задач.
            candidate_tasks = [
                task for task in active_tasks
                if str(getattr(task, "id", "")).strip() in candidate_ids
            ]

            # ---------------------------------------------
            # 1. Выбор по номеру: "1", "2", "первая", "вторая"
            # ---------------------------------------------
            ordinal_map = {
                "первую": 0,
                "первый": 0,
                "1": 0,
                "вторую": 1,
                "второй": 1,
                "2": 1,
                "третью": 2,
                "третий": 2,
                "3": 2,
                "четвертую": 3,
                "четвертый": 3,
                "4": 3,
                "пятую": 4,
                "пятый": 4,
                "5": 4,
            }

            ordinal_index = ordinal_map.get(clean_text)

            if ordinal_index is not None:
                if 0 <= ordinal_index < len(candidate_tasks):
                    task = candidate_tasks[ordinal_index]

                    self.pending_clarification = None

                    return AthenaCommand(
                        action="reschedule",
                        reply_text=(
                            f'Переношу «{task.client} — {task.task}» '
                            f'на {display_time}.'
                        ),
                        ui_text=(
                            f"<b style='color:#2ecc71'>Хрона:</b> "
                            f"Переношу «{task.client} — {task.task}» "
                            f"на {display_time}."
                        ),
                        targets=[str(getattr(task, "client", ""))],
                        target_ids=[str(task.id)],
                        data=CommandData(date=pending_date),
                        source="local_reschedule",
                    )

            # ---------------------------------------------
            # 2. Поиск по названию задачи
            # ---------------------------------------------
            matching_tasks = []

            for task in candidate_tasks:
                task_text = str(
                    getattr(task, "task", "")
                ).strip().lower()

                if not task_text:
                    continue

                if task_text == clean_text or task_text in clean_text:
                    matching_tasks.append(task)

            # ---------------------------------------------
            # 3. Нашли ровно одну задачу
            # ---------------------------------------------
            if len(matching_tasks) == 1:
                task = matching_tasks[0]

                self.pending_clarification = None

                return AthenaCommand(
                    action="reschedule",
                    reply_text=(
                        f'Переношу «{task.client} — {task.task}» '
                        f'на {display_time}.'
                    ),
                    ui_text=(
                        f"<b style='color:#2ecc71'>Хрона:</b> "
                        f"Переношу «{task.client} — {task.task}» "
                        f"на {display_time}."
                    ),
                    targets=[str(getattr(task, "client", ""))],
                    target_ids=[str(task.id)],
                    data=CommandData(date=pending_date),
                    source="local_reschedule",
                )

            # ---------------------------------------------
            # 4. Несколько задач с одинаковым названием
            # ---------------------------------------------
            if len(matching_tasks) > 1:
                options = []

                for index, task in enumerate(matching_tasks, start=1):
                    deadline = str(
                        getattr(task, "deadline", "")
                    ).strip()

                    status = str(
                        getattr(task, "status", "")
                    ).strip()

                    details = f"{index}. {task.task}"

                    if deadline:
                        details += f" — срок: {deadline}"

                    if status:
                        details += f" — статус: {status}"

                    options.append(details)

                options_text = "\n".join(options)

                return AthenaCommand(
                    action="chat",
                    reply_text=(
                        f'У клиента "{pending.get("client_name", "")}" '
                        f'несколько задач с названием '
                        f'"{matching_tasks[0].task}". '
                        f'Уточните номер:\n{options_text}'
                    ),
                    ui_text=(
                        f"<b style='color:#2ecc71'>Хрона:</b> "
                        f'У клиента "{pending.get("client_name", "")}" '
                        f'несколько задач с названием '
                        f'"{matching_tasks[0].task}". '
                        f'Уточните номер:<br>{options_text.replace(chr(10), "<br>")}'
                    ),
                    source="local_clarification",
                )

            # ---------------------------------------------
            # 5. Пользователь снова ответил именем клиента
            # ---------------------------------------------
            client_name = str(
                pending.get("client_name", "")
            ).strip().lower()

            if client_name and clean_text == client_name:
                return AthenaCommand(
                    action="chat",
                    reply_text=(
                        f'Клиент "{pending.get("client_name", "")}" '
                        f'уже определён. '
                        f'Укажите название задачи или её номер.'
                    ),
                    ui_text=(
                        f"<b style='color:#2ecc71'>Хрона:</b> "
                        f'Клиент "{pending.get("client_name", "")}" '
                        f'уже определён.<br>'
                        f'Укажите название задачи или её номер.'
                    ),
                    source="local_clarification",
                )

            # ---------------------------------------------
            # 6. Ничего не удалось определить
            # ---------------------------------------------
            return AthenaCommand(
                action="chat",
                reply_text=(
                    "Я всё ещё жду название задачи или её номер "
                    "из предыдущего вопроса."
                ),
                ui_text=(
                    "<b style='color:#2ecc71'>Хрона:</b> "
                    "Я всё ещё жду название задачи или её номер "
                    "из предыдущего вопроса."
                ),
                source="local_clarification",
            )
        # =========================================================
        # КОРРЕКЦИЯ ПОСЛЕДНЕГО ДЕЙСТВИЯ
        # =========================================================
        local_correction = self._try_local_correction(
            clean_text,
            active_tasks,
        )

        if local_correction:
            self.dialog_history.append(
                f"Хрона: {local_correction.reply_text}"
            )
            return local_correction
            
        self.dialog_history.append(f"Пользователь: {user_text}")
        if len(self.dialog_history) > 6: 
            self.dialog_history = self.dialog_history[-6:]
            

        
        # =========================================================
        # ДЕТЕРМИНИРОВАННАЯ СВОДКА НА СЕГОДНЯ — БЕЗ ЗАГРУЗКИ МОДЕЛИ
        # =========================================================
        # Только однозначные запросы на чтение. Прошлое уточнение
        # уже обработано выше, а команды изменения сюда не подходят.
        today_query = re.sub(r"[?.!…]+$", "", clean_text).strip()
        if is_direct_today_request(clean_text):
            skill = skill_registry.get("period_summary", {}).get("handler")
            if skill is not None:
                command = skill(today_query, active_tasks, selected_client)
                if command is not None:
                    self.dialog_history.append(f"Хрона: {command.reply_text}")
                    return command

        # =========================================================
        # ПРОСТОЙ ПЕРЕНОС — ТОЛЬКО ЛОКАЛЬНО
        # =========================================================
        local_reschedule = self._try_local_reschedule(
            clean_text,
            active_tasks,
            selected_task_id,
        )

        if local_reschedule:
            self.dialog_history.append(
                f"Хрона: {local_reschedule.reply_text}"
            )
            return local_reschedule
            
        # =========================================================
        # ЛОКАЛЬНОЕ ДОБАВЛЕНИЕ ЗАМЕТКИ
        # =========================================================
        local_note = self._try_local_add_note(
            user_text,
            clean_text,
            active_tasks,
            selected_task_id,
        )

        if local_note:
            self.dialog_history.append(
                f"Хрона: {local_note.reply_text}"
            )
            return local_note

        # =========================================================
        # МАССОВОЕ ДОБАВЛЕНИЕ ПОДЗАДАЧИ
        # =========================================================
        local_mass_subtask = self._try_local_mass_add_subtask(
            user_text,
            clean_text,
            active_tasks,
        )

        if local_mass_subtask:
            self.dialog_history.append(
                f"Хрона: {local_mass_subtask.reply_text}"
            )
            return local_mass_subtask

        # =========================================================
        # ЛОКАЛЬНОЕ ДОБАВЛЕНИЕ ПОДЗАДАЧИ
        # =========================================================
        local_subtask = self._try_local_add_subtask(
            user_text,
            clean_text,
            active_tasks,
            selected_task_id,
        )

        if local_subtask:
            self.dialog_history.append(
                f"Хрона: {local_subtask.reply_text}"
            )
            return local_subtask
        # =========================================================
        # ЛОКАЛЬНЫЙ ПОИСК БЛИЖАЙШЕЙ ЗАДАЧИ
        # =========================================================
        local_nearest = self._try_local_nearest_task(
            clean_text,
            active_tasks,
        )

        if local_nearest:
            self.dialog_history.append(
                f"Хрона: {local_nearest.reply_text}"
            )
            return local_nearest
        
        # =========================================================
        # ЛОКАЛЬНЫЙ ПОИСК КЛИЕНТА
        # =========================================================
        local_client = self._try_local_client_query(
            clean_text,
            active_tasks,
        )

        if local_client:
            self.dialog_history.append(
                f"Хрона: {local_client.reply_text}"
            )
            return local_client
        
        # 1. Сначала пропускаем через локальный быстрый ИИ (простые команды)
        local_cmd = self._route_local(clean_text, active_tasks, selected_client, selected_task_id, progress_callback,)
        if local_cmd:
            self.dialog_history.append(f"Хрона: {local_cmd.reply_text}")
            return local_cmd
            
        # === 2. Проверяем систему модульных навыков (Skills) ===
        # Запросы к выбранной задаче не должны ошибочно попадать
        # в локальные create/прочие skills.
        selected_reference = any(
            phrase in clean_text
            for phrase in (
                "её",
                "ее",
                "ему",
                "ей",
                "эту",
                "этой",
                "этим",
                "выбранную",
                "выбранной",
                "выбранную задачу",
                "эту задачу",
            )
        )

        note_request = any(
            word in clean_text
            for word in (
                "заметк",
                "запиши",
                "записать",
                "добавь запись",
            )
        )

        skip_local_skills = bool(
            selected_task_id
            and selected_reference
            and note_request
        )

        # =========================================================
        # МУТАЦИОННЫЕ КОМАНДЫ ИМЕЮТ ПРИОРИТЕТ НАД ИНФОРМАЦИОННЫМИ
        # =========================================================

        mutation_request = clean_text.startswith(
            (
                "перенеси",
                "перенести",
                "отложи",
                "отложить",
                "удали",
                "удалить",
                "создай",
                "создать",
                "добавь",
                "добавить",
                "запусти",
                "начни",
                "архивируй",
                "отправь в архив",
                "успешно выполни",
            )
        )

        mass_reschedule_request = (
            ("перенеси" in clean_text or "перенести" in clean_text)
            and any(word in clean_text for word in ("все", "всё", "всю"))
        )
        
        # =========================================================
        # ПРИОРИТЕТ МУТАЦИОННЫХ КОМАНД
        # =========================================================

        # Эти команды должны идти в Gemini:
        # - добавление заметки;
        # - добавление пункта чек-листа / подзадачи.
        #
        # Иначе локальный skill "local_create" срабатывает
        # на слово "добавь" и создаёт новую задачу.
        note_request = "заметк" in clean_text

        subtask_request = ("добавь в задачу" in clean_text or "добавь в эту задачу" in clean_text or "добавь в данную задачу" in clean_text or "добавь в выбранную задачу" in clean_text or "добавь в чек-лист" in clean_text or "добавь подзадачу" in clean_text or "добавь пункт" in clean_text)

        # Массовый перенос должен идти именно в skill mass_reschedule.
        mass_reschedule_request = (
            ("перенеси" in clean_text or "перенести" in clean_text)
            and any(
                word in clean_text
                for word in ("все", "всё", "всю")
            )
        )

        # =========================================================
        # ПРОВЕРЯЕМ SKILLS
        # =========================================================

        # add_note / add_subtask намеренно пропускаем через Gemini.
        skip_all_skills = note_request or subtask_request

        if not skip_all_skills:
            for skill_name, skill_data in skill_registry.items():

                # Для массового переноса разрешаем только
                # конкретный skill mass_reschedule.
                if mass_reschedule_request and skill_name != "mass_reschedule":
                    continue

                # Для остальных мутационных команд не даём
                # информационным skills перехватывать запрос.
                if not mass_reschedule_request and mutation_request:
                    if skill_name == "period_summary":
                        continue

                for kw_group in skill_data.get("keywords", []):
                    if all(word in clean_text for word in kw_group):
                        handler = skill_data.get("handler")

                        if handler:
                            skill_cmd = handler(
                                clean_text,
                                active_tasks,
                                selected_client,
                            )

                            if skill_cmd:
                                self.dialog_history.append(
                                    f"Хрона: {skill_cmd.reply_text}"
                                )
                                return skill_cmd
                            
                            
        # =========================================================
        # ОБЫЧНЫЙ ДИАЛОГ — ЛОКАЛЬНЫЙ QWEN
        # =========================================================
        try:
            local_reply = self.local_responder.respond(clean_text)
            if local_reply:
                return AthenaCommand(action="chat", reply_text=local_reply, ui_text=f"<b style='color:#2ecc71'>Хрона:</b> {local_reply}", source="qwen_local_chat")
        except Exception as exc:
            print(f"[Athena] Ошибка локального Qwen-ответчика: {exc}")
        # 3. Если навыки не подошли, формируем контекст и отдаем умному Gemini
        
        # --- ОПТИМИЗАЦИЯ КОНТЕКСТА ---
        relevant_tasks = self._filter_relevant_tasks(clean_text, active_tasks)
        
        context_lines = []

        for t in relevant_tasks:
            task_id = str(getattr(t, "id", ""))
            client = str(getattr(t, "client", ""))
            task_text = str(getattr(t, "task", ""))
            status = str(getattr(t, "status", "Ожидание"))

            dl = (
                t.deadline.strftime("%d.%m.%Y %H:%M")
                if getattr(t, "deadline", None)
                else "Нет"
            )

            context_lines.append(
                f"- ID: {task_id} | "
                f"Клиент: {client} | "
                f"Задача: {task_text} | "
                f"Статус: {status} | "
                f"Время: {dl}"
            )

        if len(relevant_tasks) < len(active_tasks):
            context_lines.append(
                f"\n*Система скрыла "
                f"{len(active_tasks) - len(relevant_tasks)} "
                f"нерелевантных задач для экономии памяти.*"
            )

        context_str = (
            "\n".join(context_lines)
            if context_lines
            else "Активных задач нет (или они не подходят под запрос)."
        )
        selected_task = None
        selected_context = "Выбранной задачи нет."

        if selected_task_id:
            selected_task = next(
                (
                    t for t in active_tasks
                    if str(getattr(t, "id", "")) == str(selected_task_id)
                ),
                None,
            )

            if selected_task:
                selected_context = (f"ID: {getattr(selected_task, 'id', '')} | " f"Клиент: {getattr(selected_task, 'client', '')} | " f"Задача: {getattr(selected_task, 'task', '')} | " f"Статус: {getattr(selected_task, 'status', 'Ожидание')}")
            
        # -----------------------------
        
        history_str = "\n".join(self.dialog_history)
        
        gemini_cmd = self._route_to_gemini(clean_text, history_str, context_str, selected_context, selected_task_id, selected_task,)
        if gemini_cmd.reply_text:
            self.dialog_history.append(f"Хрона: {gemini_cmd.reply_text}")
        return gemini_cmd

    def _route_local(self, clean_text: str, active_tasks: list, selected_client: str, selected_task_id: str = None, progress_callback=None,) -> AthenaCommand | None:
        # === ЗАЩИТА: Массовые запросы со словом "все" локальный мозг не должен трогать ===
        if any(w in clean_text for w in ["все", "всё", "всю"]):
            return None
        # ==============================================================================
        
        # =========================================================
        # ЯВНЫЕ КОМАНДЫ, КОТОРЫЕ НЕЛЬЗЯ ОТДАВАТЬ LocalBrain
        # =========================================================

        # "добавь ... заметку" -> add_note через Gemini
        if "заметк" in clean_text:
            return None

        # "добавь ... пункт / подзадачу / чек-лист" ->
        # add_subtask через Gemini.
        if ("добавь в задачу" in clean_text or "добавь в эту задачу" in clean_text or "добавь в данную задачу" in clean_text or "добавь в выбранную задачу" in clean_text or "добавь в чек-лист" in clean_text or "добавь подзадачу" in clean_text or "добавь пункт" in clean_text):
            return None

        # Массовый перенос должен обрабатываться skill,
        # а не LocalBrain.
        if (
            ("перенеси" in clean_text or "перенести" in clean_text)
            and any(word in clean_text for word in ("все", "всё", "всю"))
        ):
            return None
            
        # =========================================================
        # ОТМЕНА ПОСЛЕДНЕГО ДЕЙСТВИЯ
        # =========================================================
        if any(
            phrase in clean_text
            for phrase in (
                "отмени последнее действие",
                "отменить последнее действие",
                "отмена последнего действия",
                "отмени последнее",
                "отменить последнее",
                "отмени",
                "отменить",
                "назад",
                "верни обратно",
            )
        ):
            return AthenaCommand(
                action="undo",
                reply_text="Отменяю последнее действие.",
                ui_text=(
                    "<b style='color:#e67e22'>"
                    "Хрона:</b> Отменяю последнее действие."
                ),
                source="local",
            )
            
        # =========================================================
        # ОДНОЗНАЧНЫЙ SUCCESS — БЕЗ QWEN
        # =========================================================
        success_match = re.search(
            r"\b(?:отметь|отметить|пометь|пометить)\s+"
            r"(?:эту\s+)?задачу\s+(?:как\s+)?выполненн\w*\b",
            clean_text,
        )

        if (
            success_match
            and "архив" not in clean_text
            and "удали" not in clean_text
            and "сотри" not in clean_text
            and selected_task_id
        ):
            target_task = next(
                (
                    task
                    for task in active_tasks
                    if str(getattr(task, "id", "")).strip()
                    == str(selected_task_id).strip()
                ),
                None,
            )

            if target_task:
                display_name = (
                    f"{getattr(target_task, 'client', 'Без клиента')} — "
                    f"{getattr(target_task, 'task', 'Без названия')}"
                )
                reply = f"Задача «{display_name}» выполнена."

                return AthenaCommand(
                    action="success",
                    reply_text=reply,
                    ui_text=f"<b style='color:#2ecc71'>Хрона:</b> {reply}",
                    targets=[str(getattr(target_task, "client", ""))],
                    target_ids=[str(getattr(target_task, "id", ""))],
                    source="local_success_guard",)
                    
        # =========================================================
        # ПРЯМОЕ УДАЛЕНИЕ ЗАДАЧИ — БЕЗ QWEN
        # =========================================================
        delete_match = (
            re.search(r"\b(?:удали|удалить|сотри|стереть)\b", clean_text)
            or re.search(r"\bэта\s+задача\s+больше\s+не\s+нужна\b.*\bубери\b", clean_text)
        )

        if delete_match and "архив" not in clean_text and selected_task_id:
            target_task = next(
                (
                    task
                    for task in active_tasks
                    if str(getattr(task, "id", "")).strip()
                    == str(selected_task_id).strip()
                ),
                None,
            )
            if target_task:
                display_name = (
                    f"{getattr(target_task, 'client', 'Без клиента')} — "
                    f"{getattr(target_task, 'task', 'Без названия')}"
                )
                reply = f"Задача «{display_name}» удалена."
                return AthenaCommand(
                    action="delete",
                    reply_text=reply,
                    ui_text=f"<b style='color:#e74c3c'>Хрона:</b> {reply}",
                    targets=[str(getattr(target_task, "client", ""))],
                    target_ids=[str(getattr(target_task, "id", ""))],
                    source="local_delete_guard",
                )
                
        # =========================================================
        # ПРОСТОЕ СОЗДАНИЕ ЗАДАЧИ — БЕЗ QWEN
        # =========================================================
        if re.search(r"\b(?:создай|добавь)\s+задачу\b", clean_text):
            return None

        # =========================================================
        # КЛАССИФИКАЦИЯ КОМАНДЫ ЧЕРЕЗ QWEN
        # =========================================================
        # LocalBrain больше НЕ принимает решение, является ли команда
        # start/delete/success/archive и т.д.
        # Он оставлен в self.brain только для старой команды обучения
        # "ошибка: ... это ...".
        try:
            intent = self.local_classifier.classify(clean_text, progress_callback=progress_callback)
            print(f"[Athena] Qwen classifier: " f"{clean_text!r} -> {intent!r} " f"(profile={self.local_classifier.get_profile()})")
        except Exception as exc:
            # Если локальный сервер/модель недоступны, не выполняем
            # потенциально опасную команду по догадке. Передаём запрос
            # следующему уровню маршрутизации (skills/Gemini).
            import traceback
            print(f"[Athena] Ошибка Qwen-классификатора: {exc}")
            traceback.print_exc()
            return None

        selected_task = None

        if selected_task_id:
            selected_task = next((t for t in active_tasks
                    if str(getattr(t, "id", "")) == str(selected_task_id)),
                None,)

        selected_reference = any(phrase in clean_text
            for phrase in ("её", "ее", "эту", "этой", "этим", "выбранную", "выбранной", "выбранную задачу", "эту задачу",)
        )
        
        # Сначала пытаемся определить конкретную задачу.
        # Для фраз "её", "эту задачу" и т.п. используем глобальный контекст.
        target_task = None

        if selected_reference and selected_task:
            target_task = selected_task

        # Если задача названа явно — сначала ищем её по тексту.
        if target_task is None:
            for t in active_tasks:
                client_name = str(getattr(t, "client", "")).strip()
                task_text = str(getattr(t, "task", "")).strip().lower()

                if (
                    (client_name and self._client_mentions_text(client_name, clean_text))
                    or (len(task_text) > 3 and task_text in clean_text)
                ):
                    target_task = t
                    break

        # Старый клиентский fallback пока сохраняем
        target_client = getattr(target_task, "client", None) if target_task else None

        if not target_client:
            target_client = selected_client

        # Простые команды UI, требующие только имени клиента
        if intent in ["delete", "start", "success", "archive", "screenshot"]:
            if not target_task and not target_client and "все" not in clean_text:
                return None

            if target_task:
                display_name = (
                    f"{getattr(target_task, 'client', 'Без клиента')} — "
                    f"{getattr(target_task, 'task', 'Без названия')}"
                )
                target_ids = [str(getattr(target_task, "id", ""))]
                targets = [getattr(target_task, "client", "")]
            else:
                display_name = target_client
                target_ids = []
                targets = [target_client] if target_client else []

            reply_map = {
                "delete": f"Задача «{display_name}» удалена.",
                "start": f"Таймер для «{display_name}» запущен.",
                "success": f"Задача «{display_name}» выполнена.",
                "archive": f"«{display_name}» отправлена в архив.",
                "screenshot": f"Скриншот для «{display_name}» сохранен.",
            }

            reply = reply_map[intent]

            return AthenaCommand(
                action=intent,
                reply_text=reply,
                ui_text=f"<b style='color:#2ecc71'>Хрона:</b> {reply}",
                targets=targets,
                target_ids=target_ids,
                source="qwen_local",
            )
            
        # Парсинг времени для быстрого reschedule
        current_time = get_app_time()
        delta = None
        
        rel_match = re.search(r'(?:через|на)\s+(\d+)\s*(м|мин|минут|ч|час|часов|д|дн|ден|дней)', clean_text)
        if rel_match:
            val = int(rel_match.group(1))
            unit = rel_match.group(2)
            if any(x in unit for x in ['м', 'мин']): delta = timedelta(minutes=val)
            elif any(x in unit for x in ['ч', 'час']): delta = timedelta(hours=val)
            elif any(x in unit for x in ['д', 'ден']): delta = timedelta(days=val)

        if intent == "reschedule" and target_client:
            if delta:
                new_dl = current_time + delta

                target_ids = []
                if target_task:
                    target_ids = [
                        str(getattr(target_task, "id", ""))
                    ]

                return AthenaCommand(
                    action="reschedule",
                    reply_text=f"Дедлайн «{target_client}» перенесен.",
                    ui_text=(
                        f"<b style='color:#2ecc71'>Хрона:</b> "
                        f"Дедлайн «{target_client}» изменен на "
                        f"{new_dl.strftime('%d.%m %H:%M')}."
                    ),
                    targets=[target_client],
                    target_ids=target_ids,
                    data=CommandData(
                        date=new_dl.isoformat()
                    ),
                    source="qwen_local",
                )

        # Если это создание (create) или сложный запрос — возвращаем None, чтобы сработал Gemini!
        return None

    def _route_to_gemini(self, user_text: str, history: str, context: str, selected_context: str, selected_task_id: str = None, selected_task=None,) -> AthenaCommand:
        if not self.api_key or self.api_key == "ВСТАВЬТЕ_ВАШ_КЛЮЧ_СЮДА":
            return AthenaCommand(
                action="chat",
                reply_text="Отсутствует API-ключ Gemini. Проверьте файл set.json.",
                ui_text="<i style='color:#e74c3c'>[❌ Ошибка: API-ключ не найден в set.json]</i>"
            )

        try:
            # Применяем обход блокировок
            patch_dns_if_needed()
            
            from google import genai
            from google.genai import types
            
            client = genai.Client(api_key=self.api_key)

            current_time_str = get_app_time().strftime("%Y-%m-%d %H:%M")

            full_prompt = (
                f"Текущее время: {current_time_str}\n\n"
                f"Контекст диалога:\n{history}\n\n"
                f"Выбранная пользователем задача:\n{selected_context}\n\n"
                f"ВАЖНО О ВЫБРАННОЙ ЗАДАЧЕ:\n"
                f"- Если запрос относится к выбранной задаче, используй ЕЁ точный ID.\n"
                f"- Не выбирай другую задачу того же клиента, если выбрана конкретная карточка.\n"
                f"- Для add_note и add_subtask при обращении к выбранной задаче "
                f"ОБЯЗАТЕЛЬНО заполняй target_ids её точным ID.\n\n"
                f"Запрос пользователя: {user_text}\n\n"
                f"Текущие задачи:\n{context}"
            )

            # Генерируем свежую системную инструкцию
            fresh_system_prompt = self._load_system_prompt()

            # Вызов модели
            response = client.models.generate_content(
                model='gemini-3.5-flash-lite',
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=fresh_system_prompt,
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            raw_text = response.text.strip()
            if raw_text.startswith("```json"): raw_text = raw_text[7:]
            elif raw_text.startswith("```"): raw_text = raw_text[3:]
            if raw_text.endswith("```"): raw_text = raw_text[:-3]
            raw_text = raw_text.strip()
            
            data = json.loads(raw_text)

            action = data.get("action", "chat")
            reply = data.get("reply", "Готово.")
            client_name = data.get("client", "")
            clients = data.get("clients", [])
            target_ids = data.get("target_ids", [])
            date_val = data.get("date", "")
            note = data.get("note", "")
            task_text = data.get("task_text", "")

            # =========================================================
            # ЗАЩИТА ВЫБРАННОЙ ЗАДАЧИ
            # =========================================================
            # Если пользователь работает с выбранной задачей и
            # Gemini не указала target_ids, используем точный ID
            # выбранной карточки.
            if (
                selected_task_id
                and selected_task
                and action in ("add_note", "add_subtask")
            ):
                selected_client_name = str(
                    getattr(selected_task, "client", "")
                ).strip().lower()

                requested_client_name = str(
                    client_name or ""
                ).strip().lower()

                client_matches = (
                    not requested_client_name
                    or requested_client_name == selected_client_name
                    or requested_client_name in selected_client_name
                    or selected_client_name in requested_client_name
                )

                if client_matches:
                    target_ids = [str(selected_task_id)]

            return AthenaCommand(
                action=action,
                reply_text=reply,
                ui_text=f"<b style='color:#9b59b6'>Хрона:</b> {reply}",
                targets=clients if clients else ([client_name] if client_name else []),
                target_ids=target_ids,
                data=CommandData(
                    date=date_val,
                    note=note,
                    client_name=client_name,
                    task_text=task_text
                ),
                source="gemini"
            )

        except json.JSONDecodeError:
            return AthenaCommand(action="chat", reply_text="Ошибка формата данных.", ui_text="<i style='color:#e74c3c'>[❌ Ошибка: Gemini вернула неверный JSON]</i>")
        except Exception as e:
            return AthenaCommand(action="chat", reply_text="Ошибка связи с нейросетью.", ui_text=f"<i style='color:#e74c3c'>[❌ Ошибка сети: {e}]</i>")