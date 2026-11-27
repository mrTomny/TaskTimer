"""Contract tests: static, runnable without PyQt6 or a display server."""
import ast
import json
import unittest
from pathlib import Path

PACKAGE=Path(__file__).resolve().parents[1]

class VisualPrototypeContract(unittest.TestCase):
    def test_independent_entrypoint(self):
        for path in (PACKAGE/'workspace.py',PACKAGE/'launcher.py',PACKAGE/'run_visual_prototype.py'):
            s=path.read_text(encoding='utf-8')
            self.assertNotIn('from TaskTimer',s)
            self.assertNotIn('import TaskTimer',s)
            self.assertNotIn('ClassicWorkspace',s)
            self.assertNotIn('Classic4Preview',s)

    def test_all_python_syntax(self):
        for path in PACKAGE.rglob('*.py'):
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding='utf-8'),filename=str(path))

    def test_no_profiles_or_databases(self):
        for path in (PACKAGE/'workspace.py', PACKAGE/'panels.py', PACKAGE/'launcher.py'):
            source=path.read_text(encoding='utf-8')
            for forbidden in ['AppController','TaskRepository','sqlite3.connect','QTimer.timeout.connect',
                              'TaskTimer_TestSandbox','APPDATA','Supabase','WebDAV']:
                with self.subTest(file=path.name, forbidden=forbidden):self.assertNotIn(forbidden,source)

    def test_filled_static_demo_records(self):
        # demo_data has no Qt dependencies.
        import importlib.util
        spec=importlib.util.spec_from_file_location('demo_data',PACKAGE/'demo_data.py')
        # Simpler source contract avoids import side effects in future code revisions.
        tree=ast.parse((PACKAGE/'demo_data.py').read_text(encoding='utf-8'))
        names={t.id for n in ast.walk(tree) if isinstance(n,ast.Name) for t in [n]}
        self.assertTrue({'TASKS','NOTES','CHECKLIST','HISTORY'}.issubset(names))
        self.assertIn('Регламентные задания',(PACKAGE/'demo_data.py').read_text(encoding='utf-8'))

    def test_owned_design_tokens(self):
        tokens=(PACKAGE/'design_tokens.py').read_text(encoding='utf-8')
        for col in ['#0B0D12','#F4A464','#B785F1','#F5F2F3']:
            self.assertIn(col,tokens)

    def test_independent_painted_components(self):
        source=(PACKAGE/'panels.py').read_text(encoding='utf-8')
        for name in ['TopBar','NavigationRail','TaskSidebar','TaskHeader','NotesPanel',
                     'InspectorPanel','AthenaPanel','ActionsBar']:
            self.assertIn('class '+name+'(',source)

    def test_demo_assets_present(self):
        for name in ['approved_mark.png']:
            raw=(PACKAGE/'assets'/name).read_bytes()
            self.assertTrue(raw.startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertGreater(len(raw),100)

    def test_demo_gallery_starts_empty(self):
        source=(PACKAGE/'panels.py').read_text(encoding='utf-8')
        self.assertIn('self.thumb=QPixmap()',source)
        self.assertIn('self.files_entries=[]',source)

    def test_capture_is_real_qt(self):
        source=(PACKAGE/'launcher.py').read_text(encoding='utf-8')
        self.assertIn('win.grab().save',source)
        self.assertIn('QTimer.singleShot',source)
        self.assertIn('--screenshot',source)

    def test_no_mock_service_operations(self):
        source=(PACKAGE/'panels.py').read_text(encoding='utf-8')
        self.assertIn('self.demo_notice',source)
        self.assertIn('VISUAL DEMO',source)
        self.assertIn('setReadOnly(True)',source)

    def test_adaptive_rules(self):
        source=(PACKAGE/'workspace.py').read_text(encoding='utf-8')
        self.assertIn('self.inspector.setVisible(should_show)',source)
        self.assertIn('self.sidebar.setVisible(False)',source)
        self.assertIn('self.notes',source)
        self.assertIn('self.resize(1100,720)',source)
        self.assertIn('self.resize(1672,941)',source)

if __name__=='__main__':unittest.main()
