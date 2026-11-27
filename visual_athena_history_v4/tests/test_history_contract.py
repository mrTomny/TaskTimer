import ast
import unittest
from pathlib import Path
from visual_athena_history_v4.demo_model import STANDARD, LONG, get_demo, filter_messages, DemoMessage

class HistoryPreviewTest(unittest.TestCase):
    def test_standard(self): self.assertEqual(len(get_demo()),7)
    def test_empty(self): self.assertEqual(get_demo('empty'),())
    def test_long(self): self.assertGreater(len(LONG),len(STANDARD))
    def test_roles(self): self.assertEqual({x.role for x in STANDARD},{'Хрона','Вы'})
    def test_filter_user(self): self.assertTrue(all(m.role=='Вы' for m in filter_messages(STANDARD,role='Вы')))
    def test_filter_ai(self): self.assertTrue(all(m.role=='Хрона' for m in filter_messages(STANDARD,role='Хрона')))
    def test_filter_all(self): self.assertEqual(filter_messages(STANDARD),STANDARD)
    def test_filter_case(self): self.assertEqual(len(filter_messages(STANDARD,'СЕГОДНЯ')),4)
    def test_filter_trim(self): self.assertGreater(len(filter_messages(STANDARD,'  задачи ')),0)
    def test_filter_miss(self): self.assertEqual(filter_messages(STANDARD,'несуществующее_слово'),())
    def test_filter_empty(self): self.assertEqual(filter_messages((),role='Все'),())
    def test_bad_role(self):
        with self.assertRaises(ValueError):filter_messages(STANDARD,role='Ошибка')
    def test_bad_state(self):
        with self.assertRaises(ValueError):get_demo('bad')
    def test_immutable(self):
        with self.assertRaises(Exception): STANDARD[0].role='Чужой'
    def test_isolation(self):
        root=Path(__file__).resolve().parents[1]
        texts='\n'.join(p.read_text('utf-8') for p in root.glob('*.py'))
        for dangerous in ('TaskRepository','sqlite3','json.load(','github','requests.post(','threading.Thread','chat_history.json','AthenaCore('):
            self.assertNotIn(dangerous,texts)
    def test_source_syntax(self):
        root=Path(__file__).resolve().parents[1]
        for p in root.rglob('*.py'):ast.parse(p.read_text('utf-8'))
    def test_shared_close_component(self):
        p=Path(__file__).resolve().parents[1]/'window.py'
        self.assertIn('V4ChromeCloseButton',p.read_text('utf-8'))
    def test_plain_text(self):
        p=Path(__file__).resolve().parents[1]/'window.py'
        self.assertIn('Qt.TextFormat.PlainText',p.read_text('utf-8'))

if __name__=='__main__': unittest.main()
