"""Source/model checks: approved V4 templates integration (Qt runtime not required)."""
from __future__ import annotations
import ast, hashlib, pathlib, unittest

ROOT=pathlib.Path(__file__).resolve().parents[2]
MOD=(ROOT/'unified_v4/modals.py').read_text('utf-8')
UI=(ROOT/'unified_v4/templates_ui.py').read_text('utf-8')
ADAPTER=(ROOT/'unified_v4/template_data_adapter.py').read_text('utf-8')
PREVIEW=(ROOT/'visual_templates_v4/window.py').read_bytes()

class TemplateIntegrationContracts(unittest.TestCase):
    def test_compiles(self):
        for path in ('unified_v4/modals.py','unified_v4/templates_ui.py',
                     'unified_v4/template_data_adapter.py'):
            compile((ROOT/path).read_text('utf-8'),path,'exec')

    def test_approved_visual_preview_unchanged(self):
        self.assertEqual(hashlib.sha256(PREVIEW).hexdigest(),
                         'c0793e36ecb7bdb06b1b2ec58dc390ab3d694e9cf5e88c30c34df7467237e44d')

    def test_existing_task_dialog_routes_to_new_visual_wrapper(self):
        self.assertIn('from .templates_ui import V4TemplateManagerDialog',MOD)
        self.assertIn('dlg = V4TemplateManagerDialog(self.get_templates_cb, parent=self)',MOD)
        self.assertIn('self.load_templates()',MOD)
        self.assertIn('class V4TaskDialog(BaseTaskDialog):',MOD)

    def test_wrapper_reuses_approved_visual_components(self):
        self.assertIn('class V4TemplateManagerDialog(TemplateManagerPreview):', UI)
        self.assertIn('class V4TemplateEditor(TemplateEditPreview):', UI)
        self.assertIn('class V4TemplateDelete(TemplateDeletePreview):', UI)
        self.assertIn('self.setWindowModality(Qt.WindowModality.ApplicationModal)', UI)

    def test_data_is_only_test_profile(self):
        self.assertIn("not dev_root_allowed(Path(__file__).resolve().parents[1])",UI)
        self.assertIn("Path(get_app_dir()).resolve().name != 'TaskTimer_TestSandbox'",UI)
        self.assertNotIn('sqlite3.connect(',UI)
        self.assertNotIn('DatabaseManager(',UI)
        self.assertNotIn('TaskRepository(',UI)

    def test_events_are_original_business_handlers(self):
        for event in ('action_add_template','action_edit_template','action_delete_template'):
            self.assertIn('events.'+event+'.emit(',UI)
        self.assertIn('events.templates_changed.connect(self._on_templates_changed)',UI)
        self.assertIn('events.templates_changed.disconnect(self._on_templates_changed)',UI)

    def test_no_demo_data_in_test_manager(self):
        self.assertIn('self.records = convert_template_rows(self._get_templates_cb())',UI)
        self.assertIn("'TEST MODE'",UI)
        self.assertNotIn('self.records = list(DEMO_TEMPLATES)',UI)

    def test_row_mapping(self):
        from unified_v4.template_data_adapter import convert_template_rows
        records=convert_template_rows([(21,'Проверка','Проверить',1.5,'#f39c12'),
                                       (22,'Запись','',0,''),
                                       ('bad', 'Запись','',4,'#123456')])
        self.assertEqual(len(records),2)
        self.assertEqual(records[0].color_name,'Оранжевый')
        self.assertEqual(records[0].hours,1.5)
        self.assertEqual(records[1].color_name,'Без цвета')
        self.assertEqual(records[1].key,22)

    def test_invalid_rows_dont_crash(self):
        from unified_v4.template_data_adapter import convert_template_rows
        self.assertEqual(convert_template_rows(None),[])
        self.assertEqual(convert_template_rows([(),('bad',1,2,3,4)]),[])
        self.assertEqual(convert_template_rows([(6,'Task','Text',2,'#123456')])[0].color,'#123456')

    def test_legacy_sources_untouched(self):
        self.assertFalse(any(keyword in UI+ADAPTER for keyword in
                         ('from TaskTimer import','os.remove(', 'shutil.rmtree(', 'import sqlite3')))

if __name__=='__main__': unittest.main()
