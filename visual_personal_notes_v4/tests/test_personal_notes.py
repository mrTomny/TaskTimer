"""Does not require PyQt6; checks model invariants and isolation contract."""
from __future__ import annotations
from pathlib import Path
import unittest
from visual_personal_notes_v4.demo_model import (
    DemoNotes, count_words, normalized_title, seed_for_state, snippet,
)


class TestNotesModel(unittest.TestCase):
    def setUp(self):
        self.model = DemoNotes()

    def test_initial_notes(self):
        self.assertEqual(len(self.model.all()), 4)

    def test_unique_keys(self):
        self.assertEqual(len(set(n.key for n in self.model.all())), 4)

    def test_search_title(self):
        self.assertEqual(len(self.model.search('полезные команды')), 1)

    def test_search_content(self):
        self.assertGreaterEqual(len(self.model.search('PowerShell')), 1)

    def test_search_casefold(self):
        self.assertEqual(len(self.model.search('ИДЕИ')), 1)

    def test_search_empty(self):
        self.assertEqual(len(self.model.search('')), 4)

    def test_search_nonsense(self):
        self.assertEqual(self.model.search('нет_таких_записей_999'), [])

    def test_create(self):
        note = self.model.create('Новая')
        self.assertEqual(self.model.get(note.key).title, 'Новая')

    def test_create_does_not_overwrite(self):
        old = self.model.get(1).content
        self.model.create('Другая')
        self.assertEqual(self.model.get(1).content, old)

    def test_reject_empty_title(self):
        with self.assertRaises(ValueError):
            self.model.create('   ')

    def test_rename(self):
        self.model.rename(1, '  Новый заголовок  ')
        self.assertEqual(self.model.get(1).title, 'Новый заголовок')

    def test_rename_blank_not_mutate(self):
        old = self.model.get(1).title
        with self.assertRaises(ValueError):
            self.model.rename(1, '  ')
        self.assertEqual(self.model.get(1).title, old)

    def test_edit_preserves_title(self):
        title = self.model.get(1).title
        self.model.edit(1, 'текст')
        self.assertEqual(self.model.get(1).title, title)

    def test_edit_preserves_all_characters(self):
        value = 'первая\nвторая\t https://example.org/?a=1&b=2'
        self.model.edit(1, value)
        self.assertEqual(self.model.get(1).content, value)

    def test_edit_cannot_change_other(self):
        old = self.model.get(2).content
        self.model.edit(1, 'новая запись')
        self.assertEqual(self.model.get(2).content, old)

    def test_delete(self):
        self.model.delete(1)
        self.assertIsNone(self.model.get(1))

    def test_delete_preserves_other(self):
        old = self.model.get(2).title
        self.model.delete(1)
        self.assertEqual(self.model.get(2).title, old)

    def test_incrementing_ids(self):
        self.model.delete(3)
        self.assertEqual(self.model.create('again').key, 5)

    def test_empty_state(self):
        self.assertEqual(seed_for_state('empty').all(), [])

    def test_long_state(self):
        self.assertGreater(len(seed_for_state('long').get(1).content), 1000)

    def test_snippet_limit(self):
        self.assertLessEqual(len(snippet('a' * 200, 40)), 40)

    def test_word_count(self):
        self.assertEqual(count_words('один два\nтри'), 3)

    def test_normalized_title(self):
        self.assertEqual(normalized_title('  a \n b '), 'a b')

    def test_no_persistence_in_model(self):
        code = Path(__file__).resolve().parents[1].joinpath('demo_model.py').read_text(encoding='utf-8')
        for dangerous in ('sqlite3', 'open(', 'write_text(', 'write_bytes(', 'get_notes_cb', 'action_update_note_content', 'QSettings'):
            self.assertNotIn(dangerous, code)

    def test_no_tasktimer_imports(self):
        folder = Path(__file__).resolve().parents[1]
        source = '\n'.join(p.read_text(encoding='utf-8') for p in folder.glob('*.py'))
        for forbidden in ('from tabs.', 'import TaskTimer', 'AppData', 'sqlite3', 'requests.', 'action_add_note.emit'):
            self.assertNotIn(forbidden, source)

    def test_standalone_chrome(self):
        src = Path(__file__).resolve().parents[1].joinpath('window.py').read_text(encoding='utf-8')
        self.assertIn('MainV4TitleBar', src)
        self.assertIn('approved_mark.png', src)

    def test_separate_task_notes(self):
        src = Path(__file__).resolve().parents[1].joinpath('window.py').read_text(encoding='utf-8')
        self.assertIn('от задач и таймеров', src)

    def test_no_file_dialog(self):
        src = Path(__file__).resolve().parents[1].joinpath('window.py').read_text(encoding='utf-8')
        self.assertNotIn('QFileDialog', src)


if __name__ == '__main__':
    unittest.main()
