import os
import unittest
import tempfile
from datetime import datetime
from tabs.models import Task
from tabs.database import DatabaseManager
from tabs.repository import TaskRepository
from tabs.services import TaskService

class TestTaskTimerLogic(unittest.TestCase):
    
    def setUp(self):
        """Создаем уникальную базу для каждого отдельного теста."""
        self._temporary = tempfile.TemporaryDirectory(prefix='TaskTimer4-logic-')
        self.test_db_file = os.path.join(self._temporary.name, 'tasks.db')
        if os.path.exists(self.test_db_file):
            try:
                os.remove(self.test_db_file)
            except OSError:
                pass
            
        self.db_manager = DatabaseManager(self.test_db_file)
        self.repo = TaskRepository(self.db_manager)

    def tearDown(self):
        """Гарантированно удаляем файл базы после завершения теста."""
        self._temporary.cleanup()

    def test_repository_crud(self):
        """Тест базовых операций репозитория (Добавление, чтение, обновление, удаление)."""
        task = Task(client="ТестКлиент", task="Тестовая задача", status="Ожидание")
        
        # 1. Добавление
        self.repo.add(task)
        all_tasks = self.repo.get_all()
        self.assertEqual(len(all_tasks), 1)
        self.assertEqual(all_tasks[0].client, "ТестКлиент")

        # 2. Поиск по ID
        found_task = self.repo.get_by_id(task.id)
        self.assertIsNotNone(found_task)
        self.assertEqual(found_task.task, "Тестовая задача")

        # 3. Обновление
        found_task.status = "В работе"
        found_task.color = "#e74c3c"
        self.repo.update(found_task)
        
        updated_task = self.repo.get_by_id(task.id)
        self.assertEqual(updated_task.status, "В работе")
        self.assertEqual(updated_task.color, "#e74c3c")

        # 4. Удаление
        self.repo.delete(task.id)
        self.assertEqual(len(self.repo.get_all()), 0)

    def test_calculate_next_month_date(self):
        """Тест безопасного переноса дедлайна на месяц вперед (краевые случаи с днями)."""
        # Existing business rule: a weekend deadline moves back to Friday.
        self.assertEqual(TaskService.calculate_next_month_date("15.01.2026"), "13.02.2026")
        self.assertEqual(TaskService.calculate_next_month_date("10.12.2026"), "08.01.2027")
        self.assertEqual(TaskService.calculate_next_month_date("31.01.2026"), "27.02.2026")
        self.assertEqual(TaskService.calculate_next_month_date("31.03.2026"), "30.04.2026")

    def test_task_service_lifecycle(self):
        """Тест жизненного цикла задачи через TaskService (статусы, таймер, история)."""
        task = Task(
            client="Клиент А",
            task="Проверка сервиса",
            deadline=datetime(2026, 8, 1, 12, 0),
            status="Ожидание"
        )
        
        # 1. Взятие в работу
        TaskService.start_work(task, tz_offset=3)
        self.assertEqual(task.status, "В работе")
        self.assertTrue(bool(task.active_since))
        self.assertEqual(len(task.history), 1)
        
        # 2. Успешное завершение (авто-перенос дедлайна и возврат в Ожидание)
        TaskService.mark_success(task)
        self.assertEqual(task.status, "Ожидание")
        self.assertEqual(task.deadline.strftime("%d.%m.%Y"), "01.09.2026")
        self.assertEqual(len(task.history), 2)

    def test_database_persistence(self):
        """Тест сохранения данных при перезагрузке репозитория (имитация перезапуска приложения)."""
        task = Task(client="Персистентность", task="Сохранение в SQLite", color="#2ecc71")
        self.repo.add(task)
        
        # Создаем новый репозиторий, использующий тот же файл БД
        new_repo = TaskRepository(self.db_manager)
        tasks = new_repo.get_all()
        
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].client, "Персистентность")
        self.assertEqual(tasks[0].color, "#2ecc71")

if __name__ == "__main__":
    unittest.main()
