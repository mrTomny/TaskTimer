"""Source-only checks, valid even when Windows PyQt6 is unavailable."""
from __future__ import annotations
import ast
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'demo_model.py'
spec=importlib.util.spec_from_file_location('_athena_model_for_test',SRC)
module=importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name]=module
spec.loader.exec_module(module)


class AthenaDemoContract(unittest.TestCase):
    def test_threads(self):
        data=module.fixed_threads()
        self.assertEqual(set(data),{'today','regulations','notes'})
        self.assertTrue(all(t.messages for t in data.values()))

    def test_message_roles(self):
        with self.assertRaises(ValueError):module.Message('unknown','not allowed')
        for value in ('assistant','user','system'):module.Message(value,'ok')

    def test_starting_thread(self):
        session=module.DemoSession()
        self.assertEqual(session.current.key,'today')

    def test_thread_selection(self):
        session=module.DemoSession();session.select('notes')
        self.assertEqual(session.current.key,'notes')
        with self.assertRaises(KeyError):session.select('missing')

    def test_new_thread(self):
        session=module.DemoSession();t=session.create_thread()
        self.assertEqual(t.key,'new-1')
        self.assertEqual(session.selected,'new-1')
        self.assertIn('VISUAL DEMO',t.messages[0].text)

    def test_new_threads_distinct(self):
        s=module.DemoSession()
        self.assertNotEqual(s.create_thread().key,s.create_thread().key)

    def test_no_input(self):
        s=module.DemoSession();before=len(s.current.messages)
        self.assertFalse(s.send(' \n'))
        self.assertEqual(len(s.current.messages),before)

    def test_send(self):
        s=module.DemoSession();s.create_thread()
        self.assertTrue(s.send('Что нового?'))
        self.assertEqual([m.role for m in s.current.messages][-2:],['user','assistant'])
        self.assertIn('VISUAL DEMO',s.current.messages[-1].text)

    def test_too_long_input(self):
        s=module.DemoSession()
        with self.assertRaises(ValueError):s.send('x'*3001)

    def test_demo_routing(self):
        self.assertIn('ДЕМО-ОТВЕТ',module.demo_reply('покажи задачи сегодня'))
        self.assertIn('ДЕМО-ОТВЕТ',module.demo_reply('риски'))
        self.assertIn('ДЕМО-ОТВЕТ',module.demo_reply('план действий'))

    def test_user_reply_never_fakes_live(self):
        for question in ('привет','сколько задач сегодня','проверь риски'):
            response=module.demo_reply(question)
            self.assertIn('ДЕМО',response)

    def test_thread_search(self):
        s=module.DemoSession()
        self.assertEqual(module.search_threads(s.threads,''),list(s.threads))
        self.assertEqual(module.search_threads(s.threads,'регламент'),['regulations'])
        self.assertEqual(module.search_threads(s.threads,'NO MATCH'),[])

    def test_search_casefold(self):
        self.assertEqual(module.search_threads(module.fixed_threads(),'ЗАДАЧИ'),['today'])

    def test_state_is_ephemeral(self):
        s1=module.DemoSession();s1.create_thread()
        self.assertEqual(len(module.DemoSession().threads),3)

    def test_components_standalone(self):
        for filename in ('window.py','widgets.py','theme.py','launcher.py','demo_model.py'):
            txt=(ROOT/filename).read_text(encoding='utf8')
            banned=('ClassicWorkspace','Classic4Preview','GuildDashboard',
                    'TaskRepository','TaskTimer.py','sqlite3','requests.',
                    'TaskTimerCloudManager','AthenaCoreProvider')
            self.assertFalse(any(word in txt for word in banned),filename)

    def test_no_io_from_demo_model(self):
        tree=ast.parse(SRC.read_text(encoding='utf8'))
        imported=[x.module for x in ast.walk(tree) if isinstance(x,ast.ImportFrom)]
        self.assertTrue(all(x in ('__future__','dataclasses') for x in imported))
        self.assertFalse(any(isinstance(x,ast.Import) for x in ast.walk(tree)))

    def test_chrome_reused(self):
        text=(ROOT/'window.py').read_text('utf8')
        self.assertIn('from visual_v4_chrome.titlebar import MainV4TitleBar',text)
        self.assertIn('MainV4TitleBar(self,MARK)',text)

    def test_layout_sizes(self):
        src=(ROOT/'window.py').read_text('utf8')
        self.assertIn('1100,720',src)
        self.assertIn('1672,941',src)
        self.assertIn('w>=1035',src)

    def test_accessible_request_input(self):
        src=(ROOT/'window.py').read_text('utf8')
        self.assertIn('setAccessibleName',src)
        self.assertIn('Ctrl+Enter',src)

    def test_no_user_storage(self):
        txt='\n'.join(x.read_text('utf8') for x in ROOT.glob('*.py'))
        self.assertNotIn('AppData',txt)
        self.assertNotIn('QSettings',txt)
        self.assertNotIn('open(',txt)

    def test_screenshot_is_actual_qt_capture(self):
        src=(ROOT/'launcher.py').read_text('utf8')
        self.assertIn('win.grab().save',src)
        self.assertNotIn('PIL',src)

if __name__=='__main__':unittest.main()
