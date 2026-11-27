#services.py

import base64
import urllib.request
import os
import sys
import subprocess
import json
import calendar
import hashlib
from datetime import datetime, timedelta, timezone
from tabs.logger import log


class SettingsService:
    def __init__(self, settings_file):
        self.settings_file = settings_file
        # Дефолтные настройки программы
        self.default_settings = {
            "tz_offset": 3,
            "sound_type": "system",
            "sound_path": "",
            "screenshots_dir": "",
            "show_exit_warning": True,
            "current_theme": "dark_fantasy",
            "window_geometry": "",
            "window_state": "",
            "mini_geometry": "",
            "mini_player_style": "circular",
            "volume_level": 100,
            "supabase_url": "",
            "supabase_key": "",
            "cloud_type_idx": 0,
            "auto_backup": False,
            "dev_mode": False,
            "beta_channel": False
        }

    def load(self):
        if not os.path.exists(self.settings_file):
            return self.default_settings.copy()
        with open(self.settings_file, 'r', encoding='utf-8') as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise ValueError('Настройки должны быть объектом JSON; перезапись запрещена')
        merged = {**self.default_settings, **data}
        if merged.get('beta_channel') is None:
            merged['beta_channel'] = False  # Missing legacy checkbox wrote JSON null.
        return merged

    def save(self, settings_dict):
        if not isinstance(settings_dict, dict):
            raise ValueError('Settings payload must be a dictionary')
        # Merge retained V4/future keys before atomic replacement.
        previous = self.load()
        previous.update(settings_dict)
        import tempfile
        folder = os.path.dirname(os.path.abspath(self.settings_file))
        fd, temporary = tempfile.mkstemp(prefix='.tt-settings-', suffix='.tmp', dir=folder)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(previous, stream, ensure_ascii=False, indent=4)
                stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary, self.settings_file)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return True

class ModelDownloadService:
    MODELS = {
        "lite": {
            "filename": "Qwen3-0.6B-Q4_0.gguf",
            "url": "https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q4_0.gguf",
            "sha256": "da2572f16c06133561ce56accaa822216f2391ef4d37fba427801cd6736417d4",
        },
        "full": {
            "filename": "Qwen3-1.7B-Q4_K_M.gguf",
            "url": "https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q4_K_M.gguf",
            "sha256": "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5",
        },
    }

    def __init__(self, app_dir):
        self.app_dir = app_dir
        self.models_dir = os.path.join(app_dir, "models")
        os.makedirs(self.models_dir, exist_ok=True)

    def get_model_path(self, profile):
        if profile not in self.MODELS:
            raise ValueError(f"Неизвестный профиль модели: {profile}")

        return os.path.join(
            self.models_dir,
            self.MODELS[profile]["filename"]
        )

    def is_model_installed(self, profile):
        path = self.get_model_path(profile)
        return os.path.isfile(path) and os.path.getsize(path) > 0

    def download_model(self, profile, progress_callback=None):
        if profile not in self.MODELS:
            raise ValueError(f"Неизвестный профиль модели: {profile}")

        if self.is_model_installed(profile):
            return self.get_model_path(profile)

        model = self.MODELS[profile]
        model_path = self.get_model_path(profile)
        temp_path = model_path + ".part"

        request = urllib.request.Request(
            model["url"],
            headers={
                "User-Agent": "TaskTimer-App",
            },
            method="GET",
        )

        sha256 = hashlib.sha256()
        downloaded = 0

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                total_size = int(response.headers.get("Content-Length") or 0)

                with open(temp_path, "wb") as file:
                    while True:
                        chunk = response.read(4 * 1024 * 1024)

                        if not chunk:
                            break

                        file.write(chunk)
                        sha256.update(chunk)
                        downloaded += len(chunk)

                        if progress_callback:
                            progress_callback(downloaded, total_size)

            actual_sha256 = sha256.hexdigest().lower()

            if actual_sha256 != model["sha256"]:
                raise RuntimeError(
                    f"Проверка модели не пройдена.\n"
                    f"Ожидался SHA-256: {model['sha256']}\n"
                    f"Получен: {actual_sha256}"
                )

            os.replace(temp_path, model_path)

            return model_path

        except Exception:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass

            raise

class TaskService:
    @staticmethod
    def start_timer(task):
        if not task.active_since:
            task.active_since = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            from tabs.time_service import register_active_clock
            register_active_clock(task, initial_elapsed=0)

    @staticmethod
    def stop_timer(task):
        if task.active_since:
            from tabs.time_service import active_session_seconds, forget_active_clock
            diff_seconds = active_session_seconds(task)
            if diff_seconds is None:
                start_dt = datetime.fromisoformat(task.active_since)
                if start_dt.tzinfo is not None:
                    start_dt = start_dt.astimezone().replace(tzinfo=None)
                diff_seconds = max(0,int((datetime.now()-start_dt).total_seconds()))
            task.time_spent += diff_seconds
            forget_active_clock(task)
            task.active_since = ''

    @staticmethod
    def start_work(task, tz_offset: int):
        """Переводит задачу в работу, сохраняя согласованное время текущего цикла."""
        from tabs.time_service import get_timezone
        current_tz = get_timezone(tz_offset)
        current_dt = datetime.now(current_tz)

        # Сохраняем согласованное время текущего цикла отдельно.
        if getattr(task, "agreed_deadline", None) is None:
            task.agreed_deadline = getattr(task, "deadline", None)

        old_dt = getattr(task, "agreed_deadline", None) or getattr(task, "deadline", None)

        old_dt_str = (
            old_dt.strftime("%d.%m.%Y %H:%M")
            if isinstance(old_dt, datetime)
            else ""
        )

        task.status = "В работе"

        # Runtime-время сохраняем как раньше.
        task.deadline = current_dt.replace(tzinfo=None)

        TaskService.start_timer(task)

        new_dt_str = task.deadline.strftime("%d.%m.%Y %H:%M")

        task.history.append(
            TaskService.generate_history_log(
                f"Взято в работу. Дедлайн изменен с {old_dt_str} на {new_dt_str}"
            )
        )

    @staticmethod
    def mark_success(task):
        """Завершает активный этап задачи, списывает время и переносит дедлайн на месяц."""
        from tabs.utils import format_time_spent
        
        TaskService.stop_timer(task)
        
        spent_seconds = getattr(task, 'time_spent', 0)
        spent_str = f" [Затрачено: {format_time_spent(spent_seconds)}]" if spent_seconds > 0 else ""
        if spent_seconds > 0:
            task.time_spent = 0
            
        cycle_deadline = ( getattr(task, "agreed_deadline", None) or getattr(task, "deadline", None))

        old_date_str = (cycle_deadline.strftime("%d.%m.%Y %H:%M") if isinstance(cycle_deadline, datetime) else task.deadline.strftime("%d.%m.%Y %H:%M"))
        
        # Сохраняем дату фактически завершённого этапа.
        # Задача после "Успешно" вернётся в "Ожидание",
        # поэтому completed_dates является источником истории этапов.
        if not hasattr(task, "completed_dates") or not isinstance(task.completed_dates, list):
            task.completed_dates = []

        if old_date_str.split()[0] not in task.completed_dates:
            task.completed_dates.append(old_date_str.split()[0])
            
        
        
        # Безусловный перенос на месяц вперед
        next_date_str = TaskService.calculate_next_month_date(cycle_deadline.strftime("%d.%m.%Y"))

        next_dt = datetime.strptime(f"{next_date_str} {cycle_deadline.strftime('%H:%M')}", "%d.%m.%Y %H:%M")

        task.deadline = next_dt
        task.agreed_deadline = next_dt
        
        # Обязательно возвращаем в статус Ожидания, чтобы интерфейс разблокировал кнопки
        task.status = "Ожидание" 
            
        new_date_str = task.deadline.strftime("%d.%m.%Y %H:%M")
        task.history.append(TaskService.generate_history_log(
            f"Этап завершен{spent_str}. Авто-перенос дедлайна с {old_date_str} на {new_date_str}"
        ))
        
        

    @staticmethod
    def calculate_next_month_date(date_str):
        """Безопасно прибавляет 1 месяц к дате с учетом выходных (перенос на пятницу)"""
        import calendar
        from datetime import timedelta
        
        try:
            dt = datetime.strptime(date_str, "%d.%m.%Y")
            if dt.month == 12:
                new_year = dt.year + 1
                new_month = 1
            else:
                new_year = dt.year
                new_month = dt.month + 1
                
            # Узнаем, сколько максимум дней в следующем месяце
            _, last_day = calendar.monthrange(new_year, new_month)
            
            # Берем текущий день, но не больше, чем дней в новом месяце
            new_day = min(dt.day, last_day)
            
            next_dt = dt.replace(year=new_year, month=new_month, day=new_day)
            
            # --- ПРОВЕРКА НА ВЫХОДНЫЕ ---
            # weekday() возвращает 5 для субботы и 6 для воскресенья
            if next_dt.weekday() == 5:    # Если выпадает на субботу
                next_dt -= timedelta(days=1) # Откатываем на 1 день назад (на пятницу)
            elif next_dt.weekday() == 6:  # Если выпадает на воскресенье
                next_dt -= timedelta(days=2) # Откатываем на 2 дня назад (на пятницу)
                
            return next_dt.strftime("%d.%m.%Y")
        except ValueError:
            return date_str

    @staticmethod
    def generate_history_log(message):
        """Генерирует стандартизированный объект события истории."""
        from tabs.models import HistoryEvent
        from datetime import datetime
        return HistoryEvent(
            timestamp=datetime.now(),
            action=message,
            details=""
        )
    @staticmethod
    def generate_history_html(task) -> str:
        history = getattr(task, "history", [])

        rows = []

        for h in history:
            if hasattr(h, "timestamp") and hasattr(h, "action"):
                time_text = (
                    h.timestamp.strftime("%H:%M")
                    if isinstance(h.timestamp, datetime)
                    else str(h.timestamp)
                )
                action_text = str(h.action)
            else:
                time_text = ""
                action_text = str(h)

            lower = action_text.lower()

            if "создан" in lower or "старт" in lower or "завершен" in lower or "успешн" in lower:
                icon, color = "✓", "#35e68a"
            elif "работу" in lower or "таймер" in lower:
                icon, color = "▶", "#229dff"
            elif "перенос" in lower or "отложен" in lower:
                icon, color = "↗", "#f1c40f"
            elif "скриншот" in lower or "файл" in lower:
                icon, color = "▣", "#e67e22"
            elif "просроч" in lower or "ошибк" in lower or "вышло" in lower:
                icon, color = "!", "#ff5f6d"
            else:
                icon, color = "•", "#7f9ab8"

            rows.append(f"""
                <tr>
                    <td width="60"
                        style="color:#6f89a8; font-size:11px; padding:7px 8px;
                               border-bottom:1px solid rgba(80,120,160,0.16);">
                        {time_text}
                    </td>
                    <td width="28"
                        style="color:{color}; font-size:14px; font-weight:bold;
                               text-align:center; border-bottom:1px solid rgba(80,120,160,0.16);">
                        {icon}
                    </td>
                    <td style="color:#dce8f5; font-size:12px; padding:7px 8px;
                               border-bottom:1px solid rgba(80,120,160,0.16);">
                        {action_text}
                    </td>
                </tr>
            """)

        if not rows:
            return """
            <div style="color:#617894; font-size:12px; padding:12px;">
                История изменений пуста
            </div>
            """

        return f"""
        <table width="100%" cellspacing="0" cellpadding="0"
               style="font-family:'Segoe UI'; border-collapse:collapse;">
            {''.join(rows)}
        </table>
        """
    @staticmethod
    def complete_task(task):
        """Окончательно закрывает задачу и отправляет её в архив."""
        previous_status = getattr(task, "status", "")

        TaskService.stop_timer(task)
        task.status = "Завершено"

        if previous_status == "Ожидание":
            history_text = "Задача отменена и отправлена в архив"
        elif previous_status == "В работе":
            history_text = "Задача завершена и отправлена в архив"
        elif previous_status == "Время вышло":
            history_text = "Задача закрыта и отправлена в архив"
        else:
            history_text = "Задача отправлена в архив"

        task.history.append(
            TaskService.generate_history_log(history_text)
        )

    @staticmethod
    def reschedule_task(task, new_dt):
        """Переносит задачу на новую дату и время, корректно списывая время."""
        from tabs.utils import format_time_spent
        
        TaskService.stop_timer(task)
        
        spent_seconds = getattr(task, 'time_spent', 0)
        spent_str = f" [Затрачено: {format_time_spent(spent_seconds)}]" if spent_seconds > 0 else ""
        if spent_seconds > 0:
            task.time_spent = 0
            
        old_dt_str = task.deadline.strftime("%d.%m.%Y %H:%M")
        
        # Обновляем данные
        task.deadline = new_dt
        task.agreed_deadline = new_dt
        task.status = "Ожидание"
        
        new_dt_str = task.deadline.strftime("%d.%m.%Y %H:%M")
        task.history.append(TaskService.generate_history_log(
            f"Перенос вручную{spent_str}: с {old_dt_str} на {new_dt_str}"
        ))
    
    @staticmethod
    def get_tasks_for_date(tasks, selected_date_str):
        """Единый алгоритм фильтрации задач для календарей"""
        from tabs.utils import extract_spent_time_from_history, format_time_spent
        from datetime import datetime
        
        result = []
        for data in tasks:
            task_date = data.deadline.strftime("%d.%m.%Y") if hasattr(data, 'deadline') and data.deadline else ""
            completed_dates = getattr(data, "completed_dates", [])
            
            is_current = (task_date == selected_date_str)
            is_history = (selected_date_str in completed_dates)
            
            history_logs = getattr(data, "history", [])
            spent_per_date = extract_spent_time_from_history(history_logs, task_date)
            history_time_str = spent_per_date.get(selected_date_str, "")
            
            has_activity_today = False
            for h in history_logs:
                log_text = h.action if hasattr(h, 'action') else str(h)
                ts_str = h.timestamp.strftime("%d.%m.%Y") if hasattr(h, 'timestamp') and isinstance(h.timestamp, datetime) else task_date
                if ts_str == selected_date_str and any(w in log_text.lower() for w in ["завершен", "успешн", "выполнен", "затрачено"]):
                    has_activity_today = True
                    break
                    
            if is_current or is_history or has_activity_today:
                raw_status = getattr(data, "status", "Ожидание")
                if is_current and raw_status not in ("Успешно", "Завершено", "Выполнено"):
                    status = raw_status
                else:
                    status = f"Архив: {raw_status}" if raw_status in ("Успешно", "Завершено", "Выполнено") else "Архив: Выполнено"
                    
                if is_current and raw_status in ("Успешно", "Завершено", "Выполнено"):
                    status = raw_status
                    
                if history_time_str:
                    spent_str = f" | ⏱ {history_time_str}"
                else:
                    spent_seconds = getattr(data, 'time_spent', 0)
                    spent_str = f" | ⏱ {format_time_spent(spent_seconds)}" if spent_seconds > 0 else " | ⏱ 0м"
                    
                task_time = data.deadline.strftime("%H:%M") if hasattr(data, 'deadline') and data.deadline else ""
                
                result.append({
                    "id": getattr(data, 'id', None),
                    "status": status,
                    "time": task_time,
                    "client": getattr(data, 'client', ''),
                    "desc": getattr(data, 'task', ''),
                    "spent_str": spent_str
                })
        return result
        
    

class UpdateService:
    def __init__(self, app_dir):
        self.app_dir = app_dir

    def perform_update(self, download_url):
        """Скачивает инсталлятор новой версии и запускает его через bat-файл для авторестарта."""
        import urllib.request
        import subprocess
        import os
        import sys
        
        setup_path = os.path.join(self.app_dir, "TaskTimer_Setup_Update.exe")
        
        # 1. Скачиваем инсталлятор
        urllib.request.urlretrieve(download_url, setup_path)
        
        # 2. Узнаем путь к нашему текущему .exe файлу (чтобы знать, что запускать после обновы)
        current_exe = sys.executable 
        
        # 3. Создаем временный bat-файл
        bat_path = os.path.join(self.app_dir, "updater.bat")
        
        # Скрипт: ждет завершения установки -> запускает программу -> удаляет сам себя
        bat_content = f"""@echo off
echo Обновление TaskTimer... Пожалуйста, подождите.
start /wait "" "{setup_path}" /VERYSILENT /SUPPRESSMSGBOXES /FORCECLOSEAPPLICATIONS
start "" "{current_exe}"
del "%~f0"
"""
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        
        # 4. Запускаем наш bat-файл в новом окне и спокойно закрываем программу
        subprocess.Popen(bat_path, shell=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
        
        
    
