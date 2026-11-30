#widget.py

import re
import json
import os
import difflib
from datetime import datetime, timezone, timedelta

from PyQt6.QtWidgets import (QFrame, QVBoxLayout, QTextBrowser, QLineEdit, QHBoxLayout, QPushButton, QDialog, QProgressBar,)
from PyQt6.QtCore import pyqtSignal, QThread, QTimer

from AI.brain import LocalBrain
from AI.config import AthenaConfig
from tabs.events import events
from tabs.task_context import task_context

# === НОВЫЕ ИМПОРТЫ ЯДРА ===
from AI.core.engine import AthenaCore
from AI.core.executor import AthenaExecutor

class ChatHistoryDialog(QDialog):
    def __init__(self, history_data, ai_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Архив диалогов: {ai_name}")
        self.resize(500, 600)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        browser = QTextBrowser()
        browser.setStyleSheet("background: #1e1e1e; color: #b0c4de; border: none; font-size: 12px; padding: 10px;")
        
        if not history_data:
            browser.append("<i>История пуста...</i>")
        for msg in history_data:
            browser.append(msg)
            
        layout.addWidget(browser)

# =======================================================
# НОВЫЙ ВОРКЕР: Связывает интерфейс и Ядро Хроны в фоне
# =======================================================
class AthenaWorker(QThread):
    message_signal = pyqtSignal(str, bool, bool)
    progress_signal = pyqtSignal(int, int)
    finished_signal = pyqtSignal()
    error_signal = pyqtSignal(str)
    data_changed_signal = pyqtSignal()
    command_ready_signal = pyqtSignal(object)

    def __init__(self, text, task_repo, athena_core, ai_name, selected_task_id=None, parent=None, ):
        super().__init__(parent)
        self.text = text
        self.task_repo = task_repo
        self.athena_core = athena_core
        self.ai_name = ai_name
        self.selected_task_id = selected_task_id

    def run(self):
        try:
            active_tasks = [
                t for t in self.task_repo.get_all()
                if getattr(t, "status", "") not in (
                    "Завершено",
                    "Выполнено",
                    "Архив",
                )
            ]
            
            last_percent = -1

            def progress_callback(downloaded, total):
                nonlocal last_percent
                if not total:
                    return
                percent = int(downloaded * 100 / total)
                if percent != last_percent:
                    last_percent = percent
                    self.progress_signal.emit(downloaded, total)
            
            # В этом потоке ТОЛЬКО думаем.
            # Никаких изменений TaskRepository и Qt-action сигналов.
            command = self.athena_core.process_request(
                self.text,
                active_tasks,
                None,
                self.selected_task_id,
                progress_callback,
            )

            # Передаем готовую команду в главный поток.
            self.command_ready_signal.emit(command)

            if command.ui_text:
                is_event = command.action != "chat"
                self.message_signal.emit(
                    command.ui_text,
                    True,
                    is_event,
                )

        except Exception as e:
            self.error_signal.emit(
                f"<b style='color:#e74c3c'>"
                f"{self.ai_name}:</b> "
                f"Критическая ошибка ядра: {e}"
            )

        finally:
            self.finished_signal.emit()


class SmartAssistantWidget(QFrame):
    data_updated = pyqtSignal()
    request_started = pyqtSignal()
    request_finished = pyqtSignal()
    model_loading_progress = pyqtSignal(int, int)

    def __init__(self, task_repo, get_tz_offset_cb, parent=None):
        super().__init__(parent)
        self.task_repo = task_repo
        self.get_tz_offset = get_tz_offset_cb
        
        paths = AthenaConfig.get_chat_paths()
        self.app_dir = AthenaConfig.get_athena_dir()
        self.chat_log_file = paths["history"]
        self.chat_history_data = []
        self.ai_name = "Хрона"
        self.visual_callback = None
        
        self.clients_file = os.path.join(self.app_dir, "athena_clients.json")
        self.custom_clients = self.load_custom_clients()
        
        # === ИНИЦИАЛИЗИРУЕМ ЯДРО ===
        self.athena_core = AthenaCore()
        self.brain = self.athena_core.brain

        # Постоянный Executor живёт вместе с виджетом Хроны.
        # Благодаря этому состояние undo сохраняется между командами.
        self.athena_executor = AthenaExecutor(
            task_repo=self.task_repo,
            ui_callback=lambda msg, is_event=False: self.add_message(
                msg,
                True,
                is_event,
            ),
            delete_ui_callback=lambda task: events.action_delete_task.emit(task),
        )

        self.setObjectName("chatContainer")
        
        self.setObjectName("chatContainer")
        self.setup_ui()
        self.load_chat_history()
        self.analyze_database(silent=True)
        
    def load_custom_clients(self):
        if os.path.exists(self.clients_file):
            try:
                with open(self.clients_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception: pass
        return []

    def save_custom_clients(self):
        try:
            with open(self.clients_file, 'w', encoding='utf-8') as f:
                json.dump(self.custom_clients, f, ensure_ascii=False, indent=4)
        except Exception as e: print(f"Ошибка сохранения словаря: {e}")
            
    def analyze_database(self, silent=False):
        all_tasks = self.task_repo.get_all()
        added_clients = 0
        for t in all_tasks:
            client = str(getattr(t, 'client', '')).strip()
            if client and len(client) > 2 and client not in self.custom_clients:
                self.custom_clients.append(client)
                added_clients += 1
                
        if added_clients > 0: self.save_custom_clients()
        if not silent:
            self.add_message(f"<b style='color:#3498db'>{self.ai_name}:</b> [ИНДЕКСАЦИЯ] Добавлено новых клиентов: {added_clients}. Теперь я знаю {len(self.custom_clients)} контрагентов.")

    def load_chat_history(self):
        if os.path.exists(self.chat_log_file):
            try:
                with open(self.chat_log_file, 'r', encoding='utf-8') as f:
                    self.chat_history_data = json.load(f)
                    
                    # === КОММЕНТИРУЕМ ЗАГРУЗКУ В ВИЗУАЛЬНЫЙ ЧАТ ===
                    # for msg in self.chat_history_data[-15:]:
                    #     self.chat_history.append(msg)
                    # ==============================================
                    
            except Exception: pass
            
        # Оставляем только приветственное сообщение Хроны
        self.chat_history.append(f"<br><b style='color:#2ecc71'>{self.ai_name}:</b> Системы онлайн. Я готова к работе.")

    def add_message(self, text, save=True, is_event=False):
        self.chat_history.append(text)
        
        if self.ai_name in text and "Вы:" not in text:
            mode = self.combo_voice.currentText()
            if mode == "Озвучивать всё" or (mode == "Только события" and is_event):
                from AI.voice import speak_text
                speak_text(text)

        if save:
            self.chat_history_data.append(text)
            if len(self.chat_history_data) > 500: 
                self.chat_history_data.pop(0)
            
            import threading
            data_copy = list(self.chat_history_data)
            filepath = self.chat_log_file
            
            def save_to_disk(data, path):
                try:
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump(data, f, ensure_ascii=False, indent=4)
                except: pass
                    
            threading.Thread(target=save_to_disk, args=(data_copy, filepath), daemon=True).start()

    def setup_ui(self):
        self.setStyleSheet("background: rgba(0, 0, 0, 0.15); border-radius: 8px; border: 1px solid rgba(255,255,255,0.05);")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        self.chat_history = QTextBrowser()
        self.chat_history.setStyleSheet("background: transparent; border: none; color: #b0c4de; font-size: 11px;")
        
        self.model_progress = QProgressBar()
        self.model_progress.setRange(0, 100)
        self.model_progress.setValue(0)
        self.model_progress.setTextVisible(True)
        self.model_progress.setFormat("Загрузка модели Хроны...")
        self.model_progress.setVisible(False)
        self.model_progress.setMinimumHeight(22)
        
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Введите команду для Хроны...")
        self.chat_input.setStyleSheet("""
            QLineEdit { background: rgba(255,255,255,0.05); color: white; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 8px; font-size: 12px; }
            QLineEdit:focus { border: 1px solid #3498db; background: rgba(255,255,255,0.1); }
        """)
        self.chat_input.returnPressed.connect(self.process_input)

        self.btn_history = QPushButton("📜")
        self.btn_history.setToolTip("Открыть историю диалогов")
        self.btn_history.setFixedSize(32, 32)
        
        from PyQt6.QtWidgets import QComboBox
        self.combo_voice = QComboBox()
        self.combo_voice.addItems(["Озвучивать всё", "Только события", "Без звука"])
        
        style = """
            QPushButton { background: rgba(255,255,255,0.05); color: white; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; font-size: 16px; }
            QPushButton:hover { background: rgba(255,255,255,0.1); border: 1px solid #3498db; }
            QComboBox { background: rgba(255,255,255,0.05); color: white; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 4px; font-size: 11px; }
        """
        self.btn_history.setStyleSheet(style)
        self.combo_voice.setStyleSheet(style)
        self.btn_history.clicked.connect(self.show_history_dialog)

        input_layout = QHBoxLayout()
        input_layout.setSpacing(5)
        input_layout.addWidget(self.chat_input, stretch=1)
        input_layout.addWidget(self.combo_voice)
        input_layout.addWidget(self.btn_history)

        layout.addWidget(self.chat_history, stretch=1)
        layout.addWidget(self.model_progress)
        layout.addLayout(input_layout)

    def show_history_dialog(self):
        dialog = ChatHistoryDialog(self.chat_history_data, self.ai_name, self)
        dialog.exec()

    def apply_theme(self, palette):
        bg = palette.get('menu_bg', '#1e1e1e')
        border = palette.get('version', '#555')
        text = palette.get('menu_fg', '#fff')
        self.setStyleSheet(f"background: {bg}; border-radius: 8px; border: 1px solid {border};")
        self.chat_input.setStyleSheet(f"""
            QLineEdit {{ background: rgba(255,255,255,0.05); color: {text}; border: 1px solid {border}; border-radius: 6px; padding: 8px; font-size: 12px; }}
            QLineEdit:focus {{ border: 1px solid {palette.get('in_progress', '#3498db')}; background: rgba(255,255,255,0.1); }}
        """)
        self.btn_history.setStyleSheet(f"""
            QPushButton {{ background: rgba(255,255,255,0.05); color: {text}; border: 1px solid {border}; border-radius: 6px; font-size: 16px; }}
            QPushButton:hover {{ border: 1px solid {palette.get('in_progress', '#3498db')}; background: rgba(255,255,255,0.1); }}
        """)
    
    def find_relevant_task(self, query_text):
        active_tasks = [t for t in self.task_repo.get_all() if getattr(t, 'status', '') not in ("Завершено", "Выполнено")]
        if not active_tasks: return None
        
        query_words = [w.lower() for w in query_text.split() if len(w) > 2 or w.isdigit() or w.lower() == "1с"]
        best_task, highest_score = None, 0
        
        for task in active_tasks:
            score = 0
            client = str(getattr(task, 'client', '')).lower()
            desc = str(getattr(task, 'task', '')).lower()
            
            if client and client != "новый клиент":
                client_roots = [cw[:-1] if len(cw) > 3 else cw for cw in client.split()]
                query_words_all = query_text.lower().replace(',', ' ').replace('.', ' ').split()
                client_match = True
                for cr in client_roots:
                    if not any(w.startswith(cr) for w in query_words_all):
                        client_match = False; break
                if client_match: score += 50 + (len(client) * 5)
                        
            for qw in query_words:
                if qw in client: score += 10
                elif qw in desc: score += 5
                elif difflib.get_close_matches(qw, (client + " " + desc).split(), n=1, cutoff=0.7): score += 3

            if score > highest_score:
                highest_score = score
                best_task = task
        return best_task if highest_score > 0 else None
    
    def find_all_relevant_tasks(self, query_text):
        active_tasks = [t for t in self.task_repo.get_all() if getattr(t, 'status', '') not in ("Завершено", "Выполнено")]
        if not active_tasks: return []
        
        tz_offset = self.get_tz_offset()
        current_tz = timezone(timedelta(hours=tz_offset))
        today = datetime.now(current_tz).date()
        
        found_tasks = []
        if "сегодня" in query_text:
            for t in active_tasks:
                dl = getattr(t, 'deadline', None)
                if dl and (dl.date() if hasattr(dl, 'date') else dl) == today:
                    found_tasks.append(t)
        return found_tasks
        
    def _update_model_progress(self, downloaded, total):
        print(f"[Athena UI] progress callback: {downloaded}/{total}")
        if not total:
            return
        percent = downloaded * 100 / total
        downloaded_mb = downloaded / 1024 / 1024
        total_mb = total / 1024 / 1024
        self.model_progress.setVisible(True)
        self.model_loading_progress.emit(downloaded, total)
        self.model_progress.setValue(int(percent))
        self.model_progress.setFormat(f"Загрузка модели Хроны: {percent:.1f}% ({downloaded_mb:.0f} / {total_mb:.0f} MB)")

    def process_input(self):
        text = self.chat_input.text().strip()
        if not text: return
        self.chat_input.clear()
        self.add_message(f"<br><b style='color:#3498db'>Вы:</b> {text}")
        
        text_lower = text.lower()

        # Единственные вещи, которые интерфейс обрабатывает сам — это смена своего имени и обучение мозга
        if text_lower.startswith("назови себя"):
            new_name = text[11:].strip().strip(":")
            if new_name:
                self.ai_name = new_name.capitalize()
                self.save_ai_name(self.ai_name)
                self.add_message(f"<b style='color:#f1c40f'>{self.ai_name}:</b> Имя принято! Теперь обращайтесь ко мне так.")
            return

        if text_lower.startswith("ошибка:"):
            parts = text_lower.replace("ошибка:", "").split(" это ")
            if len(parts) == 2:
                phrase, user_intent = parts[0].strip(), parts[1].strip()
                # Вызываем обучение через ядро
                self.athena_core.brain.teach(phrase, user_intent)
                self.add_message(f"<b style='color:#9b59b6'>{self.ai_name}:</b> Запомнил! Фраза «{phrase}» означает «{user_intent}».")
            return

        # Получаем выбранную задачу из глобального контекста.
        # Никаких поисков current_task по интерфейсам.
        selected_task_id = task_context.get_task_id()

        if selected_task_id:
            selected_task = self.task_repo.get_by_id(selected_task_id)

            if not selected_task:
                task_context.clear()
                selected_task_id = None

        self.request_started.emit()
        self.chat_input.setPlaceholderText("Хрона думает...")
        self.chat_input.setEnabled(False)
        if callable(self.visual_callback):
            self.visual_callback("thinking")
        visual_callback = getattr(self, "athena_visual_state_callback", None)
        if visual_callback:
            visual_callback("thinking")
        
        # Передаем запрос Воркеру, и забываем о нем! Интерфейс больше ничего не решает.
        self.athena_thread = AthenaWorker(text, self.task_repo, self.athena_core, self.ai_name, selected_task_id, parent=self,)
        self.athena_thread.command_ready_signal.connect(self._execute_athena_command)
        
        self.athena_thread.message_signal.connect(self._on_athena_message)
        self.athena_thread.message_signal.connect(lambda *_: visual_callback("speaking") if visual_callback else None)
        self.athena_thread.progress_signal.connect(self._update_model_progress)
        self.athena_thread.error_signal.connect(lambda msg: self.add_message(msg))
        self.athena_thread.data_changed_signal.connect(self.data_updated.emit)
        
        
        def on_athena_finished():
            if visual_callback:
                visual_callback("idle")
            self.model_progress.setVisible(False)
            self.request_finished.emit()
            self.chat_input.setPlaceholderText("Введите команду для Хроны...")
            self.chat_input.setEnabled(True)
            self.chat_input.setFocus()
            
            if callable(self.visual_callback):
                QTimer.singleShot(700, lambda: self.visual_callback("idle"))
            
        self.athena_thread.finished_signal.connect(on_athena_finished)
        self.athena_thread.start()
    
    def _on_athena_message(self, text, is_ai=True, is_event=False):
                if callable(self.visual_callback) and is_ai:
                    self.visual_callback("speaking")
                self.add_message(text, is_ai, is_event)
    
    def _execute_athena_command(self, command):
        """
        Выполняет готовую команду Хроны в главном GUI-потоке.

        AI/QThread только формирует AthenaCommand.
        Изменение задач, базы и Qt-событий происходит здесь.
        """
        try:
            data_changed = self.athena_executor.execute(command)

            if data_changed:
                self.athena_core.remember_executed_command(
                    command
                )
                self.data_updated.emit()

        except Exception as e:
            self.add_message(
                f"<b style='color:#e74c3c'>"
                f"Хрона:</b> Ошибка выполнения команды: {e}"
            )