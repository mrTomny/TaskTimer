#executor.py
from datetime import datetime
from typing import Callable, Any
from copy import deepcopy

from AI.core.schemas import AthenaCommand
from tabs.models import Task
from tabs.services import TaskService

class AthenaExecutor:
    """
    Исполнитель команд Хроны. 
    Принимает готовую AthenaCommand и безопасно меняет базу данных.
    """
    def __init__(self, task_repo, ui_callback: Callable[[str, bool], None], delete_ui_callback: Callable[[Any], None]):
        """
        :param task_repo: Ссылка на хранилище задач (базу данных)
        :param ui_callback: Функция для отправки сообщений в UI чата (например, зеленых логов выполнения)
        :param delete_ui_callback: Глобальное событие удаления, чтобы UI убрал карточку (используется при merge)
        """
        self.task_repo = task_repo
        self.add_message_to_ui = ui_callback
        self.action_delete_task_emit = delete_ui_callback
        # Последняя обратимая операция Хроны.
        # Пока храним только изменения переноса.
        self._last_action = None

    def execute(self, command: AthenaCommand) -> bool:
        """
        Главный метод-диспетчер.

        Возвращает True только тогда, когда команда действительно
        была обработана успешно и данные/состояние TaskTimer изменились.
        """
        data_changed = False
        

        if command.action == "create":
            data_changed = self._handle_create(command)
        
        elif command.action == "correct_create":
            data_changed = self._handle_correct_create(command)

        elif command.action == "reschedule":
            data_changed = self._handle_reschedule(command)

        elif command.action == "add_note":
            data_changed = self._handle_add_note(command)
        
        elif command.action == "add_subtask":
            data_changed = self._handle_add_subtask(command)
            
        elif command.action == "undo":
            data_changed = self._handle_undo(command)

        elif command.action == "merge":
            data_changed = self._handle_merge(command)

            if data_changed:
                self._last_action = None

        elif command.action == "delete":
            data_changed = self._handle_delete(command)

        elif command.action in (
            "start",
            "success",
            "archive",
            "screenshot",
        ):
            data_changed = self._handle_ui_action(command)

            if (
                data_changed
                and command.action in (
                    "start",
                    "success",
                    "archive",
                )
            ):
                self._last_action = None

        return data_changed

    # --- ПРИВАТНЫЕ МЕТОДЫ ИСПОЛНЕНИЯ ---
    
    def _find_task_by_id(self, task_id: str) -> Task | None:
        """
        Ищет конкретную задачу по уникальному ID.
        Это основной способ разрешения цели для действий Хроны.
        """
        task_id = str(task_id or "").strip()

        if not task_id:
            return None

        for task in self.task_repo.get_all():
            if str(getattr(task, "id", "")) == task_id:
                return task

        return None

    def _find_task_by_client(self, client_name: str) -> Task | None:
        """Универсальная искалка задачи по клиенту (без учета регистра)"""
        c_lower = client_name.strip().lower()
        if not c_lower: return None
        for t in self.task_repo.get_all():
            if getattr(t, 'client', '').strip().lower() == c_lower:
                return t
        return None

    def _handle_create(self, command: AthenaCommand):
        # Достаем данные через точку!
        client = command.data.client_name or "Без имени"
        task_text = command.data.task_text or "Задача от Хроны"
        date_str = command.data.date

        deadline_dt = None
        if date_str:
            try:
                deadline_dt = datetime.fromisoformat(date_str.replace("Z", ""))
            except ValueError:
                pass

        from tabs.models import Task
        new_task = Task(
            client=client,
            task=task_text,
            deadline=deadline_dt
        )
        self.task_repo.add(new_task)

        task_id = str(getattr(new_task, "id", "")).strip()

        command.target_ids = [task_id] if task_id else []

        self._last_action = {
            "type": "create",
            "task_id": task_id,
        }
        
        # === НОВЫЙ БЛОК: ОБНОВЛЯЕМ ИНТЕРФЕЙС ===
        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass
        # =======================================
        return True

    def _handle_correct_create(self, command: AthenaCommand) -> bool:
        """Исправляет ранее созданную задачу, сохраняя её ID."""

        if not command.target_ids:
            return False

        task = self._find_task_by_id(
            command.target_ids[0]
        )

        if not task:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Созданная ранее задача уже не найдена]"
                "</i>",
                False,
            )
            return False

        client = command.data.client_name or "Без имени"
        task_text = command.data.task_text or "Задача от Хроны"
        date_str = command.data.date

        deadline_dt = None

        if date_str:
            try:
                deadline_dt = datetime.fromisoformat(
                    date_str.replace("Z", "")
                )
            except ValueError:
                return False

        task.client = client
        task.task = task_text
        task.deadline = deadline_dt

        self.task_repo.update(task)

        self._last_action = {
            "type": "create",
            "task_id": str(getattr(task, "id", "")),
        }

        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass

        return True

    def _handle_reschedule(self, command: AthenaCommand) -> bool:
        new_date_str = command.data.date
        if not new_date_str:
            return False

        try:
            new_date_obj = datetime.fromisoformat(new_date_str.replace("Z", ""))
        except ValueError:
            return False

        tasks_to_update = []

        def parse_task_date(deadline_val):
            if not deadline_val:
                return None

            if isinstance(deadline_val, datetime):
                return deadline_val

            try:
                fs = (
                    "%Y-%m-%d %H:%M"
                    if len(str(deadline_val)) <= 16
                    else "%Y-%m-%d %H:%M:%S"
                )
                return datetime.strptime(str(deadline_val), fs)
            except Exception:
                return None

        # =========================================================
        # 1. ОСНОВНОЙ ПУТЬ — ТОЧНЫЕ ID ЗАДАЧ
        # =========================================================
        target_ids = [
            str(task_id).strip()
            for task_id in getattr(command, "target_ids", [])
            if str(task_id).strip()
        ]

        if target_ids:
            for task_id in target_ids:
                task = self._find_task_by_id(task_id)

                if (
                    task
                    and task not in tasks_to_update
                    and getattr(task, "status", "") not in (
                        "Завершено",
                        "Выполнено",
                        "Архив",
                    )
                ):
                    tasks_to_update.append(task)

        # =========================================================
        # 2. FALLBACK — ПО КЛИЕНТУ
        # =========================================================
        if not tasks_to_update:
            targets = getattr(command, "targets", [])

            if targets and any(
                str(t).lower() in (
                    "все",
                    "все задачи",
                    "all",
                    "всех",
                    "всё",
                )
                for t in targets
            ):
                tasks_to_update = [
                    t
                    for t in self.task_repo.get_all()
                    if getattr(t, "status", "") not in (
                        "Завершено",
                        "Выполнено",
                        "Архив",
                    )
                ]

            elif targets:
                for target in targets:
                    target_lower = str(target).strip().lower()

                    matched = [
                        t
                        for t in self.task_repo.get_all()
                        if target_lower in getattr(t, "client", "").lower()
                        and getattr(t, "status", "") not in (
                            "Завершено",
                            "Выполнено",
                            "Архив",
                        )
                    ]

                    for task in matched:
                        if task not in tasks_to_update:
                            tasks_to_update.append(task)

        if not tasks_to_update:
            return False
            
        # =========================================================
        # СОХРАНЯЕМ СОСТОЯНИЕ ДЛЯ "ОТМЕНИ ПОСЛЕДНЕЕ ДЕЙСТВИЕ"
        # =========================================================
        undo_changes = []

        for task in tasks_to_update:
            undo_changes.append({
                "task_id": str(getattr(task, "id", "")),
                "deadline": getattr(task, "deadline", None),
                "status": getattr(task, "status", None),
            })

        self._last_action = {
            "type": "reschedule",
            "changes": undo_changes,
        }

        reply_lower = (
            command.reply_text.lower()
            if command.reply_text
            else ""
        )

        note_lower = (
            command.data.note.lower()
            if command.data.note
            else ""
        )

        full_text_context = reply_lower + " " + note_lower

        wants_distribution = any(
            word in full_text_context
            for word in (
                "распредел",
                "раскид",
                "разнес",
                "по времени",
            )
        )

        distribute_mode = len(tasks_to_update) > 1 and wants_distribution

        current_hour = 9
        current_minute = 0

        for task in tasks_to_update:
            old_date_obj = parse_task_date(task.deadline)

            if distribute_mode:
                merged_date = new_date_obj.replace(
                    hour=current_hour,
                    minute=current_minute,
                    second=0,
                    microsecond=0,
                )

                current_minute += 30

                if current_minute >= 60:
                    current_minute = 0
                    current_hour += 1

                    if current_hour > 18:
                        current_hour = 9

            else:
                # При точном выборе задачи через target_ids
                # используем дату и время, которые рассчитала Хрона.
                if target_ids:
                    merged_date = new_date_obj.replace(
                        second=0,
                        microsecond=0,
                    )
                elif old_date_obj:
                    # Старое поведение для массового переноса:
                    # меняем дату, но сохраняем исходное время задачи.
                    merged_date = new_date_obj.replace(
                        hour=old_date_obj.hour,
                        minute=old_date_obj.minute,
                        second=0,
                        microsecond=0,
                    )
                else:
                    merged_date = new_date_obj.replace(
                        hour=9,
                        minute=0,
                        second=0,
                        microsecond=0,
                    )

            task.deadline = merged_date

            if getattr(task, "status", "") in ("Время вышло", "В работе"):
                task.status = "Ожидание"

            self.task_repo.update(task)

        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass

        return True
        
    def _handle_undo(self, command: AthenaCommand) -> bool:
        """
        Отменяет последнее обратимое действие Хроны.

        Поддерживаемые действия:
        - reschedule
        - add_note
        - add_subtask
        """

        if not self._last_action:
            self.add_message_to_ui(
                "<i style='color:#f1c40f'>"
                "[⚠ Нет действия, которое можно отменить]"
                "</i>",
                False,
            )
            return False

        action = self._last_action
        action_type = action.get("type")

        # =========================================================
        # 1. ОТМЕНА ПЕРЕНОСА
        # =========================================================
        if action_type == "reschedule":

            changes = action.get("changes", [])
            restored_count = 0

            for change in changes:
                task_id = change.get("task_id")
                task = self._find_task_by_id(task_id)

                if not task:
                    continue

                task.deadline = change.get("deadline")
                task.status = change.get("status")

                self.task_repo.update(task)
                restored_count += 1

            if restored_count == 0:
                self._last_action = None

                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Не удалось восстановить задачи]"
                    "</i>",
                    False,
                )
                return False

            self._last_action = None

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                f"[↩ Хрона отменила перенос. "
                f"Восстановлено задач: {restored_count}]"
                "</i>",
                False,
            )

            return True

        # =========================================================
        # 2. ОТМЕНА ДОБАВЛЕНИЯ ЗАМЕТКИ
        # =========================================================
        if action_type == "add_note":

            task_id = action.get("task_id")
            task = self._find_task_by_id(task_id)

            if not task:
                self._last_action = None

                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Задача для отмены заметки не найдена]"
                    "</i>",
                    False,
                )
                return False

            task.notes = action.get("old_notes", "")
            self.task_repo.update(task)

            self._last_action = None

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                "[↩ Хрона отменила добавление последней заметки]"
                "</i>",
                False,
            )

            return True
            
            if action_type == "add_subtask_mass":

                changes = action.get("changes", [])
                restored_count = 0

                for change in changes:
                    task_id = change.get("task_id")
                    task = self._find_task_by_id(task_id)

                    if not task:
                        continue

                    task.subtasks = [
                        dict(item)
                        for item in change.get(
                            "old_subtasks",
                            [],
                        )
                    ]

                    self.task_repo.update(task)
                    restored_count += 1

                self._last_action = None

                if restored_count == 0:
                    self.add_message_to_ui(
                        "<i style='color:#e74c3c'>"
                        "[❌ Не удалось отменить массовое "
                        "добавление пунктов]"
                        "</i>",
                        False,
                    )
                    return False

                try:
                    from tabs.events import events
                    events.data_changed.emit()
                except ImportError:
                    pass

                self.add_message_to_ui(
                    "<i style='color:#2ecc71'>"
                    f"[↩ Хрона отменила массовое добавление "
                    f"пункта. Восстановлено задач: "
                    f"{restored_count}]"
                    "</i>",
                    False,
                )

                return True

        # =========================================================
        # 3. ОТМЕНА МАССОВОГО ДОБАВЛЕНИЯ ПУНКТА
        # =========================================================
        if action_type == "add_subtask_mass":

            changes = action.get("changes", [])
            restored_count = 0

            for change in changes:
                task_id = change.get("task_id")
                task = self._find_task_by_id(task_id)

                if not task:
                    continue

                task.subtasks = [
                    dict(item)
                    for item in change.get("old_subtasks", [])
                ]

                self.task_repo.update(task)
                restored_count += 1

            self._last_action = None

            if restored_count == 0:
                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Не удалось отменить массовое "
                    "добавление пунктов]"
                    "</i>",
                    False,
                )
                return False

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                f"[↩ Хрона отменила массовое добавление "
                f"пункта. Восстановлено задач: "
                f"{restored_count}]"
                "</i>",
                False,
            )

            return True


        # =========================================================
        # 3. ОТМЕНА ДОБАВЛЕНИЯ ПУНКТА
        # =========================================================
        if action_type == "add_subtask":

            task_id = action.get("task_id")
            task = self._find_task_by_id(task_id)

            if not task:
                self._last_action = None

                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Задача для отмены пункта не найдена]"
                    "</i>",
                    False,
                )
                return False

            task.subtasks = [
                dict(item)
                for item in action.get("old_subtasks", [])
            ]

            self.task_repo.update(task)

            self._last_action = None

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                "[↩ Хрона отменила добавление последнего пункта]"
                "</i>",
                False,
            )

            return True
            
        # =========================================================
        # 4. ОТМЕНА СОЗДАНИЯ ЗАДАЧИ
        # =========================================================
        if action_type == "create":

            task_id = action.get("task_id")
            task = self._find_task_by_id(task_id)

            if not task:
                self._last_action = None

                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Созданная задача уже не найдена]"
                    "</i>",
                    False,
                )
                return False

            self.task_repo.delete(task.id)
            self._last_action = None

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                f"[↩ Хрона отменила создание задачи "
                f"«{task.client} — {task.task}»]"
                "</i>",
                False,
            )

            return True
            
        # =========================================================
        # 5. ОТМЕНА УДАЛЕНИЯ
        # =========================================================
        if action_type == "delete":

            snapshots = action.get("tasks", [])

            if not snapshots:
                self._last_action = None

                self.add_message_to_ui(
                    "<i style='color:#e74c3c'>"
                    "[❌ Нет данных для восстановления удалённых задач]"
                    "</i>",
                    False,
                )
                return False

            restored_count = 0

            for snapshot in snapshots:
                try:
                    restored_task = Task(
                        **deepcopy(snapshot)
                    )

                    self.task_repo.add(restored_task)
                    restored_count += 1

                except Exception as e:
                    self.add_message_to_ui(
                        "<i style='color:#e74c3c'>"
                        f"[❌ Не удалось восстановить задачу: {e}]"
                        "</i>",
                        False,
                    )

            self._last_action = None

            if restored_count == 0:
                return False

            try:
                from tabs.events import events
                events.data_changed.emit()
            except ImportError:
                pass

            self.add_message_to_ui(
                "<i style='color:#2ecc71'>"
                f"[↩ Хрона восстановила удалённых задач: "
                f"{restored_count}]"
                "</i>",
                False,
            )

            return True

        # =========================================================
        # НЕПОДДЕРЖИВАЕМОЕ ДЕЙСТВИЕ
        # =========================================================
        self._last_action = None

        self.add_message_to_ui(
            "<i style='color:#f1c40f'>"
            "[⚠ Последнее действие пока нельзя отменить]"
            "</i>",
            False,
        )

        return False

    def _handle_add_note(self, command: AthenaCommand) -> bool:
        note_text = command.data.note

        if not note_text:
            return False

        t_task = None

        # =========================================================
        # 1. ОСНОВНОЙ ПУТЬ — ТОЧНЫЙ ID
        # =========================================================
        for task_id in getattr(command, "target_ids", []):
            t_task = self._find_task_by_id(task_id)
            if t_task:
                break

        # =========================================================
        # 2. FALLBACK — ПО КЛИЕНТУ
        # =========================================================
        if not t_task and command.data.client_name:
            t_task = self._find_task_by_client(
                command.data.client_name
            )

        if not t_task:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона не нашла задачу для добавления заметки]"
                "</i>",
                False,
            )
            return False
            
        # Сохраняем старое состояние для undo.
        old_notes = getattr(t_task, "notes", "")

        self._last_action = {
            "type": "add_note",
            "task_id": str(getattr(t_task, "id", "")),
            "old_notes": old_notes,
        }

        current_notes = old_notes
        prefix = "\n\n" if current_notes else ""

        time_str = datetime.now().strftime("%H:%M")


        t_task.notes = (
            f"{current_notes}"
            f"{prefix}"
            f"🤖 [Хрона {time_str}]: {note_text}"
        )

        self.task_repo.update(t_task)

        self.add_message_to_ui(
            f"<i style='color:#2ecc71'>"
            f"[⚡ Хрона добавила заметку для "
            f"«{t_task.client} — {t_task.task}»]"
            f"</i>",
            False,
        )
        return True

    def _handle_mass_add_subtask(
        self,
        command: AthenaCommand,
        target_ids: list[str],
        subtask_text: str,
    ) -> bool:
        """Добавляет один пункт во все переданные задачи."""

        changes = []
        added_count = 0
        duplicate_count = 0

        normalized_new = subtask_text.strip().lower()

        for task_id in target_ids:
            task = self._find_task_by_id(task_id)

            if not task:
                continue

            if getattr(task, "status", "") in (
                "Завершено",
                "Выполнено",
                "Архив",
            ):
                continue

            subtasks = getattr(task, "subtasks", None)

            if not isinstance(subtasks, list):
                subtasks = []

            already_exists = False

            for item in subtasks:
                if not isinstance(item, dict):
                    continue

                existing_text = str(
                    item.get("text", "")
                ).strip().lower()

                if existing_text == normalized_new:
                    already_exists = True
                    break

            if already_exists:
                duplicate_count += 1
                continue

            old_subtasks = [
                dict(item)
                for item in subtasks
                if isinstance(item, dict)
            ]

            subtasks.append(
                {
                    "text": subtask_text,
                    "done": False,
                }
            )

            task.subtasks = subtasks
            self.task_repo.update(task)

            changes.append(
                {
                    "task_id": str(
                        getattr(task, "id", "")
                    ),
                    "old_subtasks": old_subtasks,
                }
            )

            added_count += 1

        if not changes:
            self.add_message_to_ui(
                "<i style='color:#f1c40f'>"
                "[⚠ Пункт уже существует во всех "
                "подходящих задачах]"
                "</i>",
                False,
            )
            return False

        self._last_action = {
            "type": "add_subtask_mass",
            "changes": changes,
        }

        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass

        message = (
            f"[⚡ Хрона добавила пункт «{subtask_text}» "
            f"в {added_count} задач"
            f"{'у' if added_count == 1 else ''}]"
        )

        if duplicate_count:
            message += (
                f" Пропущено без изменений: "
                f"{duplicate_count}."
            )

        self.add_message_to_ui(
            f"<i style='color:#2ecc71'>{message}</i>",
            False,
        )

        return True


    def _handle_add_subtask(self, command: AthenaCommand) -> bool:
        """
        Добавляет новый пункт в чек-лист существующей задачи.

        Основной путь:
            target_ids -> точная задача

        Fallback:
            client_name -> поиск по клиенту
        """
        subtask_text = (
            command.data.task_text.strip()
            if command.data.task_text
            else ""
        )

        if not subtask_text:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона не указала текст нового пункта]"
                "</i>",
                False,
            )
            return False

        target_ids = [
            str(task_id).strip()
            for task_id in getattr(command, "target_ids", [])
            if str(task_id).strip()
        ]

        if len(target_ids) > 1:
            return self._handle_mass_add_subtask(
                command,
                target_ids,
                subtask_text,
            )

        task = None

        # =========================================================
        # 1. ОСНОВНОЙ ПУТЬ — ТОЧНЫЙ ID
        # =========================================================
        for task_id in getattr(command, "target_ids", []):
            task = self._find_task_by_id(task_id)

            if task:
                break

        # =========================================================
        # 2. FALLBACK — ПО КЛИЕНТУ
        # =========================================================
        if not task and command.data.client_name:
            task = self._find_task_by_client(
                command.data.client_name
            )

        if not task:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона не нашла задачу для добавления пункта]"
                "</i>",
                False,
            )
            return False

        # =========================================================
        # 3. Получаем существующий список подзадач
        # =========================================================
        subtasks = getattr(task, "subtasks", None)

        if not isinstance(subtasks, list):
            subtasks = []

        # =========================================================
        # 4. Не добавляем точный дубль
        # =========================================================
        normalized_new = subtask_text.strip().lower()

        for item in subtasks:
            if isinstance(item, dict):
                existing_text = str(
                    item.get("text", "")
                ).strip().lower()

                if existing_text == normalized_new:
                    self.add_message_to_ui(
                        "<i style='color:#f1c40f'>"
                        f"[⚠ Этот пункт уже существует в задаче "
                        f"«{task.client} — {task.task}»]"
                        "</i>",
                        False,
                    )
                    return False

        # =========================================================
        # 5. Добавляем новый пункт
        # =========================================================
        
        # Сохраняем старый чек-лист для undo.
        old_subtasks = [dict(item) for item in subtasks if isinstance(item, dict)]

        self._last_action = {
            "type": "add_subtask",
            "task_id": str(getattr(task, "id", "")),
            "old_subtasks": old_subtasks,
        }
        
        subtasks.append(
            {
                "text": subtask_text,
                "done": False,
            }
        )

        task.subtasks = subtasks
        self.task_repo.update(task)

        # =========================================================
        # 6. Обновляем интерфейс
        # =========================================================
        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass

        self.add_message_to_ui(
            "<i style='color:#2ecc71'>"
            f"[⚡ Хрона добавила пункт "
            f"«{subtask_text}» в задачу "
            f"«{task.client} — {task.task}»]"
            "</i>",
            False,
        )

        return True

    def _handle_merge(self, command: AthenaCommand) -> bool:
        if len(command.targets) < 2:
            self.add_message_to_ui("<i style='color:#e74c3c'>[❌ Ошибка ИИ: нужно минимум 2 клиента для объединения]</i>", False)
            return False
            
        # Pydantic: обращаемся через точку
        final_client_name = command.data.client_name or command.targets[0]

        task1 = self._find_task_by_client(command.targets[0])
        task2 = self._find_task_by_client(command.targets[1])
        
        if task1 and task2 and task1 != task2:
            # Сливаем данные второй задачи в первую
            task1.client = final_client_name
            
            notes1 = getattr(task1, 'notes', '')
            notes2 = getattr(task2, 'notes', '')
            if notes2:
                prefix = "\n\n" if notes1 else ""
                task1.notes = f"{notes1}{prefix}📦 [Перенесено из дубля]: {notes2}"
                
            sub1 = getattr(task1, 'subtasks', []) or []
            sub2 = getattr(task2, 'subtasks', []) or []
            if sub2:
                task1.subtasks = sub1 + sub2

            self.task_repo.update(task1)
            
            # Удаляем вторую задачу, вызывая событие UI (чтобы она исчезла из списков)
            if self.action_delete_task_emit:
                self.action_delete_task_emit(task2)
                
            self.add_message_to_ui(f"<i style='color:#2ecc71'>[⚡ Хрона слила дубли в одну карточку: «{final_client_name}»]</i>", False)
            return True
        else:
            self.add_message_to_ui(f"<i style='color:#e74c3c'>[❌ Хрона не смогла найти обе карточки для объединения]</i>", False)
            return False
    
    def _handle_delete(self, command: AthenaCommand) -> bool:
        deleted_tasks = []

        # =========================================================
        # 1. ОСНОВНОЙ ПУТЬ — ТОЧНЫЕ ID
        # =========================================================
        target_ids = [
            str(task_id).strip()
            for task_id in getattr(command, "target_ids", [])
            if str(task_id).strip()
        ]

        for task_id in target_ids:
            task = self._find_task_by_id(task_id)

            if task and hasattr(task, "id"):
                deleted_tasks.append(task)

        # =========================================================
        # 2. FALLBACK — ПО КЛИЕНТУ
        # =========================================================
        if not deleted_tasks:
            targets = list(command.targets)

            if not targets and command.data.client_name:
                targets = [command.data.client_name]

            for target in targets:
                target_lower = str(target).strip().lower()

                tasks_to_delete = [
                    t
                    for t in self.task_repo.get_all()
                    if getattr(t, "client", "").strip().lower()
                    == target_lower
                ]

                for task in tasks_to_delete:
                    if task not in deleted_tasks:
                        deleted_tasks.append(task)

        if not deleted_tasks:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона не нашла задачу для удаления]"
                "</i>",
                False,
            )
            return False

        # =========================================================
        # СОХРАНЯЕМ ПОЛНЫЙ СНИМОК ДЛЯ UNDO
        # =========================================================
        snapshots = []

        for task in deleted_tasks:
            snapshots.append(
                deepcopy(vars(task))
            )

        self._last_action = {
            "type": "delete",
            "tasks": snapshots,
        }

        # =========================================================
        # УДАЛЯЕМ ЗАДАЧИ
        # =========================================================
        for task in deleted_tasks:
            self.task_repo.delete(task.id)

        try:
            from tabs.events import events
            events.data_changed.emit()
        except ImportError:
            pass

        self.add_message_to_ui(
            "<i style='color:#2ecc71'>"
            f"[⚡ Хрона удалила задач: {len(deleted_tasks)}]"
            "</i>",
            False,
        )

        return True
    
    def _handle_ui_action(self, command: AthenaCommand) -> bool:
        """
        Выполняет start/success/archive/screenshot.

        Возвращает True, только если:
        - цель была найдена;
        - действие действительно привело к ожидаемому состоянию.
        """
        from tabs.events import events

        event_map = {
            "start": events.action_start_work,
            "success": events.action_mark_success,
            "archive": events.action_complete_task,
            "screenshot": events.action_screenshot,
        }

        event_signal = event_map.get(command.action)

        if not event_signal:
            self.add_message_to_ui(
                f"<i style='color:#e74c3c'>"
                f"[❌ Хрона: неизвестное действие «{command.action}»]"
                f"</i>",
                False,
            )
            return False

        if not command.targets and not getattr(command, "target_ids", []):
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона: не указана задача для выполнения команды]"
                "</i>",
                False,
            )
            return False

        success_count = 0
        failed_targets = []

        tasks = []

        # ---------------------------------------------------------
        # 1. Основной путь — точные task_id
        # ---------------------------------------------------------
        for task_id in getattr(command, "target_ids", []):
            task = self._find_task_by_id(task_id)

            if task and task not in tasks:
                tasks.append(task)

        # ---------------------------------------------------------
        # 2. Обратная совместимость — поиск по клиенту
        # ---------------------------------------------------------
        if not tasks:
            for target in command.targets:
                task = self._find_task_by_client(target)

                if task and task not in tasks:
                    tasks.append(task)

        # ---------------------------------------------------------
        # 3. Нет цели
        # ---------------------------------------------------------
        if not tasks:
            self.add_message_to_ui(
                "<i style='color:#e74c3c'>"
                "[❌ Хрона: подходящая задача не найдена]"
                "</i>",
                False,
            )
            return False

        success_count = 0

        for task in tasks:
            try:
                event_signal.emit(task)
                success_count += 1
            except Exception as e:
                self.add_message_to_ui(
                    f"<i style='color:#e74c3c'>"
                    f"[❌ Ошибка выполнения для "
                    f"«{getattr(task, 'task', 'задача')}»: {e}]"
                    f"</i>",
                    False,
                )

        return success_count > 0