"""Source contracts for compact V4 modal layout (no Qt renderer required).

Real PyQt6 screenshots and user action checks remain mandatory on Windows.
"""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import unittest

SOURCE_PATH = Path(__file__).resolve().parents[1] / 'modals.py'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
TREE = ast.parse(SOURCE)
CLASSES = {node.name: node for node in TREE.body if isinstance(node, ast.ClassDef)}


def method_source(classname: str, name: str) -> str:
    node = next(node for node in CLASSES[classname].body
                if isinstance(node, ast.FunctionDef) and node.name == name)
    return ast.get_source_segment(SOURCE, node)


def class_segment(classname: str, after_name: str) -> str:
    return SOURCE[SOURCE.index('class ' + classname + '('): SOURCE.index('class ' + after_name + '(')]


class CompactModalDensityContracts(unittest.TestCase):
    def test_syntax(self):
        compile(SOURCE, str(SOURCE_PATH), 'exec')

    def test_target_dialogs_only(self):
        self.assertIn('class V4TaskDialog(BaseTaskDialog):', SOURCE)
        self.assertIn('class V4ExpiredDialog(QDialog):', SOURCE)
        self.assertIn('COMPACT_MODAL_STYLE', SOURCE)
        self.assertIn('self._modal_title.use_compact_height()', SOURCE)

    def test_close_dialog_unchanged_exactly(self):
        segment = class_segment('V4CloseDialog', '_TemplateListManager')
        self.assertEqual(hashlib.sha256(segment.encode('utf-8')).hexdigest(),
                         'f575936387f6667f44be48f0fb5fa283bf0bbbaf6a5ef8e58d290fefc6037f89')
        self.assertIn("setup_modal(self,'Закрытие TaskTimer','brand',574,252)", segment)
        self.assertNotIn('COMPACT_MODAL_STYLE', segment)

    def test_compact_geometry_targets(self):
        task=ast.get_source_segment(SOURCE,CLASSES['V4TaskDialog'])
        expired=ast.get_source_segment(SOURCE,CLASSES['V4ExpiredDialog'])
        self.assertIn("setup_modal(self, title, 'file', 580, 475)",task)
        self.assertIn("setup_modal(self, 'Время вышло', 'clock', 550, 280)",expired)
        self.assertNotIn('setFixedSize(',task+expired)

    def test_deadline_one_row_with_original_widgets(self):
        task=ast.get_source_segment(SOURCE,CLASSES['V4TaskDialog'])
        self.assertIn("row('▦', 'Дедлайн', deadline_controls)",task)
        self.assertIn('deadline_row.addWidget(self.date_input, 3)',task)
        self.assertIn('deadline_row.addWidget(self.btn_calendar)',task)
        self.assertIn('deadline_row.addWidget(self.time_input, 2)',task)
        self.assertNotIn("row('▦','Дедлайн (дата)'",task)
        self.assertNotIn("row('◷','Дедлайн (время)'",task)

    def test_all_contract_fields_kept(self):
        task=ast.get_source_segment(SOURCE,CLASSES['V4TaskDialog'])
        for field in ('template_combo','client_input','task_input','date_input',
                      'time_input','color_input','subtasks_list','subtask_input',
                      'btn_add_subtask','btn_calendar','btn_manage_templates'):
            self.assertIn('self.'+field,task)

    def test_validation_and_quick_create_unchanged(self):
        task=ast.get_source_segment(SOURCE,CLASSES['V4TaskDialog'])
        self.assertIn('self.validate_and_accept',task)
        self.assertIn('self.quick_start_accept',task)
        self.assertIn('self.reject',task)
        self.assertIn('self.load_templates()',task)
        self.assertIn('self.template_combo.currentIndexChanged.connect(self.apply_template)',task)

    def test_plan_scroll_and_adaptive_content(self):
        task=ast.get_source_segment(SOURCE,CLASSES['V4TaskDialog'])
        self.assertIn('setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)',task)
        self.assertIn('model.rowsInserted.connect(self._refresh_plan_height)',task)
        self.assertIn('model.rowsRemoved.connect(self._refresh_plan_height)',task)
        self.assertIn('self.subtasks_list.setVisible(count > 0)',task)
        self.assertIn('self._empty_plan_label.setVisible(count == 0)',task)
        self.assertIn('min(78, 4 + count * row_height)',task)

    def test_edit_mode_and_checklist_fidelity(self):
        edit=method_source('V4TaskDialog','set_task_data')
        checklist=method_source('V4TaskDialog','get_subtasks_list')
        self.assertIn("self.btn_ok.setText('Сохранить')",edit)
        self.assertIn('self.btn_quick.hide()',edit)
        self.assertIn('widget.setEnabled(False)',edit)
        self.assertIn('entry.setData(Qt.ItemDataRole.UserRole, dict(item))',edit)
        self.assertIn('copy = dict(original)',checklist)
        self.assertIn("copy['text']=item.text()",checklist)
        self.assertIn("'done': False",checklist)

    def test_deadline_info_retained_and_wraps(self):
        expired=ast.get_source_segment(SOURCE,CLASSES['V4ExpiredDialog'])
        self.assertIn("label(f'Клиент: {client}'",expired)
        self.assertIn("label(f'Дедлайн: {when}'",expired)
        self.assertIn('name_label.setWordWrap(True)',expired)
        self.assertIn('client_label.setWordWrap(True)',expired)
        self.assertIn('when_label.setWordWrap(True)',expired)
        self.assertIn('Срок выполнения задачи наступил.',expired)
        self.assertNotIn('Плановое время по задаче',expired)

    def test_expired_exact_action_codes(self):
        expired=ast.get_source_segment(SOURCE,CLASSES['V4ExpiredDialog'])
        for code in (1,3,4,5,6):
            self.assertIn(f'self._choose({code})',expired)
        self.assertIn("action('Без звука', self.reject)",expired)
        self.assertIn('self.done(value)',expired)
        self.assertIn('QTimer.singleShot(15 * 60 * 1000,self.reject)',expired)

    def test_only_local_style_not_global(self):
        self.assertNotIn('QApplication.setStyleSheet(',SOURCE)
        self.assertEqual(SOURCE.count('self.setStyleSheet(STYLE + COMPACT_MODAL_STYLE)'),2)
        self.assertIn('QPushButton#v4Violet',SOURCE)
        self.assertIn('QPushButton#v4Primary',SOURCE)

    def test_no_data_service_replacement(self):
        for forbidden in ('TaskRepository(', 'DatabaseManager(', 'sqlite3.connect(',
                          'QTimer().start(', 'NotificationService(', 'os.remove('):
            self.assertNotIn(forbidden,SOURCE)


if __name__ == '__main__':
    unittest.main()
