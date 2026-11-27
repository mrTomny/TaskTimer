import re
from datetime import datetime
from tabs.logger import log
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView)
from PyQt6.QtCore import Qt
from tabs.utils import format_time_spent, extract_spent_time_from_history
from tabs.models import Task, HistoryEvent

class ArchiveTab(QWidget):
    # ДОБАВЬ parent=None в скобки
    def __init__(self, parent=None): 
        # ПЕРЕДАЙ parent в super()
        super().__init__(parent)
        
        self.tasks_data = [] # Здесь будем хранить задачи, переданные извне
        
        self.layout = QVBoxLayout(self)

        # 1. Поле для поиска
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Начни вводить текст для поиска...")
        self.search_input.textChanged.connect(self.refresh_table) 
        self.layout.addWidget(self.search_input)

        # 2. Таблица с результатами
        self.table = QTableWidget()
        self.table.setColumnCount(4) 
        self.table.setHorizontalHeaderLabels(["Дата", "Клиент", "Задача", "Затрачено"])
        
        # ЗАПРЕТ НА РЕДАКТИРОВАНИЕ
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch) 
        
        self.layout.addWidget(self.table)

    def update_data(self, tasks):
        """Этот метод будет вызываться из главного окна для передачи актуальных данных"""
        self.tasks_data = tasks
        self.refresh_table()

    def refresh_table(self):
        search_text = self.search_input.text().lower()
        self.table.setRowCount(0) 

        try:
            rows_to_display = []
            
            for task_obj in self.tasks_data:
                deadline_dt = getattr(task_obj, "deadline", None)
                main_date = deadline_dt.strftime("%d.%m.%Y") if isinstance(deadline_dt, datetime) else ""
                
                client = getattr(task_obj, "client", "")
                task_name = getattr(task_obj, "task", "")
                current_time_spent = getattr(task_obj, "time_spent", 0)
                status = getattr(task_obj, "status", "")
                history_logs = getattr(task_obj, "history", [])
                
                # --- СТАЛО: Вызываем функцию парсинга в одну строку ---
                fallback = main_date or datetime.now().strftime("%d.%m.%Y")
                spent_per_date = extract_spent_time_from_history(history_logs, fallback)

                # Формируем список дат завершенных этапов.
                # completed_dates хранит историю циклов даже тогда,
                # когда сама задача уже перенесена обратно в "Ожидание".
                all_completed_dates = set(spent_per_date.keys())

                
                
                completed_dates = getattr(task_obj, "completed_dates", None) or []

                

                for completed_date in completed_dates:
                    all_completed_dates.add(completed_date)

                # Для окончательно закрытой задачи без completed_dates
                # используем основной дедлайн как резервную дату.
                if (
                    not completed_dates
                    and status in ("Успешно", "Выполнено", "Завершено")
                    and main_date
                ):
                    all_completed_dates.add(main_date)
                        
                # Если дат нет (задача в работе, но время еще не списывали) — пропускаем её
                if not all_completed_dates:
                    continue
                        
                # Формируем строки для архива
                for d in all_completed_dates:
                    spent_str = spent_per_date.get(d, "")
                    if not spent_str:
                        spent_str = format_time_spent(current_time_spent) if current_time_spent > 0 else "0м"
                        
                    rows_to_display.append((d, client, task_name, spent_str, task_obj))
            
            def get_sort_key(row_data):
                date_str = row_data[0]
                try:
                    return datetime.strptime(date_str, "%d.%m.%Y")
                except ValueError:
                    return datetime.min

            # Сортируем от новых к старым
            rows_to_display.sort(key=get_sort_key, reverse=True)
            
            # Теперь распаковываем 5 элементов, включая task_obj
            for date, client, task_name, spent_str, task_obj in rows_to_display:
                if search_text in task_name.lower() or search_text in date.lower() or search_text in client.lower():
                    row_position = self.table.rowCount()
                    self.table.insertRow(row_position)
                    
                    # Создаем ячейку для даты и прячем в нее объект задачи
                    item_date = QTableWidgetItem(date)
                    item_date.setData(Qt.ItemDataRole.UserRole, task_obj)
                    
                    self.table.setItem(row_position, 0, item_date)
                    self.table.setItem(row_position, 1, QTableWidgetItem(client)) 
                    self.table.setItem(row_position, 2, QTableWidgetItem(task_name))
                    self.table.setItem(row_position, 3, QTableWidgetItem(spent_str))
                    
        except Exception as e:
            log.error(f"Ошибка загрузки архива: {e}")
            
    def apply_theme(self, palette):
        bg = palette.get("menu_bg", "#07111f")
        panel = palette.get("panel_bg", "#0b1728")
        input_bg = palette.get("input_bg", "#091522")
        fg = palette.get("menu_fg", "#eef6ff")
        muted = palette.get("history_fg", "#7f9ab8")
        accent = palette.get("in_progress", "#229dff")
        border = palette.get("border", "#1b3854")
        sel = palette.get("menu_sel", "#12304d")

        self.setStyleSheet(f"""
            ArchiveTab {{ background:{bg}; }}

            QLineEdit {{
                background:{input_bg};
                color:{fg};
                border:1px solid {border};
                border-radius:9px;
                padding:9px 12px;
                font-size:12px;
            }}

            QLineEdit:focus {{ border:1px solid {accent}; }}

            QTableWidget {{
                background:{panel};
                color:{fg};
                border:1px solid {border};
                border-radius:10px;
                gridline-color:transparent;
                selection-background-color:{sel};
                selection-color:{fg};
                font-size:12px;
            }}

            QHeaderView::section {{
                background:{input_bg};
                color:{muted};
                border:none;
                border-bottom:1px solid {border};
                padding:9px 8px;
                font-size:10px;
                font-weight:bold;
            }}

            QTableWidget::item {{
                padding:7px;
                border-bottom:1px solid {border};
            }}

            QTableWidget::item:selected {{
                background:{sel};
                color:{fg};
            }}
        """)

        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

    
    def show_context_menu(self, pos):
        main_win = self.window()
        if getattr(main_win, 'dev_mode', False):
            from tabs.dev_tools import show_dev_context_menu
            show_dev_context_menu(self.table, pos, getattr(main_win, 'task_repo', None))