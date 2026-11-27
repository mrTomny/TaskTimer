"""Standalone V4 window host: shared TaskTimer services and lifecycle."""

import traceback
import sys
from unified_v4.profile_mode import working as _working_profile
if "--test" not in sys.argv and not _working_profile():
    raise RuntimeError("DEV core requires the isolated V4 TEST launcher")
import json
import os
import shutil
import calendar
import ctypes
import re
import csv
import urllib.request
import subprocess
import uuid
import webbrowser
import sqlite3
import base64
from datetime import datetime, timezone, timedelta
from tabs.Backup import LocalBackupManager, SupabaseProvider, WebDAVProvider, CloudBackupWorker
from tabs.cloud_state import CloudStateManager, CloudStateError
from tabs.cloud_manager import TaskTimerCloudManager, TaskTimerCloudError
from tabs.dialogs import DateRangeDialog, CustomToast, RescheduleDialog, BugReportDialog
from tabs.themes import get_theme_palette, create_checkmark_image, get_stylesheet, get_tag_colors
from tabs.database import DatabaseManager
from tabs.calculator import CalculatorWindow
# Чистые утилиты и сервисы
from tabs.utils import (UpdateCheckerThread, format_time_spent, calculate_dynamic_time,
                        NotificationService, ScreenshotService, calculate_countdown_status, extract_spent_time_from_history, get_app_dir)

# Графические компоненты
from tabs.components import SnippingWidget, CircularMiniPlayer, HourglassMiniPlayer, SquareMiniPlayer
from tabs.logger import log
from tabs.services import UpdateService, SettingsService, TaskService
from tabs.models import Task, HistoryEvent
from tabs.repository import TaskRepository

from tabs.events import events, REGISTERED_WORKSPACES
from .resources import get_resource_path
from tabs.controller import AppController

from PyQt6.QtWidgets import (QApplication, QMainWindow, QDialog, QMessageBox, 
                             QFileDialog, QCheckBox, QSystemTrayIcon, QStackedWidget, QMenu,QWidget)
from PyQt6.QtCore import Qt, QTimer, QRect, QByteArray, QUrl
from PyQt6.QtGui import (QColor, QPainter, QPixmap, QIcon, QShortcut, QKeySequence, 
                         QPdfWriter, QPageSize, QTextDocument, QCursor, QDesktopServices)
from PyQt6.QtNetwork import QLocalServer, QLocalSocket


def verified_test_screenshot_folder(default_folder, selected_folder):
    """Keep an explicitly selected folder; refuse working-profile directories."""
    root = os.path.realpath(default_folder)
    if not isinstance(selected_folder, str) or not selected_folder.strip():
        return root
    from tabs.screenshot_paths import validate_screenshot_folder
    try:
        return validate_screenshot_folder(selected_folder,os.path.dirname(root))
    except (ValueError, OSError):
        pass
    return root


def apply_pending_cloud_download(db_file, settings_file):
    pending_db = db_file + ".cloud_download"
    pending_settings = settings_file + ".cloud_download"

    if not os.path.exists(pending_db) or not os.path.exists(pending_settings):
        return

    try:
        backup_db = db_file + ".restore_backup"
        backup_settings = settings_file + ".restore_backup"

        if os.path.exists(db_file): shutil.copy2(db_file, backup_db)
        if os.path.exists(settings_file): shutil.copy2(settings_file, backup_settings)

        local_provider = "supabase"

        try:
            if os.path.exists(settings_file):
                with open(settings_file, "r", encoding="utf-8") as file:
                    local_provider = json.load(file).get("tasktimer_cloud_provider", "supabase")
        except (OSError, json.JSONDecodeError):
            local_provider = "supabase"

        if local_provider not in ("supabase", "yandex"):
            local_provider = "supabase"

        with open(pending_settings, "r", encoding="utf-8") as file:
            downloaded_settings = json.load(file)

        downloaded_settings["tasktimer_cloud_provider"] = local_provider

        provider_tmp = pending_settings + ".provider_tmp"

        with open(provider_tmp, "w", encoding="utf-8") as file:
            json.dump(downloaded_settings, file, ensure_ascii=False, indent=2)

        os.replace(provider_tmp, pending_settings)

        os.replace(pending_db, db_file)
        os.replace(pending_settings, settings_file)

        for file_path in (backup_db, backup_settings):
            try:
                if os.path.exists(file_path): os.remove(file_path)
            except OSError: pass

        print("[TaskTimer Cloud] Облачные данные применены.")
    except Exception as e:
        print(f"[TaskTimer Cloud] Не удалось применить скачанные данные: {e}")

def initialize_backups():
    """Тихое создание резервной копии при запуске программы."""

    # В тестовом режиме рабочие данные полностью изолированы.
    # Production backup здесь не нужен и не должен запускаться.
    from unified_v4.profile_mode import session_active
    if "--test" in sys.argv or session_active():
        return

    app_dir = get_app_dir()
    db_file = os.path.join(app_dir, "tasks.db")
    settings_file = os.path.join(app_dir, "settings.json")

    backup_manager = LocalBackupManager(app_dir, db_file, settings_file,)

    import threading

    threading.Thread(target=backup_manager.create_shadow_copy, daemon=True,).start()

# Вызываем функцию перед отрисовкой UI
initialize_backups()


# =========================================================================
# ГЛАВНОЕ ОКНО ПРОГРАММЫ (Хост-контейнер)
# =========================================================================
class V4Host(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_version = "4.0 DEV"
        self.setWindowTitle(f"Таймер задач - {self.current_version}")
        self.resize(1300, 720) 
        self._initial_geometry = self.geometry()
        
        self.is_mini_player = False
        self.is_focus_mode = False
        self.normal_geometry = QRect()
        self.normal_state = QByteArray()
        self.saved_mini_geometry = ""
        
        icon_path = get_resource_path("TaskTimer.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        from unified_v4.profile_mode import session_active
        self._v4_profile_session=session_active()
        self.is_test_mode = "--test" in sys.argv
        self.app_dir = get_app_dir()
        self.test_screenshots_dir = os.path.join(self.app_dir, "screenshots") if self.is_test_mode or self._v4_profile_session else None
        if self.test_screenshots_dir:
            os.makedirs(self.test_screenshots_dir, exist_ok=True)

        # Изоляция тестовой базы, настроек и пользовательских файлов.
        if self.is_test_mode:
            self.db_file = os.path.join(self.app_dir, "tasks_test.db")
            self.data_file = os.path.join(self.app_dir, "tasks_test.json")
            self.settings_file = os.path.join(self.app_dir, "settings_test.json")
            self.setWindowTitle(f"Таймер задач - {self.current_version} [ТЕСТОВЫЙ РЕЖИМ]")
        else:
            self.db_file = os.path.join(self.app_dir, "tasks.db")
            self.data_file = os.path.join(self.app_dir, "tasks.json")
            self.settings_file = os.path.join(self.app_dir, "settings.json")
            
        if not self.is_test_mode and not self._v4_profile_session:
            apply_pending_cloud_download(self.db_file, self.settings_file)
        
        self.tz_offset, self.sound_type, self.sound_path, self.screenshots_dir = 3, "system", "", ""
        self.show_exit_warning, self.current_theme, self.is_testing_sound, self.force_quit = True, "dark_fantasy", False, False
        self.pending_update_url = None
        self.saved_geometry = ""
        self.saved_state = ""
        self._is_loading_settings = False
        
        # --- СИСТЕМНЫЕ СЕРВИСЫ ---
        self.db = DatabaseManager(self.db_file, self.data_file, test_profile=self.app_dir if self.is_test_mode or self._v4_profile_session else None)
        self.task_repo = TaskRepository(self.db)
        self.cloud_service = SupabaseProvider(self.db_file, self.settings_file, "", "")
        self.update_service = UpdateService(self.app_dir)
        self.settings_service = SettingsService(self.settings_file)

        self.cloud_manager = None

        if not self.is_test_mode and not self._v4_profile_session:
            try:
                self.cloud_manager = TaskTimerCloudManager(
                    app_dir=self.app_dir,
                    db_file=self.db_file,
                    settings_file=self.settings_file,
                )
            except CloudStateError as e:
                print(f"[TaskTimer Cloud] Не удалось загрузить состояние: {e}")
        
        self.mini_player_opacity = 0.5
        
        self.setup_tray_icon()
        self.setup_hotkeys()
        
        self.controller = AppController(self.task_repo, self.db, lambda: self.tz_offset)
        
        # --- ДИНАМИЧЕСКАЯ СБОРКА ИНТЕРФЕЙСОВ ИЗ КОРОБКИ ---
        # --- ЛЕНИВАЯ СБОРКА ИНТЕРФЕЙСОВ ---
        self.main_stack = QStackedWidget(self)
        self.setCentralWidget(self.main_stack)
        
        # Получаем сохраненный индекс до генерации UI
        data_settings = self.settings_service.load()
        saved_index = data_settings.get("current_ui_index", 0)
        saved_index = getattr(self, 'initial_workspace_index', saved_index)
        self.safe_index = max(0, min(saved_index, len(REGISTERED_WORKSPACES) - 1))

        if len(REGISTERED_WORKSPACES) != 1:
            raise RuntimeError("V4 requires exactly one registered workspace")
        self.workspaces = [None] * len(REGISTERED_WORKSPACES)

        # The single V4 workspace retains the stack contract used by shared services.
        for _ in REGISTERED_WORKSPACES:
            placeholder = QWidget()
            placeholder.setObjectName("workspacePlaceholder")
            self.main_stack.addWidget(placeholder)

        # Загружаем только АКТИВНЫЙ интерфейс
        self.load_workspace_by_index(self.safe_index)
        
        self.load_settings() 
        self.apply_theme()
        # Передаем флаг бета-канала
        if not self.is_test_mode and not self._v4_profile_session:
            is_beta = getattr(self, 'beta_channel', False)
            self.update_thread = UpdateCheckerThread(self.current_version, is_beta_channel=is_beta)
            self.update_thread.update_found.connect(self.show_update_indicator)
            self.update_thread.start()
        
        # Слушаем команду контроллера на переключение
        events.ui_mode_changed.connect(self.on_ui_mode_changed)
        
        # Умное восстановление активного окна без жестких ограничений (0, 1, 2...)
        saved_index = getattr(self, 'current_ui_index', 0)
        # Защита от сбоев: если сохраненный индекс больше, чем у нас есть экранов
        safe_index = max(0, min(saved_index, self.main_stack.count() - 1))
        
        self.main_stack.setCurrentIndex(safe_index)
            
        # Сигналы диалогов и всплывающих окон
        events.action_reschedule_task.connect(self.reschedule_task)
        events.action_screenshot.connect(self.trigger_screenshot)
        events.action_edit_task.connect(self.edit_task)
        
        # === ИСПРАВЛЕНИЕ БАГА 3: Подключаем проверку просрочки ===
        events.timer_tick.connect(self.check_expired_tasks)
        
        
        self.auto_update_timer = QTimer(self)
        self.auto_update_timer.setInterval(2 * 60 * 60 * 1000)
        self.auto_update_timer.timeout.connect(self.background_check_for_updates)
        if not self.is_test_mode and not self._v4_profile_session:
            self.auto_update_timer.start()
        
        if self.saved_geometry:
            self.restoreGeometry(QByteArray.fromBase64(self.saved_geometry.encode('utf-8')))
            screen = QApplication.primaryScreen().availableGeometry()
            if self.height() > screen.height(): self.resize(self.width(), screen.height() - 10)
        if self.saved_state:
            self.restoreState(QByteArray.fromBase64(self.saved_state.encode('utf-8')))
            
        # === ИСПРАВЛЕНИЕ: Восстанавливаем размеры интерфейсов ПОСЛЕ того, как главное окно приняло свои размеры ===
        if hasattr(self, 'saved_ui_states'):
            for i in range(self.main_stack.count()):
                ws = self.main_stack.widget(i)
                if hasattr(ws, 'restore_layout_state'):
                    ws.restore_layout_state(self.saved_ui_states.get(f"ui_{i}", {}))

    def prevent_sleep(self, enable=True):
        if sys.platform != "win32":
            return
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
        try:
            if enable: ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
            else: ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        except Exception as e: log.error(f"Ошибка блокировки сна: {e}")

    def showEvent(self, event):
        super().showEvent(event)
        self.prevent_sleep(True)
        
    def load_workspace_by_index(self, index):
        """Создает workspace лениво в его стабильной позиции stack."""
        if index < 0 or index >= len(REGISTERED_WORKSPACES):
            index = 0

        # 1. Если интерфейс еще не создан — заменяем его placeholder на реальный widget.
        if self.workspaces[index] is None:
            ws_info = REGISTERED_WORKSPACES[index]
            ws_instance = ws_info["class"](self.task_repo, self.controller, self)
            ws_instance.setMinimumSize(0, 0)

            placeholder = self.main_stack.widget(index)
            if placeholder is not None:
                self.main_stack.removeWidget(placeholder)
                placeholder.deleteLater()

            self.main_stack.insertWidget(index, ws_instance)
            self.workspaces[index] = ws_instance
            
            # Применяем тему и настройки к только что созданному окну
            pal = self.get_theme_palette()
            if hasattr(ws_instance, 'apply_theme'):
                ws_instance.apply_theme(pal)
            if hasattr(ws_instance, 'update_settings_ui'):
                ws_instance.update_settings_ui(self.settings_service.load())
        
        # 2. Переключаем видимость в стеке
        self.main_stack.setCurrentIndex(index)
        self.current_ui_index = index
        
        # 3. Принудительно обновляем данные активного воркспейса
        active_ws = self.main_stack.currentWidget()
        if hasattr(active_ws, 'refresh_data'):
            active_ws.refresh_data()
        elif hasattr(active_ws, 'refresh_all_views'):
            active_ws.refresh_all_views()
            
        return self.workspaces[index]

    def on_ui_mode_changed(self, mode_index):
        self.load_workspace_by_index(mode_index)
        self.save_settings()

        for i in range(self.main_stack.count()):
            ws = self.main_stack.widget(i)

            if hasattr(ws, 'get_settings_panel'):
                panel = ws.get_settings_panel()

                if panel and hasattr(panel, 'combo_ui_mode'):
                    panel.combo_ui_mode.blockSignals(True)
                    panel.combo_ui_mode.setCurrentIndex(mode_index)
                    panel.combo_ui_mode.blockSignals(False)

        self.save_settings()

        # После переключения интерфейса закрываем диалог настроек.
        settings_panel = self.get_settings_target()

        if settings_panel:
            settings_dialog = settings_panel.window()

            if settings_dialog is not self and isinstance(settings_dialog, QDialog):
                settings_dialog.close()
        
    def get_settings_target(self):
        """Возвращает активную панель настроек.

        При открытом модальном окне TaskTimer 3.0 его отдельная панель
        имеет приоритет. Это позволяет существующим методам сохранения,
        синхронизации и обновления работать с реальными полями диалога,
        не переподключая QWidget к другому родителю.
        """
        dialog_target = getattr(self, '_settings_dialog_target', None)
        if dialog_target is not None:
            return dialog_target

        active_ws = self.main_stack.currentWidget()
        if hasattr(active_ws, 'get_settings_panel'):
            return active_ws.get_settings_panel()
        return None
        
    def get_current_task(self):
        """Динамически запрашивает выбранную задачу у активного экрана"""
        active_ws = self.main_stack.currentWidget()
        if hasattr(active_ws, 'get_current_task'):
            return active_ws.get_current_task()
        return None

    def on_opacity_changed(self, value):
        self.mini_player_opacity = value / 100.0
        
        # Обновляем прозрачность на лету для ВСЕХ существующих плееров
        if hasattr(self, 'circular_player') and self.circular_player:
            self.circular_player.setWindowOpacity(self.mini_player_opacity)
            
        if hasattr(self, 'hourglass_player') and self.hourglass_player:
            self.hourglass_player.setWindowOpacity(self.mini_player_opacity)
            
        if hasattr(self, 'square_player') and self.square_player:
            self.square_player.setWindowOpacity(self.mini_player_opacity)
            
        self.save_settings()
    
    def check_expired_tasks(self):
        """Проверяет просрочку задач, включает звук или голос Хроны, показывает окошко"""
        from tabs import time_service
        current_time = time_service.now(self.tz_offset)
        data_changed_in_bg = False
        
        for task in self.task_repo.get_all():
            if getattr(task, "status", "Ожидание") == "Ожидание" and hasattr(task, "deadline"):
                try:
                    task_dt = time_service.normalize_datetime(task.deadline,self.tz_offset)
                    if task_dt is None:continue
                    if current_time >= task_dt:
                        task.status = "Время вышло"
                        task.history.append(TaskService.generate_history_log("Сработал таймер"))
                        with self.db.command('Наступление срока',actor='system'):
                            self.task_repo.update(task)
                        data_changed_in_bg = True
                        # V4 Athena owns delivery, quiet hours and persistent deduplication.
                        # Deadline status transitions above remain part of the shared core.
                        if getattr(self, '_v4_reminders', None) is not None:
                            continue
                        
                        # --- ВОТ ЗДЕСЬ ХРОНА ПРОИЗНОСИТ ОПОВЕЩЕНИЕ ---
                        if getattr(self, 'sound_type', 'system') == 'athena_voice':
                            try:
                                from AI.voice import SpeakerThread
                                client_name = getattr(task, "client", "Без клиента")
                                # Сохраняем ссылку, чтобы поток не удалился сборщиком мусора
                                self._athena_speaker = SpeakerThread(f"Внимание! Время вышло. Клиент: {client_name}.", self)
                                self._athena_speaker.start()
                            except Exception as e:
                                log.error(f"Ошибка голоса Хроны: {e}")
                                NotificationService.play_sound("system", "", loop=False, base_path=get_resource_path(""))
                        else:
                            vol = getattr(self, 'volume_level', 100)
                            NotificationService.play_sound(self.sound_type, self.sound_path, loop=True, base_path=get_resource_path(""), volume=vol)
                        
                        # --- ИСПРАВЛЕНИЕ: Нативный Push через PyQt6 ---
                        if hasattr(self, 'tray_icon') and self.tray_icon:
                            client_name = getattr(task, 'client', 'Без клиента')
                            task_name = getattr(task, 'task', 'Без названия')
                            self.tray_icon.showMessage(
                                "Время вышло! ⚠️", 
                                f"{client_name} — {task_name}", 
                                QSystemTrayIcon.MessageIcon.Warning, 
                                10000  # Висит 10 секунд и остается в Центре уведомлений
                            )
                        
                        self.show_timer_expired_toast(task)
                    else:
                        total_sec = int((task_dt - current_time).total_seconds())
                        if (getattr(self, '_v4_reminders', None) is None
                                and 295 <= total_sec <= 300 and not getattr(task, "_notified_5min", False)):
                            task._notified_5min = True
                            client_name = getattr(task, "client", "Без клиента")
                            task_name = getattr(task, "task", "Без названия")
                            if hasattr(self, 'tray_icon') and self.tray_icon:
                                self.tray_icon.showMessage("Скоро начало задачи!", f"Через 5 минут: {client_name} — {task_name}", QSystemTrayIcon.MessageIcon.Information, 5000)
                            
                            # --- А ЗДЕСЬ ХРОНА ПРЕДУПРЕЖДАЕТ ЗА 5 МИНУТ ---
                            if getattr(self, 'sound_type', 'system') == 'athena_voice':
                                try:
                                    from AI.voice import SpeakerThread
                                    self._athena_speaker_5min = SpeakerThread(f"Напоминаю: через пять минут дедлайн по клиенту {client_name}.", self)
                                    self._athena_speaker_5min.start()
                                except: pass
                except ValueError:
                    pass
                    
        if data_changed_in_bg:
            events.data_changed.emit()

    def background_check_for_updates(self):
        if self.is_test_mode:
            return
        if hasattr(self, 'bg_update_thread') and self.bg_update_thread.isRunning(): return
        if self.pending_update_url: return 
            
        is_beta = getattr(self, 'beta_channel', False)
        self.bg_update_thread = UpdateCheckerThread(self.current_version, is_beta_channel=is_beta)
        self.bg_update_thread.update_found.connect(self.on_bg_update_found)
        self.bg_update_thread.start()

    def on_bg_update_found(self, latest_version, download_url):
        self.pending_update_url = download_url
        self.notify_workspaces_update(latest_version)
        if hasattr(self, 'tray_icon') and self.tray_icon:
            self.tray_icon.showMessage("Доступно обновление", f"Версия {latest_version} ждет установки в панели программы.", QSystemTrayIcon.MessageIcon.Information, 4000)

    # --- МИНИ-ПЛЕЕРЫ ---
    def toggle_mini_player(self):
        style = getattr(self, 'mini_player_style', 'circular')
        
        if style == "hourglass":
            if not hasattr(self, 'hourglass_player'):
                self.hourglass_player = HourglassMiniPlayer(self, tz_offset=self.tz_offset)
                self.hourglass_player.return_requested.connect(self.toggle_mini_player)
                self.hourglass_player.add_task_requested.connect(self.add_task)
                self.hourglass_player.apply_theme(self.get_theme_palette())
                self.hourglass_player.setWindowOpacity(self.mini_player_opacity)
                self.controller.task_started.connect(self.hourglass_player.on_task_started)
                self.controller.task_stopped.connect(self.hourglass_player.on_task_stopped)

            if not self.is_mini_player:
                self.is_mini_player = True
                self.normal_geometry = self.geometry()
                self.hide()
                self.update_mini_player_task()
                self.hourglass_player.show()
            else:
                self.is_mini_player = False
                self.hourglass_player.hide()
                self.setGeometry(self.normal_geometry)
                self.show()

        elif style == "circular":
            if not hasattr(self, 'circular_player'):
                self.circular_player = CircularMiniPlayer(self, tz_offset=self.tz_offset)
                self.circular_player.return_requested.connect(self.toggle_mini_player)
                self.circular_player.add_task_requested.connect(self.add_task)
                self.circular_player.apply_theme(self.get_theme_palette())
                self.circular_player.setWindowOpacity(self.mini_player_opacity)
                self.controller.task_started.connect(self.circular_player.on_task_started)
                self.controller.task_stopped.connect(self.circular_player.on_task_stopped)

            if not self.is_mini_player:
                self.is_mini_player = True
                self.normal_geometry = self.geometry()
                self.hide()
                self.update_mini_player_task()
                self.circular_player.show()
            else:
                self.is_mini_player = False
                self.circular_player.hide()
                self.setGeometry(self.normal_geometry)
                self.show()

        else:
            if not hasattr(self, 'square_player'):
                self.square_player = SquareMiniPlayer(self, tz_offset=self.tz_offset)
                self.square_player.return_requested.connect(self.toggle_mini_player)
                self.square_player.add_task_requested.connect(self.add_task)
                self.square_player.apply_theme(self.get_theme_palette())
                self.square_player.setWindowOpacity(self.mini_player_opacity)
                self.controller.task_started.connect(self.square_player.on_task_started)
                self.controller.task_stopped.connect(self.square_player.on_task_stopped)
                
            if not self.is_mini_player:
                self.is_mini_player = True
                self.normal_geometry = self.geometry()
                self.hide()
                self.update_mini_player_task()
                self.square_player.show()
            else:
                self.is_mini_player = False
                self.square_player.hide()
                self.setGeometry(self.normal_geometry)
                self.show()
            
    def update_mini_player_task(self):
        if not self.is_mini_player: return
        active_tasks = [t for t in self.task_repo.get_all() if getattr(t, "status", "") in ("Ожидание", "В работе")]
        if not active_tasks:
            text_to_show = "Нет активных задач"
        else:
            active_tasks.sort(key=lambda x: getattr(x, 'deadline', datetime.max))
            closest_task = active_tasks[0]
            client = getattr(closest_task, 'client', 'Без клиента')
            task_text = getattr(closest_task, 'task', '')
            time_str = closest_task.deadline.strftime("%H:%M") if hasattr(closest_task, 'deadline') else ""
            text_to_show = f"⏳ {time_str} | {client}\n{task_text}"
            
        style = getattr(self, 'mini_player_style', 'circular')
        player_to_update = None
        if style == "circular" and hasattr(self, 'circular_player'): player_to_update = self.circular_player
        elif style == "hourglass" and hasattr(self, 'hourglass_player'): player_to_update = self.hourglass_player
        elif style == "square" and hasattr(self, 'square_player'): player_to_update = self.square_player 
            
        if player_to_update:
            player_to_update.set_task_text(text_to_show)
            if active_tasks:
                closest_task = active_tasks[0]
                current_tz = timezone(timedelta(hours=self.tz_offset))
                try:
                    deadline_dt = closest_task.deadline.replace(tzinfo=current_tz)
                    player_to_update.closest_task_dt = deadline_dt
                    active_since_str = getattr(closest_task, 'active_since', "")
                    if active_since_str:
                        start_dt = datetime.strptime(active_since_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=current_tz)
                        player_to_update.task_created_dt = start_dt
                    else:
                        task_key = getattr(closest_task, 'id', None)
                        if not hasattr(self, '_task_creation_times'): self._task_creation_times = {}
                        if task_key not in self._task_creation_times: self._task_creation_times[task_key] = datetime.now(current_tz)
                        player_to_update.task_created_dt = self._task_creation_times[task_key]
                except ValueError as e:
                    log.error(f"Ошибка парсинга дат для мини-плеера: {e}")

    # --- ОБНОВЛЕНИЯ И ОБЛАКО ---
    def show_update_indicator(self, latest_version, download_url):
        self.pending_update_url = download_url
        self.notify_workspaces_update(latest_version)

    def trigger_pending_update(self):
        if self.pending_update_url:
            reply = QMessageBox.question(self, 'Обновление!', 'Установить её прямо сейчас?', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes: self.perform_update(self.pending_update_url)

    def manual_check_for_updates(self):
        if self.is_test_mode:
            QMessageBox.information(self, "Тестовый режим", "Обновление приложения отключено в тестовом режиме.")
            return
        target = self.get_settings_target()
        if hasattr(target, 'btn_check_update'):
            target.btn_check_update.setText("Идет поиск...")
            target.btn_check_update.setEnabled(False)
            
        is_beta = getattr(self, 'beta_channel', False)
        self.manual_thread = UpdateCheckerThread(self.current_version, is_beta_channel=is_beta)
        self.manual_thread.update_found.connect(self.on_manual_update_found)
        self.manual_thread.finished.connect(self.on_manual_check_finished)
        self.manual_thread.network_error.connect(self.on_update_error)
        self.manual_thread.start()

    def on_manual_update_found(self, latest_version, download_url):
        self.pending_update_url = download_url
        self.notify_workspaces_update(latest_version)
        reply = QMessageBox.question(self, 'Обновление', f'Доступна новая версия: {latest_version}.\nУстановить её прямо сейчас?', QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes: self.perform_update(download_url)

    def on_manual_check_finished(self):
        target = self.get_settings_target()
        if hasattr(target, 'btn_check_update'):
            target.btn_check_update.setText("Проверить обновления вручную")
            target.btn_check_update.setEnabled(True)
        if not self.pending_update_url:
            QMessageBox.information(self, "Проверка обновлений", f"У вас установлена актуальная версия ({self.current_version}). Обновлений нет.")
            
    def on_update_error(self, error_msg):
        """Обрабатывает сбои сети при ручной проверке обновлений"""
        # 1. Возвращаем кнопку в нормальное состояние
        target = self.get_settings_target()
        if hasattr(target, 'btn_check_update'):
            target.btn_check_update.setText("Проверить обновления вручную")
            target.btn_check_update.setEnabled(True)

        # 2. Показываем умное сообщение
        if error_msg == "timeout":
            text = (
                "Не удалось подключиться к серверу обновлений (превышено время ожидания).\n\n"
                "Скорее всего, прямое соединение с GitHub блокируется вашим провайдером.\n\n"
                "Хотите открыть страницу релиза в браузере и скачать файл вручную?"
            )
            reply = QMessageBox.question(
                self,
                "Ошибка сети",
                text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                webbrowser.open("https://github.com/mrTomny/TaskTimer/releases/latest")
        else:
            QMessageBox.warning(self, "Ошибка обновления", f"Сбой проверки: {error_msg}")

    def perform_update(self, download_url):
        if self.is_test_mode:
            QMessageBox.warning(self, "Тестовый режим", "Установка обновлений запрещена в тестовом режиме.")
            return
        self.notify_workspaces_update_status("Скачивание...")
        QApplication.processEvents()
        try:
            self.update_service.perform_update(download_url)
            self.force_quit = True
            QApplication.quit()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка обновления", f"{e}")
            self.notify_workspaces_update_status("Ошибка")
    
    # --- ЕДИНЫЙ СТАНДАРТ ДЛЯ ИНТЕРФЕЙСОВ ---
    def notify_workspaces_update(self, latest_version):
        """Универсально просит все интерфейсы показать кнопку обновления"""
        for ws in self.workspaces:
            if ws is not None and hasattr(ws, 'btn_update_indicator'):
                ws.btn_update_indicator.setText(f"🎁 Доступна {latest_version}")
                ws.btn_update_indicator.setVisible(True)

    def notify_workspaces_update_status(self, text):
        """Универсально меняет текст на кнопке обновления у всех интерфейсов"""
        for ws in self.workspaces:
            if ws is not None and hasattr(ws, 'btn_update_indicator'):
                ws.btn_update_indicator.setText(text)

    def upload_to_cloud(self, silent=False):
        if self.is_test_mode:
            if not silent:
                QMessageBox.information(self, "Тестовый режим", "Облачные операции отключены в тестовом режиме.")
            return
        target = self.get_settings_target()
        if not target: return
        
        cloud_type = target.combo_cloud.currentIndex()
        if cloud_type == 0:
            if not silent: QMessageBox.information(self, "Облако", "Облачная синхронизация отключена в настройках.")
            return

        btn_upload = getattr(target, 'btn_cloud_upload', None)
        if not silent and btn_upload:
            btn_upload.setText("⏳ Выгрузка...")
            btn_upload.setEnabled(False)
            # QApplication.processEvents() — ЭТО БОЛЬШЕ НЕ НУЖНО!

        # 1. Твоя стандартная логика сбора учетных данных (оставляем без изменений)
        if cloud_type == 1:
            url = target.line_supabase_url.text()
            api_key = target.line_supabase_key.text()
            self.cloud_service = SupabaseProvider(self.db_file, self.settings_file, url, api_key)
        elif cloud_type == 2:
            url = getattr(target, 'line_webdav_url', None)
            login = getattr(target, 'line_webdav_login', None)
            password = getattr(target, 'line_webdav_pass', None)
            
            url_text = url.text().strip() if url else ""
            login_text = login.text().strip() if login else ""
            pass_text = password.text().strip() if password else ""
            
            if not url_text or not login_text or not pass_text:
                old_data = self.settings_service.load()
                url_text = url_text or old_data.get("webdav_url", "https://webdav.yandex.ru")
                login_text = login_text or old_data.get("webdav_login", "")
                pass_text = pass_text or old_data.get("webdav_pass", "")
                
            self.cloud_service = WebDAVProvider(self.db_file, self.settings_file, url_text, login_text, pass_text)
            
        if hasattr(self, 'upload_thread') and self.upload_thread.isRunning():
            if not silent:
                QMessageBox.warning(self, "Облако", "Выгрузка уже выполняется. Пожалуйста, подождите.")
            return

        # 2. ЗАПУСК ФОНОВОГО ПОТОКА
        # Обязательно импортируй CloudBackupWorker в начале файла!
        from tabs.Backup import CloudBackupWorker
        
        # Сохраняем поток в self, чтобы сборщик мусора Python его не уничтожил во время работы
        self.upload_thread = CloudBackupWorker(self.cloud_service)
        
        # Подключаем сигналы к новым методам (лямбды позволяют передать нужные переменные)
        self.upload_thread.success_signal.connect(lambda: self.on_upload_success(btn_upload, silent))
        self.upload_thread.error_signal.connect(lambda err: self.on_upload_error(btn_upload, err, silent))
        
        self.upload_thread.start()

    # 3. НОВЫЕ МЕТОДЫ ДЛЯ ОБРАБОТКИ ОТВЕТОВ ОТ ПОТОКА (добавь их в класс V4Host)
    def on_upload_success(self, btn_upload, silent):
        if not silent and btn_upload:
            btn_upload.setText("☁ Выгрузить данные")
            btn_upload.setEnabled(True)
            QMessageBox.information(self, "Успех", "Бэкап успешно выгружен!")

    def on_upload_error(self, btn_upload, error_msg, silent):
        if not silent and btn_upload:
            btn_upload.setText("☁ Выгрузить данные")
            btn_upload.setEnabled(True)
            QMessageBox.warning(self, "Ошибка", f"Не удалось выгрузить данные:\n{error_msg}")

    def download_from_cloud(self):
        if self.is_test_mode:
            QMessageBox.information(self, "Тестовый режим", "Облачные операции отключены в тестовом режиме.")
            return
        target = self.get_settings_target()
        if not target: return
        
        cloud_type = target.combo_cloud.currentIndex()
        if cloud_type == 0:
            QMessageBox.information(self, "Облако", "Облачная синхронизация отключена в настройках.")
            return

        if QMessageBox.question(self, "Синхронизация", "Запустить умную двустороннюю синхронизацию с облаком?\nВаши данные не пропадут, а будут аккуратно объединены.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        
        btn_down = getattr(target, 'btn_cloud_download', None)
        if btn_down:
            btn_down.setText("⏳ Синхронизация...")
            btn_down.setEnabled(False)

        import os
        temp_db_file = self.db_file + ".cloud"
        temp_settings = self.settings_file + ".cloud"

        # Формируем провайдер
        if cloud_type == 1:
            url = getattr(target, 'line_supabase_url', None).text().strip() if getattr(target, 'line_supabase_url', None) else ""
            api_key = getattr(target, 'line_supabase_key', None).text().strip() if getattr(target, 'line_supabase_key', None) else ""
            self.cloud_service = SupabaseProvider(self.db_file, self.settings_file, url, api_key)
        elif cloud_type == 2:
            url = getattr(target, 'line_webdav_url', None)
            login = getattr(target, 'line_webdav_login', None)
            password = getattr(target, 'line_webdav_pass', None)
            
            url_text = url.text().strip() if url else ""
            login_text = login.text().strip() if login else ""
            pass_text = password.text().strip() if password else ""
            
            if not url_text or not login_text or not pass_text:
                old_data = self.settings_service.load()
                url_text = url_text or old_data.get("webdav_url", "https://webdav.yandex.ru")
                login_text = login_text or old_data.get("webdav_login", "")
                pass_text = pass_text or old_data.get("webdav_pass", "")
                
            self.cloud_service = WebDAVProvider(self.db_file, self.settings_file, url_text, login_text, pass_text)
            
        if hasattr(self, 'sync_thread') and self.sync_thread.isRunning():
            QMessageBox.warning(self, "Облако", "Синхронизация уже выполняется. Пожалуйста, подождите.")
            return

        # ЗАПУСК ФОНОВОГО ПОТОКА СИНХРОНИЗАЦИИ
        from tabs.Backup import CloudSyncWorker
        self.sync_thread = CloudSyncWorker(
            self.cloud_service, self.task_repo, 
            self.db_file, self.settings_file, 
            temp_db_file, temp_settings
        )

        self.sync_thread.success_signal.connect(self.on_sync_success)
        self.sync_thread.error_signal.connect(self.on_sync_error)
        self.sync_thread.finished_signal.connect(lambda: self.on_sync_finished(btn_down))
        
        self.sync_thread.start()

    # --- НОВЫЕ МЕТОДЫ ДЛЯ ОБРАБОТКИ РЕЗУЛЬТАТОВ (внутри класса V4Host) ---
    def on_sync_success(self):
        # Обновляем UI после того, как база была изменена в фоне
        self.task_repo.force_reload()
        from tabs.events import events
        events.data_changed.emit()
        events.notes_changed.emit()
        QMessageBox.information(self, "Готово", "Умная синхронизация завершена!\nБазы на ПК и в облаке теперь идентичны.")

    def on_sync_error(self, error_msg):
        QMessageBox.warning(self, "Ошибка синхронизации", str(error_msg))

    def on_sync_finished(self, btn_down):
        if btn_down:
            btn_down.setText("📥 Скачать из облака")
            btn_down.setEnabled(True)

    # --- ТЕМА И НАСТРОЙКИ ---
    def get_theme_palette(self):
        return get_theme_palette(self.current_theme)
        
    def on_theme_changed(self, theme_name=None):
        if isinstance(theme_name, str): self.current_theme = theme_name
        else:
            target = self.get_settings_target()
            if hasattr(target, 'combo_theme'): self.current_theme = target.combo_theme.currentData()
        self.save_settings()
        self.apply_theme() # Теперь этот метод сам обновит все интерфейсы
    
    def apply_theme(self):
        """Окрашивает глобальные элементы и командует всем экранам перекраситься"""
        pal = self.get_theme_palette()
        check_icon_path = create_checkmark_image(self.app_dir, pal['menu_fg'])
        self.setStyleSheet(get_stylesheet(pal, check_icon_path))
        
        if hasattr(self, 'tray_menu'):
            self.tray_menu.setStyleSheet(f"QMenu {{ background-color: {pal['menu_bg']}; color: {pal['menu_fg']}; border: 1px solid {pal['version']}; font-size: 14px; }} QMenu::item {{ padding: 5px 20px; }} QMenu::item:selected {{ background-color: {pal['menu_sel']}; }}")
        
        if hasattr(self, 'circular_player'): self.circular_player.apply_theme(pal)
        if hasattr(self, 'hourglass_player'): self.hourglass_player.apply_theme(pal)
        if hasattr(self, 'square_player'): self.square_player.apply_theme(pal)

        # Вызываем стандартизированный метод у всех созданных интерфейсов!
        for ws in self.workspaces:
            if ws is not None and hasattr(ws, 'apply_theme'):
                ws.apply_theme(pal)
        settings_target = getattr(self, "_settings_dialog_target", None)
        if settings_target is not None and hasattr(settings_target, "apply_theme"):
            settings_target.apply_theme(pal)


    def load_settings(self):
        """Загружает настройки из БД и раздает их экранам на отрисовку"""
        self._is_loading_settings = True
        data = self.settings_service.load()
        
        self.current_ui_index = data.get("current_ui_index", 0)
        self.current_ui_index = getattr(self, 'initial_workspace_index', self.current_ui_index)
        from tabs.time_service import normalize_tz_offset
        self.tz_offset = normalize_tz_offset(data.get("tz_offset", 3))
        self.sound_type = data.get("sound_type", "system")
        self.sound_path = data.get("sound_path", "")
        self.screenshots_dir = (
            verified_test_screenshot_folder(
                self.test_screenshots_dir, data.get("screenshots_dir", "")
            ) if self.is_test_mode else data.get("screenshots_dir", "")
        )
        if self._v4_profile_session and not self.screenshots_dir:self.screenshots_dir=self.test_screenshots_dir
        self.show_exit_warning = data.get("show_exit_warning", True)
        self.current_theme = data.get("current_theme", "dark_fantasy")
        self.saved_geometry = data.get("window_geometry", "")
        self.saved_state = data.get("window_state", "")
        self.saved_mini_geometry = data.get("mini_geometry", "")
        self.mini_player_style = data.get("mini_player_style", "circular")
        self.mini_player_opacity = data.get("mini_player_opacity", 0.5)
        self.volume_level = data.get("volume_level", 100)
        self.dev_mode = data.get("dev_mode", False)
        self.beta_channel = bool(data.get("beta_channel", False))
        data["beta_channel"] = self.beta_channel  # Legacy panels also require a real bool.
        self.athena_local_profile = data.get("athena_local_profile", "full",)

        
        # Синхронизация с UI чекбоксом панели настроек (если он там есть)
        target = self.get_settings_target()
        if target and hasattr(target, 'cb_beta_channel'):
            target.cb_beta_channel.setChecked(self.beta_channel)
        # Получаем сохраненные размеры панелей для каждого интерфейса
        self.saved_ui_states = data.get("ui_states", {})
        
        # Обновляем все интерфейсы через единый стандарт (SOLID)!
        for i in range(self.main_stack.count()):
            ws = self.main_stack.widget(i)
            if hasattr(ws, 'update_settings_ui'):
                ws.update_settings_ui(data)
                
        self._is_loading_settings = False

    def save_settings(self):
        """Собирает настройки со всех интерфейсов и сохраняет в БД"""
        if getattr(self, '_is_loading_settings', False): return
        
        # Запрашиваем внутренние размеры только у созданных интерфейсов
        ui_states = getattr(self, 'saved_ui_states', {}) # Берем старые, если есть
        for i, ws in enumerate(self.workspaces):
            if ws is not None and hasattr(ws, 'get_layout_state'):
                ui_states[f"ui_{i}"] = ws.get_layout_state()
        
        geom = self.saveGeometry().toBase64().data().decode('utf-8')
        state = self.saveState().toBase64().data().decode('utf-8')
        
        settings_dict = {
            "tz_offset": getattr(self, 'tz_offset', 3),
            "sound_type": getattr(self, 'sound_type', 'system'),
            "sound_path": getattr(self, 'sound_path', ''),
            "screenshots_dir": getattr(self, 'screenshots_dir', ''),
            "show_exit_warning": getattr(self, 'show_exit_warning', True),
            "current_theme": getattr(self, 'current_theme', 'dark_fantasy'),
            "window_geometry": geom,
            "window_state": state,
            "ui_states": ui_states,
            "mini_geometry": getattr(self, 'saved_mini_geometry', ""),
            "current_ui_index": self.main_stack.currentIndex(),
            "mini_player_style": getattr(self, 'mini_player_style', 'circular'),
            "mini_player_opacity": getattr(self, 'mini_player_opacity', 0.5),
            "volume_level": getattr(self, 'volume_level', 100),
            "dev_mode": getattr(self, 'dev_mode', False),
            "beta_channel": getattr(self, 'beta_channel', False), # Сохраняем в settings.json
            "athena_local_profile": getattr(self, "athena_local_profile", "full",),
        }
        
        target = self.get_settings_target()
        if target:
            if hasattr(target, 'line_supabase_url'): settings_dict["supabase_url"] = target.line_supabase_url.text()
            if hasattr(target, 'line_supabase_key'): settings_dict["supabase_key"] = target.line_supabase_key.text()
            if hasattr(target, 'line_webdav_url'): settings_dict["webdav_url"] = target.line_webdav_url.text()
            if hasattr(target, 'line_webdav_login'): settings_dict["webdav_login"] = target.line_webdav_login.text()
            if hasattr(target, 'line_webdav_pass'): settings_dict["webdav_pass"] = target.line_webdav_pass.text()
            if hasattr(target, 'combo_cloud'): settings_dict["cloud_type_idx"] = target.combo_cloud.currentIndex()
            if hasattr(target, 'cb_auto_backup'): settings_dict["auto_backup"] = target.cb_auto_backup.isChecked()
            if hasattr(target, 'combo_tasktimer_cloud_provider'): settings_dict["tasktimer_cloud_provider"] = target.combo_tasktimer_cloud_provider.currentData()
            
            # Читаем состояние чекбокса бета-теста с панели настроек, если он существует
            if hasattr(target, 'cb_beta_channel'):
                self.beta_channel = target.cb_beta_channel.isChecked()
                settings_dict["beta_channel"] = self.beta_channel
        else:
            old_data = self.settings_service.load()
            for key in ["supabase_url", "supabase_key", "webdav_url", "webdav_login", "webdav_pass", "cloud_type_idx", "auto_backup", "tasktimer_cloud_provider", "beta_channel"]:
                if key in old_data and old_data[key] is not None:
                    settings_dict[key] = old_data[key]
                
        if self.is_test_mode:
            settings_dict["screenshots_dir"] = verified_test_screenshot_folder(
                self.test_screenshots_dir, getattr(self, "screenshots_dir", "")
            )
            settings_dict["auto_backup"] = False
            settings_dict["cloud_type_idx"] = 0
            for key in ("supabase_url", "supabase_key", "webdav_url", "webdav_login", "webdav_pass"):
                settings_dict[key] = ""
        self.settings_service.save(settings_dict)

    # --- СИСТЕМНЫЕ ОКНА И ДЕЙСТВИЯ ---
    def setup_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        icon_path = get_resource_path("TaskTimer.ico")
        if os.path.exists(icon_path): self.tray_icon.setIcon(QIcon(icon_path))
        else:
            icon_pixmap = QPixmap(32, 32); icon_pixmap.fill(QColor(0, 0, 0, 0))
            painter = QPainter(icon_pixmap); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBrush(QColor("#00a8ff")); painter.setPen(Qt.PenStyle.NoPen); painter.drawEllipse(4, 4, 24, 24); painter.end()
            self.tray_icon.setIcon(QIcon(icon_pixmap))
            
        self.tray_icon.setToolTip("Таймер задач")
        self.tray_menu = QMenu(self)
        self.tray_menu.addAction("Развернуть окно").triggered.connect(self.restore_window)
        self.tray_menu.addAction("Выход (Ctrl+Q)").triggered.connect(self.quit_app)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self.tray_icon_activated)
        self.tray_icon.show()

    def tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick: self.restore_window()
    def restore_window(self): self.showNormal(); self.activateWindow(); self.raise_()
    def quit_app(self): self.force_quit = True; self.close()

    def setup_hotkeys(self):
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.add_task)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.trigger_screenshot)
        QShortcut(QKeySequence("Ctrl+Q"), self).activated.connect(self.quit_app)
        QShortcut(QKeySequence("Ctrl+M"), self).activated.connect(self.toggle_mini_player)
        QShortcut(QKeySequence("Ctrl+K"), self).activated.connect(self.open_calculator)
    
    def open_calculator(self):
        """Открывает или выводит на передний план плавающий калькулятор"""
        active_ws = self.main_stack.currentWidget()
        is_mod = getattr(active_ws, 'is_modern_style', False)
        
        if not hasattr(self, 'calc_window') or not self.calc_window.isVisible():
            pal = self.get_theme_palette()
            self.calc_window = CalculatorWindow(parent=self, theme_palette=pal, is_modern=is_mod)
            self.calc_window.show()
        else:
            self.calc_window.is_modern = is_mod
            self.calc_window.apply_theme(self.get_theme_palette())
            self.calc_window.raise_()
            self.calc_window.activateWindow()
            

    def _start_tasktimer_cloud_exit_backup(self):
        if self.is_test_mode:
            return False
        if getattr(self, "_cloud_exit_backup_running", False):
            return True

        if getattr(self, "_cloud_exit_backup_completed", False):
            return False

        manager = getattr(self, "cloud_manager", None)
        if not manager or not manager.is_connected:
            return False

        self._cloud_exit_backup_running = True
        self._cloud_exit_backup_thread = CloudBackupWorker(manager)
        self._cloud_exit_backup_thread.success_signal.connect(lambda: log.info("[TaskTimer Cloud] Автоматический бэкап при выходе выполнен."))
        self._cloud_exit_backup_thread.error_signal.connect(lambda error: log.error(f"[TaskTimer Cloud] Ошибка автоматического бэкапа при выходе: {error}"))
        self._cloud_exit_backup_thread.finished.connect(self._on_tasktimer_cloud_exit_backup_finished)
        self._cloud_exit_backup_thread.start()
        return True

    def _on_tasktimer_cloud_exit_backup_finished(self):
        self._cloud_exit_backup_running = False
        self._cloud_exit_backup_completed = True
        self.force_quit = True
        QApplication.quit()


    def closeEvent(self, event):
        """Offer a close-or-tray choice for every normal window close.

        Explicit Exit (Ctrl+Q / tray menu) keeps its direct-exit behavior.
        Cancelling must not change timers, window geometry or saved settings.
        """
        if getattr(self, "_cloud_exit_backup_completed", False):
            event.accept()
            return

        if not self.force_quit:
            msg = QMessageBox(self)
            msg.setWindowTitle("Закрытие TaskTimer")
            msg.setText("Что сделать с TaskTimer?")
            details = "Свернуть в трей (продолжить работу в фоне) или закрыть полностью?"
            # This setting controls the *additional task warning*, not the choice dialog.
            if self.show_exit_warning and any(
                getattr(task, "status", "") != "Завершено" for task in self.task_repo.get_all()
            ):
                details += "\n\nЕсть незавершённые задачи. При полном выходе таймеры и напоминания остановятся."
            msg.setInformativeText(details)

            btn_tray = msg.addButton("Свернуть в трей", QMessageBox.ButtonRole.ActionRole)
            btn_quit = msg.addButton("Закрыть полностью", QMessageBox.ButtonRole.DestructiveRole)
            msg.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
            tray_available = QSystemTrayIcon.isSystemTrayAvailable() and getattr(self, "tray_icon", None) is not None
            btn_tray.setEnabled(tray_available)
            msg.setDefaultButton(btn_tray if tray_available else btn_quit)
            msg.exec()

            if msg.clickedButton() == btn_tray and tray_available:
                self.save_settings()
                self.hide()
                self.tray_icon.showMessage(
                    "TaskTimer", "Программа продолжает работать в фоне.",
                    QSystemTrayIcon.MessageIcon.Information, 2000,
                )
                event.ignore()
                return

            if msg.clickedButton() != btn_quit:
                event.ignore()
                return

            self.force_quit = True

        # This path is reached only for a deliberate full exit, not for tray/cancel.
        self.prevent_sleep(False)
        if self.is_mini_player:
            self.saved_mini_geometry = self.saveGeometry().toBase64().data().decode('utf-8')
            self.setGeometry(self.normal_geometry)
            self.restoreState(self.normal_state)
        self.save_settings()

        cloud_settings = self.settings_service.load()
        auto_backup = (
            (not self.is_test_mode)
            and cloud_settings.get("auto_backup", False)
            and cloud_settings.get("tasktimer_cloud_provider", "supabase") in ("supabase", "yandex")
        )
        cloud_manager = getattr(self, "cloud_manager", None)
        if auto_backup and cloud_manager and cloud_manager.is_connected:
            if self._start_tasktimer_cloud_exit_backup():
                self.hide()
                event.ignore()
                return

        QApplication.quit()
        event.accept()

    def mousePressEvent(self, event):
        if self.is_mini_player and event.button() == Qt.MouseButton.LeftButton:
            self.toggle_mini_player()
        super().mousePressEvent(event)

    def on_warning_cb_changed(self, state): self.show_exit_warning = (state == 2); self.save_settings()

    def toggle_test_sound(self):
        target = self.get_settings_target()
        btn = getattr(target, 'btn_test_sound', None)
        
        # Перехватываем тест для голоса Хроны
        if getattr(self, 'sound_type', 'system') == 'athena_voice':
            try:
                from AI.voice import SpeakerThread
                self._athena_test_speaker = SpeakerThread("Проверка связи. Я буду сообщать вам о задачах.", self)
                self._athena_test_speaker.start()
            except Exception as e:
                log.error(f"Ошибка теста Хроны: {e}")
            return # Хрона говорит один раз, кнопку не залипаем
            
        if self.is_testing_sound: 
            NotificationService.stop_sound(); self.is_testing_sound = False
            if btn: btn.setText("Тест звука")
        else: 
            vol = getattr(self, 'volume_level', 100)
            NotificationService.play_sound(self.sound_type, self.sound_path, loop=True, base_path=get_resource_path(""), volume=vol)
            self.is_testing_sound = True
            if btn: btn.setText("⏹ Остановить тест")

    def browse_sound_file(self):
        file_name, _ = QFileDialog.getOpenFileName(self, "Выберите аудиофайл", "", "Аудио (*.wav *.mp3)")
        if file_name: 
            target = self.get_settings_target()
            if hasattr(target, 'line_sound_path'): target.line_sound_path.setText(file_name)
            self.sound_path = file_name
            self.save_settings()
    
    def on_sound_type_changed(self, index=None):
        target = self.get_settings_target()
        if hasattr(target, 'combo_sound'):
            # === ИСПРАВЛЕНИЕ: запоминаем выбранный тип звука ===
            self.sound_type = target.combo_sound.currentData() 
            # ===================================================
            is_custom = (self.sound_type == "custom")
            if hasattr(target, 'line_sound_path'): target.line_sound_path.setEnabled(is_custom)
            if hasattr(target, 'btn_browse_sound'): target.btn_browse_sound.setEnabled(is_custom)
        self.save_settings()

    def browse_screenshot_dir(self):
        if self.is_test_mode:
            QMessageBox.information(self, "Тестовый режим", "Скриншоты сохраняются только в тестовый каталог.")
            return
        dir_name = QFileDialog.getExistingDirectory(self, "Выберите папку для скриншотов")
        if dir_name: 
            target = self.get_settings_target()
            if hasattr(target, 'line_screenshot_dir'): target.line_screenshot_dir.setText(dir_name)
            self.screenshots_dir = dir_name
            self.save_settings()

    def export_tasks(self):
        dialog = DateRangeDialog(self)
        if not dialog.exec(): return
        start_date_str, end_date_str = dialog.get_dates()
        start_dt = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        end_dt = datetime.strptime(end_date_str, "%Y-%m-%d").date()

        file_path, selected_filter = QFileDialog.getSaveFileName(self, "Сохранить отчет", "Отчет_по_задачам", "CSV Files (*.csv);;Excel Files (*.xlsx);;PDF Document (*.pdf)")
        if not file_path: return
        
        filtered_tasks = [t for t in self.task_repo.get_all() if hasattr(t, 'deadline') and start_dt <= t.deadline.date() <= end_dt]
        try:
            if selected_filter.startswith("CSV"):
                with open(file_path, 'w', newline='', encoding='utf-8-sig') as f: 
                    writer = csv.writer(f, delimiter=';'); writer.writerow(["Статус", "Клиент", "Задача", "Дедлайн", "История изменений"])
                    for t in filtered_tasks: 
                        deadline_str = t.deadline.strftime("%d.%m.%Y %H:%M") if hasattr(t, 'deadline') else ""
                        t_history = [f"[{h.timestamp.strftime('%d.%m.%Y %H:%M:%S')}] {h.action}" for h in getattr(t, 'history', [])]
                        writer.writerow([getattr(t, 'status', ''), getattr(t, 'client', ''), getattr(t, 'task', ''), deadline_str, " | ".join(t_history)])
            elif selected_filter.startswith("Excel"):
                try: import openpyxl
                except ImportError: QMessageBox.warning(self, "Требуется модуль", "Откройте консоль и введите:\npip install openpyxl"); return
                wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Контракты"; ws.append(["Статус", "Клиент", "Задача", "Дедлайн", "История изменений"])
                for t in filtered_tasks:
                    deadline_str = t.deadline.strftime("%d.%m.%Y %H:%M") if hasattr(t, 'deadline') else ""
                    t_history = [f"[{h.timestamp.strftime('%d.%m.%Y %H:%M:%S')}] {h.action}" for h in getattr(t, 'history', [])]
                    ws.append([getattr(t, 'status', ''), getattr(t, 'client', ''), getattr(t, 'task', ''), deadline_str, " | ".join(t_history)])
                wb.save(file_path)
            elif selected_filter.startswith("PDF"):
                writer = QPdfWriter(file_path); writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4)); writer.setResolution(300); doc = QTextDocument()
                html = "<h1 style='color: #2b2b2b; font-family: sans-serif;'>Отчет по контрактам</h1><table border='1' cellspacing='0' cellpadding='8' width='100%' style='border-collapse: collapse; font-family: sans-serif;'><tr style='background-color: #f2f2f2;'><th>Статус</th><th>Клиент</th><th>Задача</th><th>Дедлайн</th><th>История</th></tr>"
                for t in filtered_tasks:
                    deadline_str = t.deadline.strftime("%d.%m.%Y %H:%M") if hasattr(t, 'deadline') else ""
                    history_html = '<br>'.join([f"[{h.timestamp.strftime('%d.%m.%Y %H:%M:%S')}] {h.action}" for h in getattr(t, 'history', [])])
                    html += f"<tr><td>{getattr(t, 'status', '')}</td><td>{getattr(t, 'client', '')}</td><td>{getattr(t, 'task', '')}</td><td>{deadline_str}</td><td><small>{history_html}</small></td></tr>"
                doc.setHtml(html + "</table>"); doc.print(writer)
            QMessageBox.information(self, "Готово", f"Отчет успешно выгружен!\nЗадач в отчете: {len(filtered_tasks)}")
        except Exception as e: QMessageBox.warning(self, "Ошибка", f"Не удалось сохранить файл:\n{str(e)}")

    def show_timer_expired_toast(self, task):
        client = getattr(task, 'client', 'Без клиента')
        task_name = getattr(task, 'task', 'Без названия')
        
        active_ws = self.main_stack.currentWidget()
        is_mod = getattr(active_ws, 'is_modern_style', False)
        
        dialog = CustomToast(
            f"Клиент: {client}\nЗадача: {task_name}", 
            self.get_theme_palette(), 
            is_modern=is_mod, 
            on_click_callback=self.restore_window, 
            parent=self
        )
        result = dialog.exec()
        if result == 1: events.action_start_work.emit(task)
        elif result == 3: events.action_reschedule_task.emit(task)
        elif result == 4: self.snooze_one_hour(task)
        else: NotificationService.stop_sound()

    def snooze_one_hour(self, task):
        NotificationService.stop_sound()
        current_tz = timezone(timedelta(hours=self.tz_offset))
        new_dt = (datetime.now(current_tz)+timedelta(hours=1)).replace(tzinfo=None)
        self.controller.handle_save_reschedule(task.id,new_dt)

    def add_task(self, *args, is_modern=None):
        active_ws = self.main_stack.currentWidget()
        
        # Полная универсальность: спрашиваем класс диалога у интерфейса
        DialogClass = active_ws.dialog_class
        
        dialog = DialogClass(
            self, 
            title="Новый контракт", 
            tz_offset=self.tz_offset, 
            get_templates_cb=self.controller.get_templates, 
            theme_key=self.current_theme
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            raw_data = dialog.get_task_data()
            if raw_data.get("client", "").strip() or raw_data.get("task", "").strip():
                events.action_add_task.emit(raw_data)

    def trigger_screenshot(self, task_obj=None):
        if not task_obj:
            task_obj = self.get_current_task()
            if not task_obj: return
            
        self._target_screenshot_task = task_obj 
        client_name = getattr(task_obj, "client", "Клиент")
        self.hide()
        QTimer.singleShot(150, lambda: ScreenshotService.take_screenshot(client_name, self.screenshots_dir, self.on_screenshot_captured))
        
    def _start_snipping(self, client_name):
        self.snipper = SnippingWidget(client_name, self.screenshots_dir, self.on_screenshot_captured)
        self.snipper.show()
        
    def on_screenshot_captured(self, file_path):
        self.show()
        if not file_path: return 
        task_obj = getattr(self, '_target_screenshot_task', None) or self.get_current_task()
        if task_obj: events.action_save_screenshot.emit(getattr(task_obj, "id", None), file_path)

    def reschedule_task(self, task_obj=None):
        NotificationService.stop_sound()
        task_obj = task_obj or self.get_current_task()
        if not task_obj: return
        current_date_val = task_obj.deadline.strftime("%d.%m.%Y")
        current_time_val = task_obj.deadline.strftime("%H:%M")
        dialog = RescheduleDialog(self, current_date_val, current_time_val, self.tz_offset)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_dt_dict = dialog.get_new_datetime()
            new_dt = datetime.strptime(f"{new_dt_dict['date']} {new_dt_dict['time']}", "%d.%m.%Y %H:%M")
            events.action_save_reschedule.emit(getattr(task_obj, 'id', None), new_dt)

    def edit_task(self, task_obj=None):
        NotificationService.stop_sound()
        task_obj = task_obj or self.get_current_task()
        if not task_obj: return
        
        active_ws = self.main_stack.currentWidget()
        DialogClass = active_ws.dialog_class
        
        dialog = DialogClass(
            self, 
            title="Редактирование", 
            tz_offset=self.tz_offset, 
            get_templates_cb=self.controller.get_templates, 
            theme_key=self.current_theme
        )
        dialog.set_task_data(task_obj) 
        if dialog.exec() == QDialog.DialogCode.Accepted:
            raw_data = dialog.get_task_data()
            raw_data["_expected_updated_at"] = task_obj.updated_at.isoformat()
            events.action_save_edit_task.emit(getattr(task_obj, "id", None), raw_data)

    def open_bug_report(self):
        dialog = BugReportDialog(self, app_version=self.current_version)
        dialog.exec()
