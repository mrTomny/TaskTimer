"""Source-level V4 contracts. NOT a substitute for real Windows PyQt6 checks."""
from __future__ import annotations
import ast
import pathlib
import unittest

PACKAGE = pathlib.Path(__file__).resolve().parents[1]
SOURCE = (PACKAGE / 'workspace.py').read_text(encoding='utf-8')
LAUNCHER = (PACKAGE / 'launcher.py').read_text(encoding='utf-8')
THEME = (PACKAGE / 'embedded_theme.py').read_text(encoding='utf-8')


class UnifiedV4Contract(unittest.TestCase):
    def test_compiles(self):
        for file in ('workspace.py', 'launcher.py', '__init__.py', 'embedded_theme.py'):
            path = PACKAGE / file
            compile(path.read_text(encoding='utf-8'), str(path), 'exec')

    def test_all_seven_screens(self):
        for name in ('LiveWorkspaceV4', 'PersonalNotesUnifiedV4', 'CalendarLiveV4', 'AnalyticsLiveV4',
                     'SettingsLiveV4', 'AthenaV4Window', 'ArchiveV4Window'):
            self.assertIn(name, SOURCE)

    def test_only_one_stack(self):
        self.assertIn('QStackedWidget(self)', SOURCE)
        self.assertIn('self.stack.addWidget(page)', SOURCE)
        self.assertIn('self.stack.setCurrentWidget', SOURCE)

    def test_no_second_services(self):
        forbidden = ('DatabaseManager(', 'TaskRepository(', 'AppController(',
                     'QTimer(', 'create_engine(', 'SmartAssistantWidget(')
        for keyword in forbidden:
            self.assertNotIn(keyword, SOURCE)

    def test_old_interfaces_not_inherited(self):
        self.assertIn('class UnifiedWorkspaceV4(QWidget)', SOURCE)
        self.assertNotIn('ClassicWorkspace(', SOURCE)
        self.assertNotIn('Classic4Preview(', SOURCE)

    def test_standalone_windows_become_children(self):
        self.assertIn('page.setWindowFlags(Qt.WindowType.Widget)', SOURCE)
        self.assertIn('page.titlebar.hide()', SOURCE)
        self.assertIn('old_rail.hide()', SOURCE)

    def test_navigation_router(self):
        self.assertIn('self.rail.choose = self._navigate_from_index', SOURCE)
        self.assertIn('def open_route(self, route):', SOURCE)
        self.assertIn('route = NAV_ROUTES[index]', SOURCE)

    def test_existing_task_dialog_contract(self):
        self.assertIn('dialog_class = V4TaskDialog', SOURCE)
        self.assertIn('from .modals import V4TaskDialog', SOURCE)

    def test_archive_approved_preview_embedded_with_live_test_adapter(self):
        self.assertIn("'archive': ArchiveV4Window('compact')", SOURCE)
        self.assertIn("'archive': 4", SOURCE)
        self.assertIn("('Alt+6', lambda: self.open_route('archive'))", SOURCE)
        self.assertIn("'Архив', 'Хрона'", SOURCE)
        self.assertIn("self.screens['archive'].set_live_records((), profile='WORK' if working() else 'TEST')", SOURCE)
        self.assertIn('load_test_archive_records(self.main_win, self.task_repo)', SOURCE)
        self.assertNotIn("'Архив (ещё не подключён)'", SOURCE)
        self.assertNotIn('if route is None:', SOURCE)
        self.assertIn('page.titlebar.hide()', SOURCE)

    def test_notes_are_saved_on_navigation_and_close(self):
        self.assertIn("self.screens['home'].flush_notes()", SOURCE)
        self.assertIn('QEvent.Type.Close', SOURCE)

    def test_athena_draft_no_fake_ai_response(self):
        self.assertIn('home.athena.on_query = self._open_athena_draft', SOURCE)
        self.assertIn("self.screens['athena']._set_prompt(prompt)", SOURCE)
        self.assertNotIn('athena._send()', SOURCE)

    def test_old_assistant_dialog_disconnected(self):
        self.assertIn('returnPressed.disconnect()', SOURCE)

    def test_active_page_state_preserved(self):
        self.assertIn('self.stack.setCurrentWidget(self.screens[route])', SOURCE)
        self.assertNotIn('page.deleteLater()', SOURCE)

    def test_shared_window_shortcuts(self):
        self.assertIn("('F11', self._toggle_max)", SOURCE)
        self.assertIn('shortcut.setEnabled(False)', SOURCE)

    def test_test_mode_is_set_before_service_import(self):
        self.assertLess(LAUNCHER.index("ensure_profile_ready(spec)"),
                        LAUNCHER.index('from .host import V4Host'))
        self.assertIn('launch_session', LAUNCHER)
        self.assertIn("not dev_root_allowed(root)", LAUNCHER)

    def test_live_test_athena_is_not_claimed_demo(self):
        self.assertIn('Calendar/Archive/Analytics: LIVE TEST read-only; Settings: TEST selective edit; Chrona: shared TEST conversation', LAUNCHER)
        self.assertIn('Calendar/Archive/Analytics: LIVE TEST read-only', LAUNCHER)
        # Check the actual wiring, not assistant branding in a docstring.
        self.assertIn('shared_athena = AthenaSharedConversation(main_win, task_repo)', SOURCE)
        self.assertIn('main_win._v4_athena_shared_conversation = shared_athena', SOURCE)
        self.assertIn("self.screens['athena'].attach_live_conversation(shared_athena)", SOURCE)
        mini = (PACKAGE.parent / 'mini_players_v4' / 'athena_live_status.py').read_text(encoding='utf-8')
        self.assertIn("self._shared_conversation = getattr(host, '_v4_athena_shared_conversation', None)", mini)
        self.assertIn('self._shared_conversation.store.read()', mini)
        self.assertIn("'notes': PersonalNotesUnifiedV4(controller)", SOURCE)

    def test_ast_no_source_modification(self):
        for code in (SOURCE, LAUNCHER, THEME):
            parsed = ast.parse(code)
            calls = [n for n in ast.walk(parsed) if isinstance(n, ast.Call)]
            forbidden = {'unlink', 'write_text', 'write_bytes', 'remove', 'rmtree'}
            for n in calls:
                if isinstance(n.func, ast.Attribute):
                    self.assertNotIn(n.func.attr, forbidden)

    def test_main_exact_chrome_is_reused_not_imitated(self):
        self.assertIn('self.titlebar = home.top', SOURCE)
        self.assertIn('self.rail = home.rail', SOURCE)
        self.assertIn('home.layout_root.removeWidget(self.titlebar)', SOURCE)
        self.assertIn('home.layout_main.removeWidget(self.rail)', SOURCE)
        self.assertNotIn('NavigationRail(', SOURCE)
        self.assertNotIn('MainV4TitleBar(', SOURCE)

    def test_calendar_standalone_theme_restored_locally(self):
        self.assertIn('from visual_calendar_v4.theme import STYLE as CALENDAR_STYLE', SOURCE)
        self.assertIn('page.setStyleSheet(CALENDAR_STYLE)', SOURCE)
        self.assertNotIn('QApplication.setStyleSheet(', SOURCE)

    def test_athena_integrated_theme_keeps_local_amethyst(self):
        self.assertIn("page.setStyleSheet(ATHENA_STYLE + '\\n' + ATHENA_UNIFIED_OVERRIDES)", SOURCE)
        for name in ('conversationList', 'conversationMain', 'contextPanel', 'hero', 'composer'):
            self.assertIn('QFrame#' + name, THEME)
        self.assertIn('QPushButton#primary', THEME)
        self.assertIn('#171B24', THEME)

    def test_one_visible_sidebar_for_all_routes(self):
        self.assertIn('self._update_selected_rail()', SOURCE)
        self.assertIn('self.rail.active =', SOURCE)
        self.assertNotIn('for route, page in self.screens.items():\n            if route ==', SOURCE)
        self.assertIn('old_rail.hide()', SOURCE)

    def test_approved_home_sidebar_and_inspector_compact_rules(self):
        self.assertIn('rail_width = 76 if w >= 1400 else 60 if w >= 1040 else 53', SOURCE)
        self.assertIn('available >= 670', SOURCE)
        self.assertIn('home.athena.setFixedHeight(151 if w >= 1450 else 87)', SOURCE)


if __name__ == '__main__':
    unittest.main()
