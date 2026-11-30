"""Daily workflow regressions, isolated SQLite and offline model responses."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock,patch
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[2]

class DailyWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def test_parallel_start_pause_restart_and_undo(self):
        from tabs.database import DatabaseManager
        from tabs.repository import TaskRepository
        from tabs.controller import AppController
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'APPDATA':tmp}),patch.object(sys,'argv',['test','--test']):
            db=DatabaseManager(Path(tmp)/'tasks.db');repo=TaskRepository(db)
            control=AppController(repo,db,lambda:3);control.allow_parallel=True
            try:
                keys=[control.handle_add_task({'task':name,'date':'17.11.2026','time':'12:00'}) for name in ('Первый','Второй')]
                for key in keys:self.assertTrue(control.handle_start_work(repo.get_by_id(key)))
                self.assertEqual([t.status for t in db.load_tasks()],['В работе','В работе'])
                self.assertTrue(all(t.active_since for t in db.load_tasks()))
                self.assertTrue(control.handle_pause_task(repo.get_by_id(keys[0])))
                self.assertEqual(repo.get_by_id(keys[1]).status,'В работе')
                self.assertEqual(control.active_task_id,keys[1])
                db.journal.undo();repo.force_reload();control._sync_active_state()
                self.assertEqual([t.status for t in db.load_tasks()],['В работе','В работе'])
            finally:
                control.shutdown()
                import logging
                for handler in list(logging.getLogger('TaskTimer').handlers):handler.close();logging.getLogger('TaskTimer').removeHandler(handler)
    def test_latest_screenshot_and_tag_view(self):
        from tabs.models import Task
        from visual_prototype_v4.live_adapter import view_task
        from visual_prototype_v4.live_integration import LiveWorkspaceV4
        from PyQt6.QtGui import QImage,QColor,QPixmap
        with tempfile.TemporaryDirectory() as tmp:
            paths=[str(Path(tmp)/name) for name in ('old.png','new.png')]
            for path,tone in zip(paths,('red','green')):
                image=QImage(8,8,QImage.Format.Format_RGB32);image.fill(QColor(tone));image.save(path)
            task=Task(task='Две картинки',notes='\n'.join('[Скриншот-отчет: '+p+']' for p in paths),color='#ab55cc')
            inspector=Mock();inspector.thumb=QPixmap()
            host=Mock();host.inspector=inspector;host.main_win.tz_offset=3
            LiveWorkspaceV4._show_inspector(host,task)
            self.assertEqual(inspector.files_entries[0][2],paths[-1])
            self.assertEqual(inspector.thumb.toImage().pixelColor(0,0),QColor('green'))
            self.assertEqual(view_task(task).tag_color,'#ab55cc')
    def test_checklist_clear_requires_confirmation_and_controller_save(self):
        from tabs.models import Task
        from unified_v4.checklist_manager import ChecklistManager
        from PyQt6.QtWidgets import QMessageBox
        control=Mock();control.handle_update_subtasks.return_value=True
        task=Task(subtasks=[{'text':'Первый','completed':True},{'text':'Второй','completed':False}])
        dialog=ChecklistManager(task,control)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No):dialog.clear_all()
        self.assertEqual(dialog.items.count(),2)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):dialog.clear_all()
        control.handle_update_subtasks.assert_not_called();self.assertEqual(dialog.items.count(),0)
        self.assertTrue(dialog.save());control.handle_update_subtasks.assert_called_once_with(task.id,[],expected_updated_at=task.updated_at.isoformat())
    def test_model_uses_reported_id_even_for_external_server(self):
        from AI.core.local_classifier import LocalQwenResponder,LlamaServerManager
        response=io.BytesIO(json.dumps({'choices':[{'message':{'content':'Работаю.'}}]}).encode())
        with patch.object(LlamaServerManager,'_get_server_model_id',return_value='Qwen3-Custom.gguf'),patch('AI.core.local_classifier.urllib.request.urlopen',return_value=response) as request:
            answer=LocalQwenResponder(auto_start_server=False).respond('Привет')
        self.assertEqual(answer,'Работаю.')
        self.assertEqual(json.loads(request.call_args.args[0].data)['model'],'Qwen3-Custom.gguf')
    def test_http_error_includes_code_and_action_without_response_body(self):
        from unified_v4.athena_errors import describe_model_error
        text=describe_model_error(HTTPError('http://localhost',503,'error',{},None))
        self.assertIn('503',text);self.assertIn('загружается',text);self.assertNotIn('http://',text)
    def test_context_overflow_has_one_bounded_retry_and_explicit_notice(self):
        from AI.core.local_classifier import LocalQwenResponder,LlamaServerManager
        error=HTTPError('http://localhost',400,'bad request',{},io.BytesIO(b'{"error":{"message":"request exceeds context size"}}'))
        response=io.BytesIO(json.dumps({'choices':[{'message':{'content':'Готова.'}}]}).encode())
        with patch.object(LlamaServerManager,'_get_server_model_id',return_value='real-model'),patch('AI.core.local_classifier.urllib.request.urlopen',side_effect=[error,response]) as request:
            answer=LocalQwenResponder(False).respond('История '*1000+'Новый запрос пользователя: Привет')
        self.assertIn('сокращённая история',answer);self.assertEqual(request.call_count,2)
        retry=json.loads(request.call_args.args[0].data)
        self.assertEqual(len(retry['messages']),2);self.assertEqual(retry['max_tokens'],128)
    def test_common_channel_allows_future_major_but_never_downgrades(self):
        from unified_v4.update_core import select_release,REPO
        release={'tag_name':'v5.0','html_url':REPO+'/releases/tag/v5.0','assets':[]}
        self.assertEqual(select_release([release],False,current='4.0')['version'],'5.0')
        self.assertFalse(select_release([release],False,current='5.1')['url'])
    def test_template_popup_scroll_selection_and_reload(self):
        from unified_v4.modals import V4TaskDialog
        from unified_v4.combo_popup_guard import install_combo_popup_guard,popup_bounds
        from PyQt6.QtCore import Qt
        from PyQt6.QtTest import QTest
        install_combo_popup_guard(self.app)
        entries=[(i,'Шаблон '+str(i),'Текст '+str(i),'[]','#ab55cc') for i in range(80)]
        dialog=V4TaskDialog(get_templates_cb=lambda:entries);dialog.show();self.app.processEvents()
        try:
            combo=dialog.template_combo;combo.showPopup();QTest.qWait(20)
            self.assertTrue(popup_bounds(combo).contains(combo.view().window().frameGeometry()))
            index=combo.model().index(65,0);combo.view().setCurrentIndex(index);combo.view().scrollTo(index);QTest.qWait(20)
            self.assertTrue(combo.view().viewport().rect().contains(combo.view().visualRect(index).center()),(combo.view().geometry(),combo.view().visualRect(index),combo.view().verticalScrollBar().value()))
            QTest.mouseClick(combo.view().viewport(),Qt.MouseButton.LeftButton,pos=combo.view().visualRect(index).center())
            self.assertEqual(combo.currentData()[0],64);self.assertEqual(dialog.task_input.text(),'Текст 64')
            dialog.load_templates();self.assertEqual(combo.currentData()[0],64)
        finally:dialog.close();dialog.deleteLater();self.app.processEvents()

if __name__=='__main__':unittest.main()
