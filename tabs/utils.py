# --- КОНФИГУРАЦИЯ ПРИЛОЖЕНИЯ ---
GITHUB_API_URL = "https://api.github.com/repos/mrTomny/TaskTimer/releases/latest"
GITHUB_ISSUES_URL = "https://github.com/mrTomny/TaskTimer/issues/new"
# -------------------------------


import os
import ctypes
import sys
if sys.platform == "win32":
    import winsound
else:
    winsound = None
import re
import json
import urllib.request
import urllib.error
import webbrowser

from datetime import datetime, timezone, timedelta


from PyQt6.QtCore import Qt, QRect, QPoint, QThread, pyqtSignal, QTimer, QRectF, QSize, QPointF
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QFont, QFontMetrics, QPolygonF, QPen, QBrush, QPainterPath
from PyQt6.QtWidgets import QWidget, QApplication, QFileDialog, QVBoxLayout, QLabel, QPushButton
from tabs.models import Task, HistoryEvent
from tabs.components import SnippingWidget
import logging
log = logging.getLogger("TaskTimer")

def calculate_dynamic_time(task, tz_offset):
    """
    Совместимый фасад над tabs.time_service.

    Основная логика расчёта времени находится в time_service.py.
    Старые модули проекта продолжают обращаться к utils.py
    без изменения своего API.
    """
    from tabs.time_service import (
        calculate_dynamic_time as _service_calculate_dynamic_time
    )

    return _service_calculate_dynamic_time(task, tz_offset)

def get_app_dir() -> str:
    """Возвращает базовую директорию для хранения логов, БД и настроек программы."""
    # --test получает собственный профиль, изолированный от рабочих задач,
    # настроек, журналов, памяти Хроны и скачанных моделей.
    # Имя каталога не меняется между тестовыми запусками.
    import sys
    from unified_v4.profile_mode import session_active, selected
    if session_active():
        spec=selected();app_dir=str(spec.verify());os.makedirs(app_dir,exist_ok=True);return app_dir
    profile_name = 'TaskTimer_TestSandbox' if '--test' in sys.argv else 'TaskTimer'
    app_dir = os.path.join(os.getenv('APPDATA'), profile_name)
    os.makedirs(app_dir, exist_ok=True)
    return app_dir



        
        
def extract_spent_time_from_history(history_logs, fallback_date_str=""):
    """
    Парсит историю задачи и возвращает словарь дат и затраченного времени:
    {'ДД.ММ.ГГГГ': '1ч 30м'}
    """
    spent_per_date = {}
    for h in history_logs:
        log_text = h.action if hasattr(h, 'action') else str(h)
        
        if "Затрачено:" in log_text:
            match_time = re.search(r'Затрачено:\s*([\dчм\s]+)', log_text)
            if match_time:
                t_str = match_time.group(1).strip()
                
                # Пытаемся достать дату из объекта
                if hasattr(h, 'timestamp') and isinstance(h.timestamp, datetime):
                    d_str = h.timestamp.strftime("%d.%m.%Y")
                else:
                    # Если даты в объекте нет, ищем её в тексте лога
                    match_date = re.search(r'(\d{2}\.\d{2}\.\d{4})', log_text)
                    d_str = match_date.group(1) if match_date else fallback_date_str
                
                if d_str:
                    spent_per_date[d_str] = t_str
                    
    return spent_per_date


class UpdateCheckerThread(QThread):
    update_found = pyqtSignal(str, str)
    # Добавляем новый сигнал для передачи ошибки в интерфейс
    network_error = pyqtSignal(str) 
    
    def __init__(self, current_version, is_beta_channel=False):
        super().__init__()
        self.current_version = current_version
        self.is_beta_channel = is_beta_channel
        
    def run(self):
        try:
            # Бета-канал сканирует весь список релизов (включая pre-release), стабильный — только /releases/latest
            if self.is_beta_channel:
                url = "https://api.github.com/repos/mrTomny/TaskTimer/releases"
            else:
                url = "https://api.github.com/repos/mrTomny/TaskTimer/releases/latest"
                
            req = urllib.request.Request(url, headers={'User-Agent': 'TaskTimer-App'})
            # Увеличиваем таймаут, чтобы не отваливалось сразу
            with urllib.request.urlopen(req, timeout=7) as response:
                data = json.loads(response.read().decode())
                
            # Если это бета, выбираем самый свежий релиз из списка
            if self.is_beta_channel and isinstance(data, list) and len(data) > 0:
                release_data = data[0]
            else:
                release_data = data
                
            tag_name = release_data.get("tag_name", "")
            latest_version = tag_name.lstrip('vV')
            current_clean = str(self.current_version).lstrip('vV')
            
            if latest_version and latest_version != current_clean:
                download_url = next((asset.get("browser_download_url") for asset in release_data.get("assets", []) if asset.get("name", "").endswith(".exe")), None)
                if download_url:
                    self.update_found.emit(tag_name, download_url)
                    
        except urllib.error.URLError as e:
            # Отлавливаем WinError 10060 и таймауты
            self.network_error.emit("timeout")
        except Exception as e: 
            # Отлавливаем прочие непредвиденные ошибки
            self.network_error.emit(str(e))


def format_time_spent(total_seconds):
    """
    Совместимый фасад над tabs.time_service.

    Само форматирование выполняется в time_service.py.
    """
    from tabs.time_service import (
        format_time_spent as _service_format_time_spent
    )

    return _service_format_time_spent(total_seconds)

class NotificationService:
    """Глобальный сервис для воспроизведения звуков и отправки уведомлений из любого места программы"""
    
    _sound_owner = None

    @classmethod
    def play_sound(cls, sound_type, sound_path, loop=False, base_path="", volume=100, *, owner=None):
        cls.stop_sound()
        cls._sound_owner = owner
        if winsound is None:
            QApplication.beep()
            return
        play_path = None
        if sound_type == "custom" and os.path.exists(sound_path): 
            play_path = sound_path
        elif sound_type.startswith("preset_"):
            preset_map = {"preset_gong": "gong.wav", "preset_bell": "bell.wav", "preset_retro": "retro.wav"}
            play_path = os.path.join(base_path, "assets", preset_map.get(sound_type, "gong.wav"))

        if play_path and os.path.exists(play_path):
            play_path = os.path.normpath(play_path)
            
            if play_path.lower().endswith(".mp3"):
                ctypes.windll.winmm.mciSendStringW("close CustomAlert", None, 0, None)
                ctypes.windll.winmm.mciSendStringW(f'open "{play_path}" alias CustomAlert', None, 0, None)
                
                mci_vol = int((volume / 100) * 1000)
                ctypes.windll.winmm.mciSendStringW(f"setaudio CustomAlert volume to {mci_vol}", None, 0, None)
                
                ctypes.windll.winmm.mciSendStringW(f"play CustomAlert {'repeat' if loop else ''}", None, 0, None)
            else:
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if loop: flags |= winsound.SND_LOOP
                winsound.PlaySound(play_path, flags)
        else:
            flags = winsound.SND_ALIAS | winsound.SND_ASYNC
            if loop: flags |= winsound.SND_LOOP
            winsound.PlaySound("SystemAsterisk", flags)

    @classmethod
    def stop_owned_sound(cls, owner):
        """Do not stop a newer notification that replaced this owner."""
        if owner is not None and cls._sound_owner is owner:
            cls.stop_sound()

    @classmethod
    def stop_sound(cls):
        cls._sound_owner = None
        if winsound is None:
            return
        ctypes.windll.winmm.mciSendStringW("stop CustomAlert", None, 0, None)
        ctypes.windll.winmm.mciSendStringW("close CustomAlert", None, 0, None)
        try: 
            winsound.PlaySound(None, 0)
        except: 
            pass

    @classmethod
    def show_windows_toast(cls, title, message):
        """Отправляет нативное Push-уведомление Windows через скрытый вызов PowerShell"""
        import subprocess
        
        # Экранируем спецсимволы для безопасной передачи в скрипт
        safe_title = title.replace("'", "''").replace('"', '""')
        safe_message = message.replace("'", "''").replace('"', '""')
        
        ps_script = f"""
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
        [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null
        $template = @"
        <toast>
            <visual>
                <binding template='ToastText02'>
                    <text id='1'>{safe_title}</text>
                    <text id='2'>{safe_message}</text>
                </binding>
            </visual>
        </toast>
        "@
        $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
        $xml.LoadXml($template)
        $toast = New-Object Windows.UI.Notifications.ToastNotification $xml
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("TaskTimer").Show($toast)
        """
        
        try:
            # Запускаем процесс невидимо (без мелькания черного окна консоли)
            subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script], 
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        except Exception as e:
            log.error(f"Ошибка отправки Windows Toast: {e}")

class ScreenshotService:
    """Глобальный сервис для работы со скриншотами"""
    _snipper = None
    
    @classmethod
    def take_screenshot(cls, client_name, screenshots_dir, callback_fn):
        # SnippingWidget должен быть доступен в этой области видимости
        cls._snipper = SnippingWidget(client_name, screenshots_dir, callback_fn)
        cls._snipper.show()

def calculate_countdown_status(deadline_dt, current_time):
    """
    Совместимый фасад над tabs.time_service.
    Старые интерфейсы продолжают импортировать функцию
    из utils.py, но сам расчёт находится в time_service.py.
    """
    from tabs.time_service import (
        calculate_countdown_status as _service_calculate_countdown_status
    )

    return _service_calculate_countdown_status(
        deadline_dt,
        current_time
    )