"""Qt-independent regression for local list routing and read-only behavior."""
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch
import unittest

from unified_v4.athena_reminders import ReminderCommands, LIST_COMMAND


class ReminderCommandAliases(unittest.TestCase):
    def setUp(self):
        self.bridge = Mock()
        self.bridge.host = SimpleNamespace(tz_offset=0)
        self.engine = Mock()
        self.engine.outstanding.return_value = [{
            'id': 'a' * 32, 'state': 'pending',
            'due_at': '2026-11-27T21:00:00+00:00',
        }]
        self.engine.describe.return_value = 'Проверить документы'
        self.on_action = Mock()
        self.commands = ReminderCommands(self.bridge, self.engine, on_action=self.on_action)
        self.current = datetime(2026, 11, 27, 20, 30, tzinfo=timezone.utc)

    def test_both_names_return_same_local_read_only_list(self):
        responses = []
        with patch('unified_v4.athena_reminders.now', return_value=self.current):
            for command in (LIST_COMMAND, 'Напоминания Эйры', 'Напоминания Афины', 'НАПОМИНАНИЯ ХРОНЫ', 'НАПОМИНАНИЯ ЭЙРЫ', 'НАПОМИНАНИЯ АФИНЫ'):
                with self.subTest(command=command):
                    self.bridge._append.reset_mock()
                    self.assertTrue(self.commands.handle(command))
                    self.assertEqual(self.bridge._append.call_count, 2)
                    self.bridge._append.assert_any_call('user', command)
                    role, response = self.bridge._append.call_args.args
                    self.assertEqual(role, 'athena')
                    self.assertIn('Следующий сигнал', response)
                    responses.append(response)
        self.assertTrue(all(response == responses[0] for response in responses))
        self.engine.act.assert_not_called()
        self.engine.manual.assert_not_called()
        self.on_action.assert_not_called()

    def test_hint_only_displays_current_name(self):
        self.assertEqual(self.commands.hint()[1], [LIST_COMMAND])

    def test_empty_list_and_unrelated_prompt(self):
        self.engine.outstanding.return_value = []
        self.assertTrue(self.commands.handle('Напоминания Афины'))
        self.assertIn('Активных напоминаний пока нет', self.bridge._append.call_args.args[1])
        self.bridge._append.reset_mock()
        self.assertFalse(self.commands.handle('Расскажи о напоминаниях'))
        self.bridge._append.assert_not_called()
