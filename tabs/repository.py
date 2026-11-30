"""Active-task cache; SQLite commit always precedes publication to the UI."""
from copy import deepcopy
from datetime import datetime
from tabs.models import Task
from tabs.database import DatabaseManager
from tabs.change_journal import ChangeConflict

DONE = frozenset(('Завершено', 'Успешно', 'Выполнено'))


class TaskRepository:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
        self._committed_cache = {'tasks': [], 'versions': {}}
        self.force_reload()

    def _cache(self):
        command = self.db.journal.current
        if command is None:
            return self._committed_cache
        caches = command.setdefault('repository_caches', {})
        if self not in caches:
            # Cached objects are never edited in place: readers receive copies
            # and _publish replaces the changed object. Copy the containers,
            # without cloning every unchanged task/history on each keystroke.
            staged = {'tasks': list(self._committed_cache['tasks']),
                      'versions': dict(self._committed_cache['versions'])}
            caches[self] = staged
            def publish():
                self._committed_cache = staged
            command['after_commit'].append(publish)
        return caches[self]

    @property
    def _tasks(self):
        return self._cache()['tasks']

    @_tasks.setter
    def _tasks(self, value):
        self._cache()['tasks'] = value

    @property
    def _versions(self):
        return self._cache()['versions']

    @_versions.setter
    def _versions(self, value):
        self._cache()['versions'] = value

    @staticmethod
    def _versioned(task, row):
        task = deepcopy(task)
        task._repository_version = dict(row)
        return task

    def _loaded(self, filter_type):
        return [self._versioned(self.db._task_from_row(row), row)
                for row in self.db.load_task_rows(filter_type)]

    def get_all(self) -> list[Task]:
        cache = self._cache()
        return [self._versioned(t, cache['versions'][t.id])
                for t in cache['tasks'] if not t.deleted]

    def get_archive(self) -> list[Task]:
        return self._loaded('archive')

    def get_all_with_deleted(self) -> list[Task]:
        return self._loaded('all')

    def get_by_id(self, task_id: str):
        cache = self._cache()
        task = next((t for t in cache['tasks'] if t.id == task_id), None)
        if task is not None:
            return self._versioned(task, cache['versions'][task.id])
        row = self.db.task_row(task_id)
        if row is None:
            return None
        self._versions[task_id] = row
        return self._versioned(self.db._task_from_row(row), row)

    def _publish(self, task):
        row = self.db.task_row(task.id)
        task._repository_version = dict(row)
        self._tasks = [t for t in self._tasks if t.id != task.id]
        if task.status not in DONE and not task.deleted:
            self._tasks.append(deepcopy(task))
        self._versions[task.id] = row

    def add(self, task: Task):
        candidate = deepcopy(task)
        candidate.updated_at = datetime.now()
        with self.db.command('Создание задачи'):
            self.db.upsert_task(candidate, expected=None)
            self._publish(candidate)
        task._repository_version = dict(candidate._repository_version)
        task.updated_at = candidate.updated_at
        return candidate

    def update(self, task: Task):
        candidate = deepcopy(task)
        candidate.updated_at = datetime.now()
        expected = getattr(task, '_repository_version', self._versions.get(task.id))
        if expected is None:
            expected = self.db.task_row(task.id)
            if expected is None:
                raise ChangeConflict('Задача отсутствует; обновление не создаёт новую запись')
        with self.db.command('Изменение задачи'):
            self.db.upsert_task(candidate, expected=expected)
            self._publish(candidate)
        task._repository_version = dict(candidate._repository_version)
        task.updated_at = candidate.updated_at
        return candidate

    def delete(self, task_id: str):
        task = self.get_by_id(task_id)
        if task is None or task.deleted:
            return
        task.deleted = True
        self.update(task)

    def _save(self):
        # Legacy callers supply an active subset. Never delete omitted rows.
        self.db.save_tasks(self._tasks)
        self.force_reload()

    def force_reload(self):
        # Objects and optimistic versions must come from the same SELECT;
        # a concurrent writer cannot supply a newer version for stale content.
        rows = self.db.load_task_rows(filter_type='active')
        tasks = [self.db._task_from_row(row) for row in rows]
        self._tasks = tasks
        self._versions = {row['id']: row for row in rows}
