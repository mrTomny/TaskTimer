"""Static API/safety tests; Qt visual and Windows event tests remain pending."""
from __future__ import annotations
import ast
import hashlib
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
FILES={name:(ROOT/name).read_text(encoding='utf-8') for name in
       ('secondary_ui.py','secondary_preview.py','modals.py','modal_host.py','workspace.py','launcher.py')}
LEGACY=(ROOT.parent/'visual_prototype_v4/live_integration.py').read_text(encoding='utf-8')


class SecondaryUISafety(unittest.TestCase):
    def test_compiles(self):
        for name,source in FILES.items():
            compile(source,name,'exec')

    def test_qt_picker_is_not_legacy_red_calendar(self):
        s=FILES['secondary_ui.py']
        self.assertIn('class V4DatePickerDialog(QDialog)',s)
        self.assertIn('QGridLayout()',s)
        self.assertIn('range(42)',s)
        self.assertNotIn('QCalendarWidget',s)
        self.assertNotIn('QApplication.setStyleSheet(',s)

    def test_picker_result_contract(self):
        s=FILES['secondary_ui.py']
        self.assertIn("toString('dd.MM.yyyy')",s)
        self.assertIn('QDialog.DialogCode.Accepted',s)
        self.assertIn('return None',s)
        self.assertIn("self.date_input.setText(date_text)",s)

    def test_task_dialog_picker_override(self):
        s=FILES['modals.py']
        self.assertIn('from .secondary_ui import choose_v4_date',s)
        self.assertIn('def pick_date(self):',s)
        self.assertIn('self.date_input.setText(chosen)',s)
        self.assertIn('self.btn_calendar = action(',s)

    def test_reschedule_original_constructor_and_contract(self):
        s=FILES['secondary_ui.py']
        self.assertIn('def __init__(self, parent=None, current_date=',s)
        for part in ('self.tz_offset','self.base_date_str','self.base_time_str',
                     'self.date_input','self.time_input','self.btn_calendar',
                     'def pick_date','def shift_datetime','def validate_and_accept',
                     'def get_new_datetime'):
            self.assertIn(part,s)
        self.assertIn("return {'date': self.date_input.text().strip()",s)
        self.assertIn('smart_parse_datetime(',s)
        self.assertIn('base + timedelta(hours=hours, days=days)',s)

    def test_reschedule_real_event_bus(self):
        s=FILES['modal_host.py']
        self.assertIn('def reschedule_task(self, task_obj=None)',s)
        self.assertIn('V4RescheduleDialog(self, date, time, self.tz_offset)',s)
        self.assertIn('NotificationService.stop_sound()',s)
        self.assertIn("events.action_save_reschedule.emit(getattr(task_obj, 'id', None), new_dt)",s)
        self.assertNotIn('TaskRepository(',s)

    def test_menu_shell_only_and_precise_anchor(self):
        s=FILES['workspace.py']
        self.assertIn('self._install_v4_secondary_menus()',s)
        self.assertIn('home.actions.on_action = task_action',s)
        self.assertIn('max(0, host.width() - hint.width()), -hint.height() - 6',s)
        self.assertIn('home._edit_task()',s)
        self.assertIn('home._timer_action(0)',s)
        self.assertIn('home._add_check()',s)
        self.assertIn("start.setEnabled(task is not None and str(getattr(task, 'status', '')) != 'В работе')",s)

    def test_text_editor_menu_preserves_standard_ops(self):
        s=FILES['workspace.py']
        self.assertIn('editor.createStandardContextMenu()',s)
        self.assertIn('editor.setFontWeight(700)',s)
        self.assertIn('editor.setFontItalic(',s)
        self.assertIn('editor.setFontUnderline(',s)
        self.assertIn('editor.selectAll()',s)

    def test_popup_never_mutates_global_palette(self):
        s=FILES['secondary_ui.py']
        self.assertIn('menu.setStyleSheet(V4_MENU_STYLE)',s)
        self.assertIn('#A16A49',s)
        self.assertNotIn('#FF0000',s)
        self.assertNotIn('QApplication.setStyleSheet',s)

    def test_legacy_visual_screen_unchanged(self):
        # This patch should not modify visual_prototype_v4's legacy view.
        self.assertIn('menu=QMenu(self)',LEGACY)
        self.assertIn('self.actions.on_action=self._action',LEGACY)

    def test_close_dialog_exact_segment_unchanged(self):
        src=FILES['modals.py']
        seg=src[src.index('class V4CloseDialog('):src.index('class _TemplateListManager(')]
        self.assertEqual(hashlib.sha256(seg.encode()).hexdigest(),
                         'f575936387f6667f44be48f0fb5fa283bf0bbbaf6a5ef8e58d290fefc6037f89')

    def test_safe_preview_no_tasktimer_launch(self):
        s=FILES['secondary_preview.py']
        for word in ('reschedule','date','menu'):
            self.assertIn(f"mode == '{word}'",s)
        for bad in ('from TaskTimer import','TaskRepository(', 'AppController(',
                    'sqlite3.connect(', 'os.remove('):
            self.assertNotIn(bad,s)

    def test_no_new_timers_or_db(self):
        sources=FILES['secondary_ui.py']+FILES['secondary_preview.py']
        for forbidden in ('TaskRepository(', 'DatabaseManager(',
                          'events.action_', 'sqlite3.connect(', 'QTimer().start('):
            self.assertNotIn(forbidden,sources)

    def test_source_ast_integration(self):
        for name in ('secondary_ui.py','modals.py','modal_host.py','workspace.py'):
            ast.parse(FILES[name])


if __name__=='__main__':unittest.main()
