"""Static safety/contract tests for three V4 TEST-only modal dialogs.

No Qt runtime is used here; real Windows PyQt6 smoke tests are mandatory.
"""
from __future__ import annotations
import ast
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
MODAL=(ROOT/'modals.py').read_text(encoding='utf-8')
HOST=(ROOT/'modal_host.py').read_text(encoding='utf-8')
WORK=(ROOT/'workspace.py').read_text(encoding='utf-8')
LAUNCH=(ROOT/'launcher.py').read_text(encoding='utf-8')


class ModalContracts(unittest.TestCase):
    def test_all_compiles(self):
        for p in (ROOT/'modals.py',ROOT/'modal_host.py',ROOT/'workspace.py',ROOT/'launcher.py',ROOT/'modal_preview.py'):
            compile(p.read_text(encoding='utf-8'),str(p),'exec')

    def test_expected_dialog_classes_exist(self):
        tree=ast.parse(MODAL)
        names={node.name for node in tree.body if isinstance(node,ast.ClassDef)}
        self.assertTrue({'V4CloseDialog','V4TaskDialog','V4ExpiredDialog','ModalTitle'}<=names)

    def test_modal_task_inherits_data_contract(self):
        self.assertIn('class V4TaskDialog(BaseTaskDialog):',MODAL)
        self.assertIn('def get_subtasks_list(self):',MODAL)
        self.assertIn('def set_task_data(self,task):',MODAL)
        self.assertIn('self.validate_and_accept',MODAL)
        self.assertIn('self.quick_start_accept',MODAL)
        self.assertIn('self.load_templates()',MODAL)

    def test_edit_does_not_lose_checklist(self):
        self.assertIn('dict(original)',MODAL)
        self.assertIn("copy['text']=item.text()",MODAL)
        self.assertIn('widget.setEnabled(False)',MODAL)
        self.assertIn('Изменяйте чек-лист через инспектор задачи.',MODAL)

    def test_task_dialog_keeps_real_fields(self):
        for field in ('template_combo','client_input','task_input','date_input',
                      'time_input','color_input','subtasks_list','start_immediately'):
            self.assertIn(field,MODAL)

    def test_close_no_auto_exit(self):
        self.assertIn("self.choice='cancel'",MODAL)
        self.assertIn("self._choose('tray')",MODAL)
        self.assertIn("self._choose('quit')",MODAL)
        self.assertIn("if dialog.choice != 'quit':",HOST)
        self.assertIn('event.ignore()',HOST)

    def test_quit_delegates_to_original(self):
        self.assertIn('self.force_quit=True',HOST)
        self.assertIn('return super().closeEvent(event)',HOST)
        self.assertIn('getattr(self,\'_cloud_exit_backup_completed\',False)',HOST)

    def test_tray_keeps_original_behavior(self):
        self.assertIn('QSystemTrayIcon.isSystemTrayAvailable()',HOST)
        self.assertIn('self.save_settings()',HOST)
        self.assertIn('self.tray_icon.showMessage(',HOST)

    def test_deadline_not_fictitious_plan(self):
        self.assertIn('Дедлайн:',MODAL)
        self.assertIn('Срок выполнения задачи наступил.',MODAL)
        self.assertNotIn('План 01:00:00',MODAL)
        self.assertNotIn('Плановое время по задаче',MODAL)

    def test_deadline_action_map(self):
        for value in (1,3,4,5,6):
            self.assertIn(f'self._choose({value})',MODAL)
            self.assertIn(f'result == {value}',HOST)
        self.assertIn('NotificationService.stop_sound()',HOST)
        self.assertIn('QTimer.singleShot(15 * 60 * 1000,self.reject)',MODAL)

    def test_deadline_uses_existing_task_actions(self):
        self.assertIn('events.action_start_work.emit(task)',HOST)
        self.assertIn('events.action_reschedule_task.emit(task)',HOST)
        self.assertIn('events.action_complete_task.emit(task)',HOST)
        self.assertIn('self.snooze_one_hour(task)',HOST)

    def test_athena_is_draft_not_model(self):
        self.assertIn('workspace._open_athena_draft(',HOST)
        self.assertIn('VISUAL DEMO',HOST)
        self.assertNotIn('SmartAssistantWidget(',HOST)

    def test_only_unified_test_host(self):
        self.assertIn('class V4DialogHost(UnifiedModalHostMixin, V4Host):',LAUNCH)
        self.assertIn('win = V4DialogHost()',LAUNCH)
        self.assertIn('launch_session',LAUNCH)
        self.assertLess(LAUNCH.index("ensure_profile_ready(spec)"),LAUNCH.index('from .host import V4Host'))

    def test_no_production_data_access(self):
        for bad in ('sqlite3.connect(', 'TaskRepository(', 'DatabaseManager(', 'os.remove(', 'shutil.rmtree('):
            self.assertNotIn(bad,MODAL+HOST)

    def test_preview_does_not_load_service_host(self):
        preview=(ROOT/'modal_preview.py').read_text(encoding='utf-8')
        self.assertIn("mode=='close'",preview)
        self.assertIn("mode=='contract'",preview)
        self.assertIn("mode=='expired'",preview)
        self.assertNotIn('from TaskTimer import',preview)
        self.assertNotIn('TaskRepository(',preview)

    def test_graphical_form_is_qt_not_generated_image(self):
        self.assertIn('QFrame#v4ModalFrame',MODAL)
        self.assertIn('class ModalTitle(QWidget)',MODAL)
        self.assertIn('QLinearGradient',MODAL)
        self.assertNotIn('image_gen',MODAL)
        self.assertNotIn('background-image:',MODAL)

    def test_workspace_task_form(self):
        self.assertIn('dialog_class = V4TaskDialog',WORK)
        self.assertIn('class UnifiedWorkspaceV4(QWidget)',WORK)

if __name__=='__main__':unittest.main()
