import unittest
from datetime import timedelta
import tests_core.test_working_settings as fixtures


class ConfirmedCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixtures.WorkingSettings.setUpClass();cls.app=fixtures.WorkingSettings.app
    def setUp(self):
        self.fixture=fixtures.WorkingSettings();self.fixture.app=self.app;self.fixture.setUp()
        from tabs.repository import TaskRepository
        from tabs.controller import AppController
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        self.host=self.fixture.host;self.host.tz_offset=4
        self.repo=TaskRepository(self.fixture.db)
        self.host.controller=AppController(self.repo,self.fixture.db,lambda:self.host.tz_offset)
        self.bridge=AthenaSharedConversation(self.host,self.repo)
    def tearDown(self):
        self.bridge.shutdown();self.host.controller.shutdown();self.fixture.tearDown();self.fixture.doCleanups()
    def confirm(self):return self.bridge.submit(self.bridge.action_hint()[1][0])
    def test_creation_requires_confirmation_and_repeated_confirmation_does_not_duplicate(self):
        self.assertTrue(self.bridge.submit('Создай задачу "Сверить документы" для "Клиент" на завтра в 15:00'))
        self.assertEqual(self.repo.get_all(),[])
        command=self.bridge.action_hint()[1][0];self.bridge.submit(command)
        self.assertEqual(len(self.repo.get_all()),1)
        self.bridge.submit(command);self.assertEqual(len(self.repo.get_all()),1)
        self.bridge.submit(self.bridge.action_hint()[1][0]);self.assertEqual(self.repo.get_all(),[])
    def test_reschedule_exact_task_and_undo(self):
        from tabs.models import Task
        from tabs.time_service import now
        task=Task(task='Точное имя',deadline=now(4)+timedelta(days=1));self.repo.add(task)
        self.bridge.submit('Перенеси "Точное имя" на завтра в 16:30');self.confirm()
        self.assertEqual(self.repo.get_by_id(task.id).deadline.hour,16)
        self.bridge.submit(self.bridge.action_hint()[1][0])
        self.assertEqual(self.repo.get_by_id(task.id).deadline,task.deadline)
    def test_duplicate_name_and_invalid_date_do_not_write(self):
        from tabs.models import Task
        self.repo.add(Task(task='Совпадение'));self.repo.add(Task(task='Совпадение'))
        self.bridge.submit('Перенеси "Совпадение" на завтра в 16:30')
        self.assertIsNone(self.bridge.commands().pending)
        self.bridge.submit('Создай задачу "Bad" на 31.02.2026 в 16:00')
        self.assertEqual(len(self.repo.get_all()),2)
    def test_stale_task_and_timezone_refuse_confirmation(self):
        from tabs.models import Task
        task=Task(task='Selected');self.repo.add(task);self.bridge.context_provider=lambda:self.repo.get_by_id(task.id)
        self.bridge.submit('Перенеси выбранную задачу на завтра в 15:00')
        self.host.controller.handle_update_task_notes(task.id,'Changed after preview');self.confirm()
        self.assertEqual(self.repo.get_by_id(task.id).deadline,task.deadline)
        self.bridge.submit('Создай задачу "New" на завтра в 15:00');self.host.tz_offset=3;self.confirm()
        self.assertEqual(len(self.repo.get_all()),1)
    def test_no_undo_token_cannot_cancel_a_manual_action(self):
        from tabs.models import Task
        task=Task(task='Manual');self.repo.add(task)
        self.bridge.submit('Отменить изменение Афины None')
        self.assertIsNotNone(self.repo.get_by_id(task.id))

    def test_chat_undo_does_not_undo_later_user_change(self):
        self.bridge.submit('Создай задачу "New" на завтра в 15:00');self.confirm()
        command=self.bridge.action_hint()[1][0];task=self.repo.get_all()[0]
        self.host.controller.handle_update_task_notes(task.id,'Later manual edit')
        self.bridge.submit(command)
        self.assertEqual(self.repo.get_by_id(task.id).notes,'Later manual edit')
