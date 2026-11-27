"""Real shared TEST-history contracts (no Qwen or Qt needed)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from unified_v4.athena_shared_core import SharedConversationStore, SharedConversationSession
from mini_players_v4.athena_chat_runtime import (
    TestChatLog, checked_test_profile, contextual_prompt, is_today_request,
)


class SharedAthenaCoreTests(unittest.TestCase):
    def setUp(self):
        if ROOT.name != 'TaskTimer-4-DEV':
            self.skipTest('Requires the isolated TaskTimer-4-DEV root')
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.profile = Path(self.tmp.name) / 'TaskTimer_TestSandbox'
        self.profile.mkdir()
        self.log = TestChatLog(self.profile, dev_root=ROOT)

    def test_existing_mini_history_remains_in_same_path(self):
        previous = [{'role': 'user', 'text': 'Старый вопрос'},
                    {'role': 'athena', 'text': 'Старый ответ'}]
        self.log.write(previous)
        store = SharedConversationStore(self.profile, dev_root=ROOT)
        session = SharedConversationSession(store)
        self.assertEqual(len(session.current.messages), 2)
        self.assertEqual(session.current.messages[1].role, 'assistant')
        store.append('user', 'Продолжение из основного окна')
        self.assertEqual(self.log.read()[:2], previous)
        self.assertEqual(self.log.read()[-1]['text'], 'Продолжение из основного окна')
        self.assertEqual(store.log.path, self.log.path)

    def test_two_views_keep_both_directions(self):
        a = SharedConversationStore(self.profile, dev_root=ROOT)
        b = SharedConversationStore(self.profile, dev_root=ROOT)
        a.append('user', 'В мини-плеере')
        b.append('athena', 'В основном окне')
        self.assertEqual([x['role'] for x in a.read()], ['user', 'athena'])
        self.assertEqual(SharedConversationSession(b).current.messages[0].text,
                         'В мини-плеере')

    def test_existing_log_file_is_not_changed_just_by_reading(self):
        self.log.write([{'role': 'user', 'text': 'Не изменять при просмотре'}])
        before = self.log.path.read_bytes()
        store = SharedConversationStore(self.profile, dev_root=ROOT)
        SharedConversationSession(store)
        self.assertEqual(self.log.path.read_bytes(), before)

    def test_invalid_log_is_never_overwritten(self):
        self.log.folder.mkdir()
        self.log.path.write_text('{bad json', encoding='utf-8')
        before = self.log.path.read_bytes()
        with self.assertRaises(ValueError):
            SharedConversationStore(self.profile, dev_root=ROOT).append('user','hello')
        self.assertEqual(self.log.path.read_bytes(), before)

    def test_only_test_profile(self):
        wrong = Path(self.tmp.name) / 'TaskTimer'
        wrong.mkdir()
        with self.assertRaises(RuntimeError):
            SharedConversationStore(wrong, dev_root=ROOT)

    def test_corrupt_history_does_not_crash_screen_or_get_deleted(self):
        self.log.folder.mkdir()
        self.log.path.write_text('{invalid', encoding='utf-8')
        source = self.log.path.read_bytes()
        session = SharedConversationSession(SharedConversationStore(self.profile, dev_root=ROOT))
        self.assertIn('Не удалось прочитать историю', session.last_error)
        self.assertFalse(session.current.messages)
        self.assertEqual(self.log.path.read_bytes(), source)

    def test_long_message_rejected_not_silently_truncated(self):
        store = SharedConversationStore(self.profile, dev_root=ROOT)
        with self.assertRaises(ValueError):
            store.append('user', 'x'*3501)
        self.assertFalse(store.log.path.exists())

    def test_bounded_local_context_only_preceding_turns(self):
        history = [{'role': 'user', 'text': f'Вопрос {i}'} for i in range(12)]
        question = contextual_prompt('Последний вопрос', history)
        self.assertIn('Вопрос 11', question)
        self.assertNotIn('Вопрос 0\n', question)
        self.assertIn('Последний вопрос', question)
        self.assertIn('Ты Хрона (Chrona)', contextual_prompt('Привет', []))
        self.assertIn('Привет', contextual_prompt('Привет', []))
        self.assertTrue(is_today_request('Покажи задачи на сегодня'))

    def test_one_thread_cannot_delete_history_via_new_chat(self):
        store = SharedConversationStore(self.profile, dev_root=ROOT)
        session = SharedConversationSession(store)
        self.assertEqual(list(session.threads), ['shared'])
        with self.assertRaises(RuntimeError):
            session.send('use coordinator instead')

    def test_patch_declares_real_main_connection_not_demo_history(self):
        workspace = (ROOT/'unified_v4/workspace.py').read_text(encoding='utf-8')
        self.assertIn('AthenaSharedConversation(main_win, task_repo)', workspace)
        self.assertIn('attach_live_conversation(shared_athena)', workspace)
        self.assertIn("if route == 'athena':", workspace)
        mini = (ROOT/'mini_players_v4/athena_live_status.py').read_text(encoding='utf-8')
        self.assertIn('_v4_athena_shared_conversation', mini)


if __name__ == '__main__':
    unittest.main()
