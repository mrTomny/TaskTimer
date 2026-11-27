import json
import os
from PyQt6.QtWidgets import QMenu, QMessageBox, QInputDialog
from PyQt6.QtCore import Qt
from tabs.logger import log
from tabs.events import events

SETTINGS_FILE = "settings.json"

def load_athena_url():
    """Читает URL личной Хроны из настроек."""
    if not os.path.exists(SETTINGS_FILE):
        return ""
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            settings = json.load(f)
            return settings.get("personal_athena_host", "")
    except (json.JSONDecodeError, IOError):
        return ""

def save_athena_url(url):
    """Сохраняет URL личной Хроны в настройки, не затирая другие данные."""
    settings = {}
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                settings = json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
            
    settings["personal_athena_host"] = url
    
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4, ensure_ascii=False)

def show_dev_context_menu(widget, pos, task_repo):
    """Отображает скрытое меню разработчика."""
    item = widget.itemAt(pos)
    if not item: return

    data = item.data(Qt.ItemDataRole.UserRole)
    if not data: return
    
    task_id = data if isinstance(data, str) else getattr(data, 'id', None)
    task_obj = task_repo.get_by_id(task_id)
    
    if not task_obj: return

    menu = QMenu(widget)
    menu.setStyleSheet("""
        QMenu { background-color: #2b2b2b; color: white; border: 1px solid #444; border-radius: 6px; font-family: 'Segoe UI'; font-size: 13px; }
        QMenu::item { padding: 8px 20px; border-radius: 4px; }
        QMenu::item:selected { background-color: #e74c3c; }
    """)

    delete_action = menu.addAction("⚠️ DEV: Удалить задачу навсегда")
    athena_action = menu.addAction("🧠 DEV: Подключить личную Хрону")

    action = menu.exec(widget.mapToGlobal(pos))

    if action == delete_action:
        task_name = getattr(task_obj, 'task', 'Без названия')
        reply = QMessageBox.warning(
            widget,
            "Режим разработчика",
            f"Точно удалить задачу «{task_name}» навсегда?\nЭто действие нельзя отменить.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                task_repo.delete(task_id)
                log.info(f"[DEV TOOLS] Задача {task_id} удалена разработчиком.")
                events.data_changed.emit() 
            except Exception as e:
                QMessageBox.critical(widget, "Ошибка", f"Не удалось удалить:\n{e}")

    elif action == athena_action:
        current_url = load_athena_url()
        text, ok = QInputDialog.getText(
            widget, 
            "Настройка личной Хроны",
            "Введите адрес (например, http://127.0.0.1:8080).\nОставьте пустым для встроенной Gemini:",
            text=current_url
        )
        
        if ok:
            clean_url = text.strip()
            save_athena_url(clean_url)
            if clean_url:
                log.info(f"[DEV TOOLS] Подключена личная Хрона: {clean_url}")
                QMessageBox.information(widget, "Успех", f"Маршрутизация переключена на локальный ИИ:\n{clean_url}")
            else:
                log.info("[DEV TOOLS] Личная Хрона отключена, возврат к Gemini.")
                QMessageBox.information(widget, "Успех", "Возврат к базовой встроенной Хроне.")