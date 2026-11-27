"""No-PyQt regression checks for personal notes routing and TEST data contract."""
from __future__ import annotations

import ast
import pathlib
import types
import unittest
from dataclasses import dataclass

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKSPACE = (ROOT / 'unified_v4' / 'workspace.py').read_text(encoding='utf-8')
PANELS = (ROOT / 'visual_prototype_v4' / 'panels.py').read_text(encoding='utf-8')
BRIDGE = (ROOT / 'unified_v4' / 'personal_notes_integration.py').read_text(encoding='utf-8')
PREVIEW = (ROOT / 'visual_personal_notes_v4' / 'window.py').read_text(encoding='utf-8')


@dataclass
class Note:
    key: int
    title: str
    content: str
    updated: str


class Emission:
    def __init__(self, callback):
        self.callback = callback
        self.calls = []

    def emit(self, *args):
        self.calls.append(args)
        self.callback(*args)


class FakeData:
    def __init__(self):
        self.data = {3: ('Рабочие заметки', 'Старый текст')}
        self.next_id = 4
        self.events = types.SimpleNamespace(
            action_add_note=Emission(self.add),
            action_update_note_content=Emission(self.edit),
            action_update_note_title=Emission(self.rename),
            action_delete_note=Emission(self.delete),
        )

    def get_notes(self):
        return [(key, *value) for key, value in self.data.items()]

    def add(self, title, content):
        self.data[self.next_id] = title, content
        self.next_id += 1

    def edit(self, key, content):
        title, _ = self.data[key]
        self.data[key] = title, content

    def rename(self, key, title):
        _, content = self.data[key]
        self.data[key] = title, content

    def delete(self, key):
        del self.data[key]


def read_adapter_class():
    tree = ast.parse(BRIDGE)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'ExistingNotesAdapter')
    fake = FakeData()
    ns = {'DemoNote': Note, 'normalized_title': lambda value: ' '.join(value.strip().split()), 'events': fake.events}
    code = compile(ast.Module(body=[cls], type_ignores=[]), '<adapter>', 'exec')
    exec(code, ns)
    return ns['ExistingNotesAdapter'](fake.get_notes), fake


class PersonalNotesContract(unittest.TestCase):
    def test_code_compiles(self):
        for name, code in [('workspace', WORKSPACE), ('panels', PANELS), ('bridge', BRIDGE)]:
            with self.subTest(name=name):
                compile(code, name, 'exec')

    def test_approved_visual_inheritance(self):
        self.assertIn('class PersonalNotesUnifiedV4(PersonalNotesVisualWindow):', BRIDGE)
        self.assertIn('self.titlebar.hide()', BRIDGE)
        self.assertIn('self.grip.hide()', BRIDGE)
        self.assertIn('LinkableTextEdit', BRIDGE)

    def test_notes_shortcuts_do_not_leak_into_other_pages(self):
        self.assertIn('WidgetWithChildrenShortcut', BRIDGE)

    def test_real_backend_is_existing_signals(self):
        for signal in ('action_add_note', 'action_update_note_content',
                       'action_update_note_title', 'action_delete_note'):
            self.assertIn(f'events.{signal}.emit(', BRIDGE)
        self.assertNotIn('sqlite3', BRIDGE)
        self.assertNotIn('DatabaseManager(', BRIDGE)
        self.assertNotIn('TaskRepository(', BRIDGE)

    def test_test_profile_guard(self):
        self.assertIn("dev_root_allowed", BRIDGE)
        self.assertIn("TaskTimer_TestSandbox'", BRIDGE)

    def test_navigation_is_seven_distinct_routes(self):
        tree = ast.parse(WORKSPACE)
        vals = {a.targets[0].id: ast.literal_eval(a.value)
                for a in tree.body if isinstance(a, ast.Assign)
                and isinstance(a.targets[0], ast.Name) and a.targets[0].id in ('NAV_ROUTES', 'ROUTES')}
        self.assertEqual(vals['NAV_ROUTES'],
                         ('home', 'notes', 'analytics', 'calendar', 'archive', 'athena', 'settings'))
        self.assertEqual(len(vals['NAV_ROUTES']), 7)
        self.assertIn('PersonalNotesUnifiedV4(controller)', WORKSPACE)
        self.assertIn('self.screens[\'notes\'].flush_pending()', WORKSPACE)
        self.assertIn("('Alt+7', lambda: self.open_route('notes'))", WORKSPACE)

    def test_shared_navigation_painter_only(self):
        self.assertIn("('file','Личные заметки')", PANELS)
        self.assertNotIn("('clock','Таймеры')", PANELS)
        self.assertIn("fg=C.copper_light if i==self.active else C.violet if name=='sparkle'", PANELS)
        self.assertIn('self.rail = home.rail', WORKSPACE)
        self.assertNotIn('NavigationRail(', WORKSPACE)

    def test_original_preview_is_not_edited(self):
        self.assertIn('class PersonalNotesVisualWindow(QWidget):', PREVIEW)
        self.assertIn('self.model = seed_for_state(state)', PREVIEW)

    def test_data_loads_from_callback(self):
        model, _ = read_adapter_class()
        self.assertEqual(model.all()[0].key, 3)
        self.assertEqual(model.all()[0].title, 'Рабочие заметки')

    def test_create_roundtrip(self):
        model, db = read_adapter_class()
        note = model.create('  Новая    заметка  ')
        self.assertEqual(note.title, 'Новая заметка')
        self.assertEqual(db.data[note.key], ('Новая заметка', ''))
        self.assertFalse(model.local_change)

    def test_edit_is_debounced(self):
        model, db = read_adapter_class()
        model.edit(3, 'Изменение')
        self.assertEqual(db.data[3][1], 'Старый текст')
        model.flush()
        self.assertEqual(db.data[3][1], 'Изменение')
        self.assertEqual(len(db.events.action_update_note_content.calls), 1)
        model.flush()
        self.assertEqual(len(db.events.action_update_note_content.calls), 1)

    def test_dirty_survives_external_reload(self):
        model, db = read_adapter_class()
        model.edit(3, 'Не потерять')
        model.reload()
        self.assertEqual(model.get(3).content, 'Не потерять')
        model.flush()
        self.assertEqual(db.data[3][1], 'Не потерять')

    def test_rename_flushes_first(self):
        model, db = read_adapter_class()
        model.edit(3, 'Долгий текст')
        model.rename(3, 'Новое имя')
        self.assertEqual(db.data[3], ('Новое имя', 'Долгий текст'))

    def test_delete_uses_existing_signal(self):
        model, db = read_adapter_class()
        model.delete(3)
        self.assertNotIn(3, db.data)
        self.assertEqual(model.all(), [])

    def test_creation_failure_does_not_fake_success(self):
        model, db = read_adapter_class()
        db.events.action_add_note.callback = lambda title, content: None
        with self.assertRaises(RuntimeError):
            model.create()

    def test_blank_names_rejected(self):
        model, _ = read_adapter_class()
        with self.assertRaises(ValueError):
            model.create('   ')
        with self.assertRaises(ValueError):
            model.rename(3, '   ')

    def test_no_secondary_timer(self):
        self.assertNotIn('TaskRepository(', WORKSPACE)
        self.assertNotIn('DatabaseManager(', WORKSPACE)
        self.assertNotIn('QTimer(', WORKSPACE)
        self.assertIn('self._autosave.setInterval(1000)', BRIDGE)


if __name__ == '__main__':
    unittest.main()
