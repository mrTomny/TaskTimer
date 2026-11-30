# C:\TaskTimer\tabs\sync.py
from datetime import datetime
from tabs.models import Task

class SyncEngine:
    """
    Движок умной двусторонней синхронизации баз данных.
    Решает конфликты на основе времени последнего изменения (updated_at).
    """
    
    @staticmethod
    def merge_databases(local_tasks: list[Task], cloud_tasks: list[Task]) -> list[Task]:
        """
        Объединяет локальные и облачные задачи.
        Возвращает итоговый список задач для сохранения.
        """
        merged_dict = {}

        # 1. Загружаем все локальные задачи (с ПК) в словарь по их UUID
        for task in local_tasks:
            task_id = getattr(task, "id", None)
            if task_id:
                merged_dict[task_id] = task

        # 2. Проходим по всем задачам из Облака (с телефона)
        for cloud_task in cloud_tasks:
            task_id = getattr(cloud_task, "id", None)
            if not task_id:
                continue
                
            # Ситуация А: Задачи нет на ПК, но есть в облаке (создали на телефоне)
            if task_id not in merged_dict:
                merged_dict[task_id] = cloud_task
                
            # Ситуация Б: Задача есть и там, и там -> КОНФЛИКТ!
            else:
                local_task = merged_dict[task_id]
                
                # Получаем метки времени (если их нет, считаем, что задача очень старая)
                local_time = getattr(local_task, 'updated_at', datetime.min)
                cloud_time = getattr(cloud_task, 'updated_at', datetime.min)
                
                # Кто был изменен позже, тот и побеждает
                if cloud_time > local_time:
                    # Облачная версия свежее -> перезаписываем локальную
                    merged_dict[task_id] = cloud_task
                else:
                    # Локальная версия свежее (или они равны) -> оставляем как есть
                    pass

        # Возвращаем объединенный список
        return list(merged_dict.values())