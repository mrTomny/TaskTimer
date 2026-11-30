"""Headless close-event behavior contracts for the test-only TaskTimer prototype.

The actual Qt rendering still needs validation on Windows. Tests exercise the
unmodified closeEvent body with substitutes for Qt prompts, tray and services.
"""
import ast
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load_close_event():
    tree = ast.parse((ROOT / 'unified_v4/host.py').read_text(encoding='utf-8'))
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'V4Host')
    method = next(n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name == 'closeEvent')
    method.decorator_list = []
    module = ast.Module(body=[method], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {}
    exec(compile(module, str(ROOT / 'unified_v4/host.py'), 'exec'), ns)
    return ns['closeEvent']

class Button:
    def __init__(self, title):
        self.title = title
        self.enabled = True
    def setEnabled(self, state):
        self.enabled = state

class FakeMessageBox:
    class ButtonRole:
        ActionRole = 'action'
        DestructiveRole = 'destructive'
        RejectRole = 'reject'
    next_choice = 'cancel'
    last = None
    def __init__(self, parent):
        self.parent = parent
        self.buttons = {}
        self.informative = ''
        self.title = ''
        self.text = ''
        FakeMessageBox.last = self
    def setWindowTitle(self, title): self.title = title
    def setText(self, text): self.text = text
    def setInformativeText(self, text): self.informative = text
    def addButton(self, text, role):
        button = Button(text)
        self.buttons[text] = button
        return button
    def setDefaultButton(self, button): self.default = button
    def exec(self): return 0
    def clickedButton(self):
        return self.buttons.get({
            'tray':'Свернуть в трей', 'quit':'Закрыть полностью', 'cancel':'Отмена',
            'window_x': 'not clicked',
        }.get(self.next_choice, self.next_choice))

class FakeTray:
    class MessageIcon:
        Information = 'info'
    available = True
    @classmethod
    def isSystemTrayAvailable(cls): return cls.available
    def __init__(self): self.messages=[]
    def showMessage(self, *args): self.messages.append(args)

class FakeApp:
    exits = 0
    @classmethod
    def quit(cls): cls.exits+=1

class FakeEvent:
    def __init__(self): self.result=None
    def accept(self): self.result='accept'
    def ignore(self): self.result='ignore'

class FakeHost:
    def __init__(self, tasks=None, show_warning=True, cloud=False):
        self.force_quit=False
        self.is_test_mode=not cloud
        self.is_mini_player=False
        self.show_exit_warning=show_warning
        self.task_repo=types.SimpleNamespace(get_all=lambda: tasks or [])
        self.tray_icon=FakeTray()
        self.settings_service=types.SimpleNamespace(load=lambda: {'auto_backup':cloud, 'tasktimer_cloud_provider':'supabase'})
        self.cloud_manager=types.SimpleNamespace(is_connected=cloud)
        self.saved=0
        self.hidden=False
        self.sleep_calls=[]
        self.backup_calls=0
    def prevent_sleep(self, enabled): self.sleep_calls.append(enabled)
    def save_settings(self): self.saved+=1
    def hide(self): self.hidden=True
    def _start_tasktimer_cloud_exit_backup(self):
        self.backup_calls+=1
        return True

class ExitChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.close = load_close_event()
        cls.close.__globals__.update({
            'QMessageBox': FakeMessageBox,
            'QSystemTrayIcon': FakeTray,
            'QApplication': FakeApp,
        })
    def setUp(self):
        FakeTray.available=True
        FakeApp.exits=0
        FakeMessageBox.last=None

    def run_choice(self, choice, tasks=None, show_warning=True, cloud=False):
        FakeMessageBox.next_choice=choice
        host=FakeHost(tasks,show_warning,cloud)
        event=FakeEvent()
        type(self).close(host,event)
        return host,event,FakeMessageBox.last

    def test_empty_list_still_prompts_and_tray(self):
        host,event,msg=self.run_choice('tray',tasks=[])
        self.assertIsNotNone(msg)
        self.assertEqual(event.result,'ignore')
        self.assertTrue(host.hidden)
        self.assertEqual(host.saved,1)
        self.assertEqual(host.sleep_calls,[])  # background timers not disturbed
        self.assertEqual(FakeApp.exits,0)
        self.assertEqual(len(host.tray_icon.messages),1)

    def test_warning_setting_off_still_prompts(self):
        host,event,msg=self.run_choice('tray',[types.SimpleNamespace(status='В работе')],False)
        self.assertEqual(event.result,'ignore')
        self.assertNotIn('незавершённые',msg.informative.lower())

    def test_warning_setting_on_adds_task_warning(self):
        host,event,msg=self.run_choice('cancel',[types.SimpleNamespace(status='В работе')])
        self.assertIn('незавершённые задачи',msg.informative.lower())

    def test_quit_exits_with_no_tasks(self):
        host,event,msg=self.run_choice('quit', [])
        self.assertTrue(host.force_quit)
        self.assertEqual(event.result,'accept')
        self.assertEqual(FakeApp.exits,1)
        self.assertEqual(host.sleep_calls,[False])
        self.assertEqual(host.saved,1)

    def test_cancel_keeps_state(self):
        host,event,msg=self.run_choice('cancel',[])
        self.assertEqual(event.result,'ignore')
        self.assertFalse(host.hidden)
        self.assertEqual(host.saved,0)
        self.assertEqual(host.sleep_calls,[])
        self.assertEqual(FakeApp.exits,0)

    def test_dialog_x_cancels(self):
        host,event,msg=self.run_choice('window_x',[])
        self.assertEqual(event.result,'ignore')
        self.assertFalse(host.hidden)

    def test_tray_unavailable_disabled(self):
        FakeTray.available=False
        host,event,msg=self.run_choice('cancel',[])
        self.assertFalse(msg.buttons['Свернуть в трей'].enabled)
        self.assertEqual(msg.default.title,'Закрыть полностью')

    def test_explicit_quit_skips_prompt(self):
        host=FakeHost()
        host.force_quit=True
        event=FakeEvent()
        type(self).close(host,event)
        self.assertIsNone(FakeMessageBox.last)
        self.assertEqual(event.result,'accept')
        self.assertEqual(FakeApp.exits,1)

    def test_cloud_backup_full_exit_only(self):
        host,event,msg=self.run_choice('quit',[],cloud=True)
        self.assertEqual(host.backup_calls,1)
        self.assertEqual(event.result,'ignore')
        self.assertTrue(host.hidden)
        self.assertEqual(FakeApp.exits,0)
        self.assertEqual(host.sleep_calls,[False])

    def test_cloud_backup_not_started_for_tray(self):
        host,event,msg=self.run_choice('tray',[],cloud=True)
        self.assertEqual(host.backup_calls,0)
        self.assertEqual(event.result,'ignore')

    def test_cloud_backup_completed_direct_accept(self):
        host=FakeHost(cloud=True)
        host._cloud_exit_backup_completed=True
        event=FakeEvent()
        type(self).close(host,event)
        self.assertEqual(event.result,'accept')
        self.assertEqual(host.saved,0)
        self.assertIsNone(FakeMessageBox.last)

if __name__=='__main__': unittest.main()
