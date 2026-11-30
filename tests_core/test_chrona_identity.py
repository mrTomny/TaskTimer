"""Identity and compatibility regressions independent of Qt and storage."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from pathlib import Path
from unified_v4.assistant_identity import ASSISTANT_NAME, assistant_display_text
from unified_v4.athena_commands import AthenaCommands, HELP, HELP_TEXT
from mini_players_v4.athena_chat_runtime import contextual_prompt

ROOT = Path(__file__).resolve().parents[1]

class ChronaIdentity(TestCase):
    def test_name_and_legacy_labels(self):
        self.assertEqual(ASSISTANT_NAME, 'Хрона')
        for name in ('Афина', 'Эйра', 'Хрона'):
            self.assertEqual(assistant_display_text(name + ': привет'), 'Хрона: привет')
        self.assertEqual(assistant_display_text('Пользователь упомянул Эйра: текст'), 'Пользователь упомянул Эйра: текст')

    def test_prompt_keeps_history_roles_and_user_text(self):
        history = [{'role':'user','text':'Эйра: это цитата'}, {'role':'athena','text':'Афина: привет'}]
        prompt = contextual_prompt('Кто ты?', history)
        self.assertIn('Ты Хрона (Chrona)', prompt)
        self.assertIn('Пользователь: Эйра: это цитата', prompt)
        self.assertIn('Хрона: Хрона: привет', prompt)
        self.assertEqual(history[1]['text'], 'Афина: привет')

    def test_help_aliases_and_new_hint(self):
        bridge = Mock()
        cmd = AthenaCommands(bridge)
        self.assertEqual(cmd.hint()[1], [HELP])
        for name in ('Хроны', 'Эйры', 'Афины'):
            self.assertTrue(cmd.handle('Команды '+name))
            bridge._append.assert_called_with('athena', HELP_TEXT)
        self.assertEqual(HELP, 'Команды Хроны')

    def test_undo_aliases_preserve_exact_token_validation(self):
        bridge = Mock(); bridge.host = SimpleNamespace(controller=Mock())
        cmd = AthenaCommands(bridge)
        for name in ('Хроны', 'Эйры', 'Афины'):
            cmd.undo_id = 42
            self.assertTrue(cmd.handle('Отменить изменение '+name+' 41'))
            bridge.host.controller.handle_undo.assert_not_called()
            self.assertTrue(cmd.handle('Отменить изменение '+name+' 42'))
            bridge.host.controller.handle_undo.assert_called_once_with(expected_id=42)
            bridge.host.controller.handle_undo.reset_mock()
            self.assertIsNone(cmd.undo_id)

    def test_baked_labels_are_overlaid_without_asset_replacement(self):
        src = (ROOT/'mini_players_v4/athena_reference.py').read_text('utf-8')
        self.assertIn('self._paint_identity(painter, pixmap)', src)
        self.assertIn("'Спросите Хрону...'", src)
        self.assertIn("'Хрона', 21", src)
