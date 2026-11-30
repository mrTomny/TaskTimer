"""Source contract checks for the approved TEST-only Bug Report UI entry.

No PyQt6 required. Real Windows rendering remains a separate acceptance step.
"""
from __future__ import annotations
import pathlib, hashlib, unittest, ast

ROOT=pathlib.Path(__file__).resolve().parents[2]
WS=(ROOT/'unified_v4/workspace.py').read_text('utf-8')
INTEGRATION=(ROOT/'unified_v4/bug_report_integration.py').read_text('utf-8')
ORIGINAL_PREVIEW=ROOT/'visual_bugreport_v4/window.py'
ORIGINAL_SETTINGS=ROOT/'visual_settings_v4/window.py'
ORIGINAL_TT=ROOT/'unified_v4/host.py'

class BugReportV4IntegrationContract(unittest.TestCase):
    def test_python_sources_compile(self):
        for rel in ('unified_v4/workspace.py','unified_v4/bug_report_integration.py'):
            compile((ROOT/rel).read_text('utf-8'),rel,'exec')
    def test_seven_routes_with_personal_notes_preserved(self):
        self.assertIn("ROUTES = ('home', 'notes', 'calendar', 'analytics', 'archive', 'settings', 'athena')",WS)
        self.assertIn("'settings': SettingsLiveV4(main_win)",WS)
        self.assertIn('from .settings_live_integration import SettingsLiveV4',WS)
        self.assertIn('self.stack.addWidget(page)',WS)
    def test_only_about_entry_added(self):
        self.assertIn("self.category != 'about'",INTEGRATION)
        self.assertIn('self.scroll_col.insertWidget(',INTEGRATION)
        self.assertIn('self.bug_report_button.clicked.connect(self.open_bug_report_visual)',INTEGRATION)
        self.assertIn("self.bug_report_button.setObjectName('primary')",INTEGRATION)
    def test_preview_is_the_approved_window(self):
        self.assertIn('BugReportVisualPreview()',INTEGRATION)
        self.assertEqual(hashlib.sha256(ORIGINAL_PREVIEW.read_bytes()).hexdigest(),
                         '14b2b7d8fab1cba25123e18b7f5008ae8906f125a8997836f5132b8d01109445')
    def test_approved_settings_unmodified(self):
        # Baseline: stable 4.0 source snapshot, with only the two intentional
        # assistant name substitutions (Эйра -> Хрона) in the settings preview.
        # Keep a fixed hash; do not accept arbitrary changes.
        self.assertEqual(hashlib.sha256(ORIGINAL_SETTINGS.read_bytes()).hexdigest(),
                         'fb82f4cc4e579b9b2ab4041e3033075235817f7807b8dbcaa721cb2e7f1039f4')
    def test_safe_test_only(self):
        self.assertIn("not dev_root_allowed(Path(__file__).resolve().parents[1])",INTEGRATION)
        self.assertIn("Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox'",INTEGRATION)
        self.assertIn('dialog.exec()',INTEGRATION)
    def test_no_external_side_effects(self):
        for token in ('webbrowser.open','clipboard().setText','requests.',
                      'urllib.request','action_add_template.emit','DatabaseManager('):
            self.assertNotIn(token,INTEGRATION)
    def test_legacy_report_path_remains(self):
        self.assertIn('def open_bug_report(self):',ORIGINAL_TT.read_text('utf-8'))
        self.assertIn('BugReportDialog(self, app_version=self.current_version)',ORIGINAL_TT.read_text('utf-8'))
    def test_standalone_preview_unchanged(self):
        window=ORIGINAL_PREVIEW.read_text('utf-8')
        self.assertIn('class BugReportVisualPreview(',window)
        self.assertIn('class LocalReportPreview(',window)
    def test_test_does_not_reach_production(self):
        self.assertNotIn('from TaskTimer import GuildDashboard',INTEGRATION)
        self.assertNotIn('from tabs.dialogs import BugReportDialog',INTEGRATION)
    def test_style_reuses_existing_tokens(self):
        self.assertIn("entry.setObjectName('hint')",INTEGRATION)
        self.assertIn("label('СООБЩЕНИЕ ОБ ОШИБКЕ', 'eyebrow')",INTEGRATION)
    def test_no_extra_route(self):
        self.assertNotIn("'bug_report',",WS)
