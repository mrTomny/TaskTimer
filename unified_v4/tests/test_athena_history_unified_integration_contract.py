"""Static contracts for a demo-only Athena history button inside Unified V4.

Tests intentionally run without PyQt6. Windows rendering needs user validation.
"""
import ast
import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = (ROOT / 'unified_v4/workspace.py').read_text(encoding='utf-8')
INTEGRATION = (ROOT / 'unified_v4/athena_history_integration.py').read_text(encoding='utf-8')
PREVIEW = ROOT / 'visual_athena_history_v4/window.py'
ATHENA = ROOT / 'visual_athena_v4/window.py'


class AthenaHistoryUnifiedVisualIntegrationContract(unittest.TestCase):
    def test_01_files_compile(self):
        for rel in ('unified_v4/workspace.py', 'unified_v4/athena_history_integration.py'):
            compile((ROOT / rel).read_text(encoding='utf-8'), rel, 'exec')

    def test_02_existing_athena_route_and_seven_sections(self):
        self.assertIn("'athena': AthenaV4Window('compact')", WORKSPACE)
        self.assertIn("'athena': 5", WORKSPACE)
        self.assertIn("'notes': PersonalNotesUnifiedV4(controller)", WORKSPACE)
        self.assertIn("NAV_ROUTES = ('home', 'notes', 'analytics', 'calendar', 'archive', 'athena', 'settings')", WORKSPACE)

    def test_03_button_installed_only_in_unified(self):
        self.assertIn("install_athena_history_entry(self.screens['athena'], main_win)", WORKSPACE)
        self.assertIn("list_layout.insertWidget(position, button)", INTEGRATION)
        self.assertIn("list_layout.indexOf(athena_page.thread_list)", INTEGRATION)

    def test_04_compact_existing_styles(self):
        self.assertIn("QPushButton('История · ДЕМО'", INTEGRATION)
        self.assertIn("button.setObjectName('chip')", INTEGRATION)
        self.assertIn('button.setFixedHeight(29)', INTEGRATION)
        self.assertNotIn('setStyleSheet(', INTEGRATION)

    def test_05_same_approved_history_dialog(self):
        self.assertIn('from visual_athena_history_v4.window import AthenaHistoryVisualDialog', INTEGRATION)
        self.assertIn("AthenaHistoryVisualDialog(state='standard', parent=main_window)", INTEGRATION)
        source = PREVIEW.read_text(encoding='utf-8')
        self.assertIn('class AthenaHistoryVisualDialog', source)
        self.assertIn('V4ChromeCloseButton', source)
        self.assertIn('Qt.TextFormat.PlainText', source)

    def test_06_approved_athena_page_unchanged(self):
        source = ATHENA.read_text(encoding='utf-8')
        self.assertIn('class AthenaV4Window(QWidget)', source)
        self.assertIn('self.thread_list=QScrollArea()', source)

    def test_07_no_history_reads_or_writes(self):
        for keyword in ('chat_history.json', 'TaskRepository', 'DatabaseManager',
                        'sqlite3', 'requests.', 'open(', 'write_text(', 'write_bytes(',
                        'json.load(', 'ChatHistoryDialog', 'AthenaCore('):
            self.assertNotIn(keyword, INTEGRATION)

    def test_08_dev_guard(self):
        self.assertIn("not dev_root_allowed(Path(__file__).resolve().parents[1])", INTEGRATION)

    def test_09_single_dialog_not_parallel_instances(self):
        self.assertIn('if current is not None and current.isVisible():', INTEGRATION)
        self.assertIn('current.raise_()', INTEGRATION)
        self.assertIn('dialog.exec()', INTEGRATION)

    def test_10_button_deduplication(self):
        self.assertIn("getattr(athena_page, '_history_preview_button', None)", INTEGRATION)
        self.assertIn('if existing is not None:', INTEGRATION)

    def test_11_original_navigation_and_controller_preserved(self):
        self.assertIn('home.athena.on_query = self._open_athena_draft', WORKSPACE)
        self.assertIn('self.rail.choose = self._navigate_from_index', WORKSPACE)
        self.assertNotIn('AppController(', INTEGRATION)

    def test_12_ast_sources(self):
        for src in (WORKSPACE,INTEGRATION): ast.parse(src)


if __name__ == '__main__':
    unittest.main()
