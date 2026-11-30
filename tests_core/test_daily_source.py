"""Real editor/controller regressions on temporary data, without external services."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch


class DailySource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = tempfile.TemporaryDirectory()
        cls.env = patch.dict(os.environ, {'APPDATA': cls.profile.name})
        cls.argv = patch.object(sys, 'argv', ['checks', '--test'])
        cls.env.start(); cls.argv.start()
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app = ensure_qt_test_application()

    @classmethod
    def tearDownClass(cls):
        import logging
        for handler in list(logging.getLogger('TaskTimer').handlers):
            handler.close(); logging.getLogger('TaskTimer').removeHandler(handler)
        cls.env.stop(); cls.argv.stop(); cls.profile.cleanup()

    def test_navigation_refuses_both_failed_editors(self):
        from unified_v4.workspace import UnifiedWorkspaceV4
        for route, method in [('home', 'flush_notes'), ('notes', 'flush_pending')]:
            calls = []
            fake = NS(_route=route, screens={route:NS(**{method:lambda:False}), 'analytics':NS()},
                      stack=NS(setCurrentWidget=lambda w:calls.append('switched')),
                      _show_operation_error=calls.append)
            self.assertFalse(UnifiedWorkspaceV4.open_route(fake, 'analytics'))
            self.assertEqual(fake._route, route)
            self.assertNotIn('switched', calls)

    def test_navigation_works_after_successful_save(self):
        from unified_v4.workspace import UnifiedWorkspaceV4
        calls=[]
        fake=NS(_route='home',screens={'home':NS(flush_notes=lambda:True),
                'analytics':NS(refresh_live_data=lambda:calls.append('refresh'))},
                stack=NS(setCurrentWidget=lambda w:calls.append('switched')),
                _update_selected_rail=lambda:None)
        self.assertTrue(UnifiedWorkspaceV4.open_route(fake,'analytics'))
        self.assertEqual(fake._route,'analytics')
        self.assertEqual(calls,['switched','refresh'])

    def test_search_filters_message_text_without_changing_history(self):
        from visual_athena_v4.window import AthenaV4Window
        from visual_athena_v4.demo_model import Message
        page=AthenaV4Window('compact')
        try:
            page._shared_conversation=NS(model_hint=lambda:('',[]))
            page.session.current.messages=[Message('user','Сверить документы',''),Message('assistant','Ответ про налоги','')]
            before=list(page.session.current.messages)
            page.search.setText('НАЛОГИ')
            self.assertEqual(page.chat_col.count(),2)  # one message and stretch
            self.assertEqual(page.thread_title.text(),'Найдено сообщений: 1')
            page.search.setText('нет такого текста')
            self.assertEqual(page.chat_col.count(),1)
            page.search.clear()
            self.assertEqual(page.chat_col.count(),3)
            self.assertEqual(page.session.current.messages,before)
        finally:
            page.close();page.deleteLater();self.app.processEvents()

    def test_cancel_button_invalidates_late_answer(self):
        from PyQt6.QtWidgets import QWidget
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        from visual_athena_v4.window import AthenaV4Window
        from threading import Event
        profile=Path(self.profile.name)/'TaskTimer_TestSandbox';profile.mkdir(exist_ok=True)
        host=QWidget();host.is_test_mode=True;host.app_dir=str(profile);host.tz_offset=4
        bridge=AthenaSharedConversation(host,NS(get_all=lambda:[]))
        page=AthenaV4Window('compact');release=Event()
        try:
            bridge.dialogue.ask=lambda *a,**k: (release.wait(3), 'Late answer')[1]
            page.attach_live_conversation(bridge)
            self.assertTrue(bridge.submit('Обычный вопрос'))
            self.assertFalse(page.cancel_button.isHidden())
            page.cancel_button.click()
            self.assertFalse(bridge.busy)
            self.assertTrue(page.cancel_button.isHidden())
            release.set();bridge._worker.join(4);bridge._drain()
            self.assertNotIn('Late answer',str(bridge.store.read()))
        finally:
            release.set();bridge.shutdown();page.close();host.close()
            page.deleteLater();host.deleteLater();self.app.processEvents()

    def test_checklist_edit_undo_redo_and_stale_dialog(self):
        from tabs.database import DatabaseManager
        from tabs.repository import TaskRepository
        from tabs.models import Task
        from tabs.controller import AppController
        from unified_v4.checklist_manager import ChecklistManager
        with tempfile.TemporaryDirectory() as folder:
            db=DatabaseManager(Path(folder)/'tasks.db');repo=TaskRepository(db)
            task=Task(task='Test',subtasks=[{'text':'Before','completed':True,'extra':7},{'text':'Remove','completed':False}])
            repo.add(task);control=AppController(repo,db,lambda:4)
            dialog=ChecklistManager(repo.get_by_id(task.id),control)
            stale=ChecklistManager(repo.get_by_id(task.id),control)
            try:
                dialog.items.item(0).setText('Renamed');dialog.items.setCurrentRow(1);dialog.remove()
                self.assertTrue(dialog.save())
                self.assertEqual(repo.get_by_id(task.id).subtasks,[{'text':'Renamed','completed':True,'extra':7}])
                stale.items.item(0).setText('Stale')
                self.assertFalse(stale.save())
                self.assertEqual(stale.result(),0)
                self.assertTrue(control.handle_undo())
                self.assertEqual(repo.get_by_id(task.id).subtasks,task.subtasks)
                self.assertTrue(control.handle_redo())
                self.assertEqual(repo.get_by_id(task.id).subtasks[0]['text'],'Renamed')
            finally:
                control.shutdown();dialog.close();stale.close()
                dialog.deleteLater();stale.deleteLater();self.app.processEvents()

    def test_context_contains_selected_data_and_is_bounded(self):
        import json
        from tabs.models import Task, HistoryEvent
        from datetime import datetime
        from unified_v4.athena_task_context import selected_task_context
        task=Task(task='Selected',notes='<p>Useful <b>note</b></p>',
                  subtasks=[{'text':'Check','completed':True}],
                  history=[HistoryEvent(datetime.now(),'Action','Detail')])
        data=json.loads(selected_task_context(task))
        self.assertEqual(data['id'],task.id)
        self.assertIn('Useful',data['notes'])
        self.assertNotIn('<b>',data['notes'])
        self.assertEqual(data['checklist'][0]['text'],'Check')
        self.assertEqual(data['history'][0]['action'],'Action')
        task.notes='x'*100000
        self.assertEqual(len(json.loads(selected_task_context(task))['notes']),2500)
        task.deleted=True
        self.assertEqual(selected_task_context(task),'')

    def test_model_receives_captured_context_and_can_disable_it(self):
        from PyQt6.QtWidgets import QWidget
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        from tabs.models import Task
        profile=Path(self.profile.name)/'TaskTimer_TestSandbox';profile.mkdir(exist_ok=True)
        host=QWidget();host.is_test_mode=True;host.app_dir=str(profile);host.tz_offset=4
        bridge=AthenaSharedConversation(host,NS(get_all=lambda:[]))
        selected=[Task(task='Only selected',notes='Private selected note')]
        bridge.context_provider=lambda:selected[0]
        captured=[]
        bridge.dialogue.ask=lambda question,**kwargs:captured.append(question) or 'Answer'
        try:
            self.assertTrue(bridge.submit('Объясни ситуацию'))
            selected[0]=Task(task='Different selection')
            bridge._worker.join(4);bridge._drain()
            self.assertIn('Private selected note',captured[0])
            self.assertNotIn('Different selection',captured[0])
            bridge.use_task_context=False
            self.assertTrue(bridge.submit('Общий вопрос'))
            bridge._worker.join(4);bridge._drain()
            self.assertEqual(captured[1],'Общий вопрос')
        finally:
            bridge.shutdown();host.close();host.deleteLater();self.app.processEvents()
