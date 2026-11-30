"""Tabs close without deleting; only explicit, confirmed actions delete notes."""
import unittest
from unittest.mock import patch
from PyQt6.QtCore import Qt
import tests_core.test_working_settings as fixtures


class LiveNotesBehavior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.WorkingSettings.setUpClass();cls.app=fixtures.WorkingSettings.app

    def setUp(self):
        self.fixture=fixtures.WorkingSettings();self.fixture.app=self.app;self.fixture.setUp()
        from tabs.repository import TaskRepository
        from tabs.controller import AppController
        from unified_v4.personal_notes_integration import PersonalNotesUnifiedV4
        self.db=self.fixture.db;self.controller=AppController(TaskRepository(self.db),self.db,lambda:4)
        self.first=self.db.add_note('TEST MODE — пользовательский заголовок','Личный текст TEST MODE остаётся без изменений')
        self.second=self.db.add_note('Вторая заметка','Другой текст')
        self.notes=PersonalNotesUnifiedV4(self.controller);self.notes.resize(1000,650);self.notes.show();self.app.processEvents()

    def tearDown(self):
        self.notes._autosave.stop();self.notes.model._dirty.clear();self.notes.close();self.notes.deleteLater()
        self.controller.shutdown();self.fixture.tearDown();self.fixture.doCleanups()

    def rows(self):return self.controller.get_notes()

    def test_cross_closes_last_tab_and_reopen_from_list_preserves_storage(self):
        before=self.rows();self.notes._on_tab_close(self.notes._tab_index(self.first))
        self.assertEqual(self.notes.tabs.count(),0);self.assertIsNone(self.notes.active_key)
        self.assertFalse(self.notes.confirm.isVisible());self.assertEqual(self.rows(),before)
        self.assertEqual(self.notes.notes_list.count(),2)
        self.notes.notes_list.setCurrentRow(0);self.app.processEvents()
        self.assertEqual(self.notes.active_key,self.first);self.assertEqual(self.notes.tabs.count(),1)
        self.assertEqual(self.notes.text_edit.toPlainText(),before[0][2])

    def test_close_inactive_tab_keeps_current_note_and_all_rows(self):
        self.notes._open_note(self.second);before=self.rows()
        self.notes._on_tab_close(self.notes._tab_index(self.first))
        self.assertEqual(self.notes.active_key,self.second);self.assertEqual(self.rows(),before)
        self.assertEqual(self.notes.tabs.count(),1)

    def test_close_saves_pending_body_and_title(self):
        self.notes.text_edit.setPlainText('Изменённый текст')
        self.notes.title_edit.setText('Новое название')
        self.notes._on_tab_close(self.notes._tab_index(self.first))
        saved={key:(title,body) for key,title,body in self.rows()}
        self.assertEqual(saved[self.first],('Новое название','Изменённый текст'))
        self.assertEqual(self.notes.tabs.count(),0)

    def test_failed_save_keeps_tab_open_and_text_available(self):
        self.notes.text_edit.setPlainText('Не потерять несохранённое')
        with patch.object(self.db,'update_note_content',side_effect=OSError('disk full')):
            self.notes._on_tab_close(self.notes._tab_index(self.first))
        self.assertEqual(self.notes.tabs.count(),1);self.assertEqual(self.notes.active_key,self.first)
        self.assertEqual(self.notes.text_edit.toPlainText(),'Не потерять несохранённое')

    def test_delete_button_requests_confirmation_without_deleting(self):
        before=self.rows();self.notes.delete_button.click();self.app.processEvents()
        self.assertEqual(self.notes.pending_delete,self.first);self.assertTrue(self.notes.confirm.isVisible())
        self.assertEqual(self.rows(),before);self.notes.cancel_delete();self.assertEqual(self.rows(),before)

    def test_confirmed_delete_and_undo(self):
        self.notes.ask_delete();self.assertTrue(self.notes.delete_confirmed())
        self.assertNotIn(self.first,[key for key,_,_ in self.rows()])
        self.assertEqual(self.notes.tabs.count(),0)
        self.assertTrue(self.controller.handle_undo())
        self.assertIn(self.first,[key for key,_,_ in self.rows()])
        self.assertEqual(self.notes.notes_list.count(),2)

    def test_failed_delete_preserves_open_tab_and_record(self):
        self.notes.ask_delete()
        with patch.object(self.db,'delete_note',side_effect=OSError('disk full')):
            self.assertFalse(self.notes.delete_confirmed())
        self.assertEqual(self.notes.tabs.count(),1);self.assertEqual(self.notes.active_key,self.first)
        self.assertIn(self.first,[key for key,_,_ in self.rows()])

    def test_context_menu_deletes_clicked_note_only_after_confirmation(self):
        self.notes._refresh_list();item=self.notes.notes_list.item(1)
        position=self.notes.notes_list.visualItemRect(item).center()
        def choose_delete(menu,*args):return next(a for a in menu.actions() if a.text()=='Удалить…')
        with patch('unified_v4.personal_notes_integration.QMenu.exec',choose_delete):
            self.notes._notes_context_menu(position)
        self.assertEqual(self.notes.pending_delete,self.second)
        self.assertEqual(len(self.rows()),2)
        self.assertTrue(self.notes.delete_confirmed())
        self.assertEqual([key for key,_,_ in self.rows()],[self.first])

    def test_refresh_does_not_reopen_closed_tabs(self):
        self.notes._on_tab_close(0)
        self.controller.handle_add_note('Добавленная снаружи','Текст')
        self.assertEqual(self.notes.tabs.count(),0);self.assertIsNone(self.notes.active_key)

    def test_work_ui_translation_never_rewrites_user_note_contents(self):
        # The mode helper is used only for metadata, not the user's editor text.
        with patch('unified_v4.profile_mode.working',return_value=True):
            self.notes._open_note(self.first);self.notes.flush_pending()
            self.assertNotIn('TEST MODE',self.notes.demo_status.text())
            self.assertIn('TEST MODE',self.notes.title_edit.text())
            self.assertIn('TEST MODE',self.notes.text_edit.toPlainText())
        self.assertIn('TEST MODE',self.rows()[0][2])
