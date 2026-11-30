import json,os,sys,tempfile,unittest,hashlib
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch


class WorkingSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app=ensure_qt_test_application()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.close_logs)
        self.env=patch.dict(os.environ,{'APPDATA':self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
        self.argv=patch.object(sys,'argv',['checks','--test']);self.argv.start();self.addCleanup(self.argv.stop)
        from PyQt6.QtWidgets import QWidget
        from tabs.database import DatabaseManager
        from tabs.services import SettingsService
        profile=Path(self.tmp.name)/'TaskTimer_TestSandbox';profile.mkdir(exist_ok=True);(profile/'screenshots').mkdir()
        self.host=QWidget();self.host.is_test_mode=True;self.host.app_dir=str(profile);self.host.db_file=str(profile/'tasks_test.db')
        self.host.settings_file=str(profile/'settings_test.json');self.host.test_screenshots_dir=str(profile/'screenshots');self.host.workspaces=[]
        self.host.settings_service=SettingsService(self.host.settings_file)
        Path(self.host.settings_file).write_text(json.dumps({'tz_offset':4,'volume_level':50,'unknown':{'retained':True}}))
        self.db=DatabaseManager(self.host.db_file)
        from unified_v4.settings_live_integration import SettingsLiveV4
        self.page=SettingsLiveV4(self.host)
        self.page.show();self.app.processEvents()
    def tearDown(self):
        self.page.close();self.host.close();self.page.deleteLater();self.host.deleteLater();self.app.processEvents()
        self.close_logs()
    @staticmethod
    def close_logs():
        import logging
        for h in list(logging.getLogger('TaskTimer').handlers):h.close();logging.getLogger('TaskTimer').removeHandler(h)
    def test_categories_actions_search_and_persistence(self):
        from PyQt6.QtWidgets import QPushButton,QLabel
        for key in ('tasks','notifications','data','integrations','about'):
            self.page._select_category(key);self.app.processEvents()
            self.assertTrue(self.page.context.isHidden())
        self.page._select_category('integrations')
        texts=[x.text() for x in self.page.findChildren(QPushButton)]
        self.assertIn('Проверить файл',texts)
        self.assertNotIn('Подключить / настроить',texts);self.assertNotIn('Код восстановления',texts)
        self.assertNotIn('Скачать модель',texts)
        self.page._set_value('backup_interval_hours',6);self.page._set_value('v4_auto_backup',False);self.app.processEvents()
        values=json.loads(Path(self.host.settings_file).read_text())
        self.assertEqual(values['backup_interval_hours'],6);self.assertIs(values['v4_auto_backup'],False)
        self.assertEqual(values['unknown'],{'retained':True})
        self.page.search.setText('скриншоты');self.assertEqual(self.page.category,'data')
        self.page.search.setText('nothing_matches_000');self.app.processEvents()
        self.assertTrue(all(b.isHidden() for b in self.page._category_buttons.values()))
        self.assertTrue(any(x.text()=='Настройки не найдены' for x in self.page.findChildren(QLabel)))
        self.page.search.clear();self.assertTrue(all(not b.isHidden() for b in self.page._category_buttons.values()))
    def test_settings_categories_actions_and_search_follow_their_purpose(self):
        from unified_v4.settings_live_integration import LiveChoiceRow,project_setting_rows
        from unified_v4.cloud_backup_ui import CloudBackupActionsV4
        from unified_v4.backup_live_integration import BackupActionsV4
        from unified_v4.model_setup_ui import ModelSetupV4
        self.assertEqual(tuple(self.page._category_buttons),('tasks','notifications','data','integrations','about'))
        self.assertEqual(self.page.category,'tasks')
        rows=project_setting_rows({})
        self.assertEqual([r.key for r in rows['tasks']].count('v4_mini_player_kind'),1)
        self.assertNotIn('appearance',rows)
        self.page._select_category('tasks')
        mini=next(r for r in self.page.findChildren(LiveChoiceRow) if r.selector.accessibleName()=='Мини-плеер')
        mini.selector.setCurrentIndex(mini.selector.findData('athena'));self.app.processEvents()
        self.assertEqual(json.loads(Path(self.host.settings_file).read_text())['v4_mini_player_kind'],'athena')
        self.page._select_category('data')
        self.assertEqual(len(self.page.findChildren(CloudBackupActionsV4)),1)
        self.assertEqual(len(self.page.findChildren(BackupActionsV4)),1)
        self.assertFalse(self.page.findChildren(ModelSetupV4))
        self.page._select_category('integrations')
        self.assertEqual(self.page.hero_title.text(),'Хрона')
        self.assertEqual(len(self.page.findChildren(ModelSetupV4)),1)
        self.assertFalse(self.page.findChildren(CloudBackupActionsV4))
        for query,key in (('supabase','data'),('облако','data'),('мини-плеер','tasks'),('модель','integrations')):
            self.page.search.setText(query);self.app.processEvents()
            self.assertEqual(self.page.category,key)
            self.assertEqual([k for k,b in self.page._category_buttons.items() if not b.isHidden()],[key])
        self.page.search.clear();self.app.processEvents()
        self.assertTrue(all(not b.isHidden() for b in self.page._category_buttons.values()))

    def test_explicit_folder_survives_core_validation(self):
        from unified_v4.settings_live_access import save_test_setting
        from tabs.screenshot_paths import validate_screenshot_folder
        folder=Path(self.tmp.name)/'Screenshots selected';folder.mkdir()
        save_test_setting(self.host,'screenshots_dir',str(folder))
        self.assertEqual(validate_screenshot_folder(str(folder),self.host.app_dir),str(folder.resolve()))
        working=Path(self.tmp.name)/'TaskTimer';working.mkdir()
        with self.assertRaises(ValueError):validate_screenshot_folder(str(working),self.host.app_dir)

    def test_data_rows_do_not_overlap_at_supported_sizes_or_long_status(self):
        from PyQt6.QtTest import QTest
        from unified_v4.settings_jobs import settings_jobs
        jobs=settings_jobs(self.host)
        jobs.status['backup']='Проверенная копия создана. '+('Подробное состояние операции. '*25)
        for width,height in ((920,640),(1100,720),(1672,941)):
            self.page.resize(width,height);self.page._select_category('data');QTest.qWait(30)
            widgets=[self.page.scroll_col.itemAt(i).widget() for i in range(self.page.scroll_col.count())]
            widgets=[w for w in widgets if w and not w.isHidden()]
            for previous,current in zip(widgets,widgets[1:]):
                self.assertLess(previous.geometry().bottom(),current.geometry().top(),(width,type(previous).__name__,type(current).__name__))
            sheet=widgets[0]
            for index in range(sheet.layout().count()):
                item=sheet.layout().itemAt(index).widget()
                if item:self.assertLessEqual(item.geometry().bottom(),sheet.height())
    def test_automatic_retention_only_removes_owned_backups(self):
        from unified_v4.automatic_backup import automatic_snapshot,backup_index
        from unified_v4.backup_live_access import create_test_backup,list_test_backups
        manual=create_test_backup(self.host)
        for i in range(5):automatic_snapshot(self.host,3,clock=lambda:100+i)
        index=backup_index(self.host)
        self.assertEqual(len(index['names']),3)
        self.assertIn(manual,list_test_backups(self.host))
        self.assertEqual(len(list_test_backups(self.host)),1)
        from unified_v4.full_backup import list_backups
        self.assertEqual(len(list_backups(self.host)),3)
    def test_account_protocol_and_windows_encryption(self):
        from unified_v4.cloud_account import connect_account,save_account,load_account
        from unified_v4.cloud_backup import TestCloudConfig
        cfg=TestCloudConfig('supabase','https://test.example','TEST','original-test-token')
        calls=[]
        class Client:
            def create_pairing(self,name):calls.append('create');return {'sync_id':'sync','device_id':'device','device_token':'new-test-token','pairing_code':'123456'}
            def join_pairing(self,code,name):calls.append('join');return self.create_pairing(name)
            def restore_recovery(self,code,device_name):calls.append('recover');return self.create_pairing(device_name)
            def status(self):return {'device_id':'device','device_type':'desktop','has_backup':False}
        for operation in ('connect','create','join','recover'):
            session,code=connect_account(self.host,cfg,operation,'123456',factory=lambda *a:Client())
            self.assertIsNotNone(session.identity)
        self.assertIn('join',calls);self.assertIn('recover',calls)
        if sys.platform=='win32':
            save_account(self.host,cfg)
            raw=(Path(self.host.app_dir)/'v4-cloud-account.dpapi').read_bytes()
            self.assertNotIn(b'original-test-token',raw)
            self.assertEqual(load_account(self.host),cfg)
    def test_model_integrity_and_release_channels(self):
        from unified_v4.model_setup_ui import verify_model
        from unified_v4.release_settings_ui import select_release
        f=Path(self.tmp.name)/'fixture.gguf';f.write_bytes(b'synthetic model')
        worker=NS(check_cancel=lambda:None)
        self.assertIn('проверена',verify_model(f,hashlib.sha256(f.read_bytes()).hexdigest(),worker))
        with self.assertRaises(ValueError):verify_model(f,'0'*64,worker)
        releases=[{'tag_name':'v3.9','html_url':'https://github.com/mrTomny/TaskTimer/releases/tag/v3.9'},
                  {'tag_name':'v4.1b1','prerelease':True,'html_url':'https://github.com/mrTomny/TaskTimer/releases/tag/v4.1b1'}]
        self.assertFalse(select_release(releases,False)['url']);self.assertTrue(select_release(releases,True)['url'])
        self.assertFalse(select_release([{'tag_name':'v4.9','html_url':'https://evil.example'}],True)['url'])

    def test_background_jobs_finish_on_gui_thread_and_cancel(self):
        import threading,time
        from PyQt6.QtTest import QTest
        from unified_v4.settings_jobs import settings_jobs
        hub=settings_jobs(self.host);main=threading.get_ident();callbacks=[]
        hub.changed.connect(lambda:callbacks.append(threading.get_ident()))
        self.assertTrue(hub.start('fixture',lambda worker:threading.get_ident()))
        deadline=time.monotonic()+3
        while hub.workers and time.monotonic()<deadline:QTest.qWait(10)
        self.assertFalse(hub.workers);self.assertNotEqual(hub.results['fixture'],main)
        self.assertTrue(all(x==main for x in callbacks))
        def cancel_work(worker):
            for _ in range(100):worker.check_cancel();time.sleep(.01)
        hub.start('cancel',cancel_work);hub.cancel('cancel');deadline=time.monotonic()+3
        while hub.workers and time.monotonic()<deadline:QTest.qWait(10)
        self.assertFalse(hub.workers);self.assertIn('отменена',hub.status['cancel'])

    def test_athena_offers_and_requires_confirmation_in_shared_dialogue(self):
        import time,threading
        from PyQt6.QtTest import QTest
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        from unified_v4.athena_model_setup import OFFER,CONFIRM,DECLINE,CANCEL
        from tabs.services import ModelDownloadService
        from AI.core.local_classifier import LlamaServerManager
        bridge=AthenaSharedConversation(self.host,NS(get_all=lambda:[]))
        started=threading.Event();release=threading.Event()
        def download(service,profile,progress_callback=None):
            started.set()
            while not release.wait(.01):progress_callback(1,10)
            path=Path(service.get_model_path(profile));path.write_bytes(b'fixture');return str(path)
        with patch.object(ModelDownloadService,'download_model',autospec=True,side_effect=download) as mock, patch('unified_v4.model_setup_ui.verify_model',return_value='fixture verified'):
            self.assertIn(OFFER,bridge.model_hint()[1]);self.assertEqual(mock.call_count,0)
            bridge.submit(CONFIRM);self.assertEqual(mock.call_count,0)
            bridge.submit(OFFER);bridge.submit(DECLINE);self.assertEqual(mock.call_count,0)
            bridge.submit(OFFER);bridge.submit(CONFIRM)
            self.assertTrue(started.wait(1));self.assertTrue(bridge.busy)
            self.assertIn(CANCEL,bridge.model_hint()[1]);bridge.cancel()
            deadline=time.monotonic()+3
            while bridge.busy and time.monotonic()<deadline:QTest.qWait(10)
            release.set();self.assertFalse(bridge.busy)
            self.assertEqual(mock.call_count,1)
            self.assertIn('отменена',bridge.store.read()[-1]['text'])
        # Server startup must never secretly download an absent file.
        with patch.object(ModelDownloadService,'download_model',side_effect=AssertionError('hidden download')):
            with self.assertRaises(FileNotFoundError):LlamaServerManager._get_model_path('full')
        bridge.shutdown()

    def test_confirmed_model_success_and_network_error_are_reported(self):
        import time
        from PyQt6.QtTest import QTest
        from unified_v4.athena_shared_conversation import AthenaSharedConversation
        from unified_v4.athena_model_setup import OFFER,CONFIRM
        from tabs.services import ModelDownloadService
        bridge=AthenaSharedConversation(self.host,NS(get_all=lambda:[]))
        def wait():
            deadline=time.monotonic()+3
            while bridge.busy and time.monotonic()<deadline:QTest.qWait(10)
            self.assertFalse(bridge.busy)
        with patch.object(ModelDownloadService,'download_model',side_effect=OSError('fixture network error')):
            bridge.submit(OFFER);bridge.submit(CONFIRM);wait()
            self.assertIn('не выполнена',bridge.store.read()[-1]['text'])
        def download(service,profile,progress_callback=None):
            path=Path(service.get_model_path(profile));path.write_bytes(b'fixture');return str(path)
        with patch.object(ModelDownloadService,'download_model',autospec=True,side_effect=download), patch('unified_v4.model_setup_ui.verify_model',return_value='verified'):
            bridge.submit(OFFER);bridge.submit(CONFIRM);wait()
            self.assertIn('загружена и проверена',bridge.store.read()[-1]['text'])
            self.assertEqual(bridge.model_hint()[1],[])
        bridge.shutdown()

    def test_full_snapshot_restore_preserves_journal_and_attachments(self):
        from unified_v4 import full_backup as full
        from tabs.models import Task
        from tabs.database import DatabaseManager
        from mini_players_v4.athena_chat_runtime import TestChatLog
        import sqlite3
        from contextlib import closing
        profile=Path(self.host.app_dir);external=Path(self.tmp.name)/'Вложения';external.mkdir()
        image=external/'скрин.png';image.write_bytes(b'synthetic image')
        settings=json.loads(Path(self.host.settings_file).read_text());settings['screenshots_dir']=str(external)
        Path(self.host.settings_file).write_text(json.dumps(settings,ensure_ascii=False),encoding='utf-8')
        task=Task(id='restore-one',task='before',notes='<img src="'+str(image)+'">')
        self.db.upsert_task(task);task.task='snapshot';self.db.upsert_task(task)
        TestChatLog(profile).write([{'role':'athena','text':'Переписка'}])
        name=full.create(self.host);meta=full.validate(full.folder(profile)/name)
        self.assertIn(str(image),meta['path_map']);self.assertNotIn('v4-cloud-account.dpapi',meta['files'])
        task.task='current';self.db.upsert_task(task);TestChatLog(profile).write([])
        full.stage(self.host,name);self.assertTrue(full.apply_pending())
        db=DatabaseManager(self.host.db_file)
        self.assertEqual(db.task_row(task.id)['task'],'snapshot')
        self.assertIn(str(profile/'screenshots'/'скрин.png'),db.task_row(task.id)['notes'])
        self.assertEqual(TestChatLog(profile).read()[0]['text'],'Переписка')
        # The journal row preimages must agree after path remapping, including escaped JSON.
        db.journal.undo();self.assertEqual(db.task_row(task.id)['task'],'before')
        self.assertTrue(any(p.name.startswith('FULL-SAFETY-') for p in full.folder(profile).iterdir()))

    def test_full_restore_rolls_back_after_write_failure_and_rejects_tampering(self):
        from unified_v4 import full_backup as full
        from tabs.models import Task
        self.db.upsert_task(Task(id='one',task='snapshot'))
        name=full.create(self.host);self.db.upsert_task(Task(id='one',task='current'))
        profile=Path(self.host.app_dir);unrelated=profile/'screenshots'/'unrelated.png';unrelated.write_bytes(b'keep')
        full.stage(self.host,name);original=full.replace_file;failed=[]
        def fail_once(source,target):
            if target.name=='settings_test.json' and not failed:failed.append(True);raise OSError('fixture disk failure')
            return original(source,target)
        with patch.object(full,'replace_file',side_effect=fail_once):
            with self.assertRaises(OSError):full.apply_pending()
        self.assertEqual(self.db.task_row('one')['task'],'current');self.assertEqual(unrelated.read_bytes(),b'keep')
        snapshot=full.folder(profile)/name
        (snapshot/'settings_test.json').write_text('{}')
        with self.assertRaises(ValueError):full.stage(self.host,name)
        self.assertFalse((profile/full.PENDING).exists())

    def test_full_restore_recovers_from_interrupted_rollback(self):
        from unified_v4 import full_backup as full
        from tabs.models import Task
        self.db.upsert_task(Task(id='one',task='snapshot'))
        name=full.create(self.host);self.db.upsert_task(Task(id='one',task='current'))
        full.stage(self.host,name);original=full.replace_file
        def reject_settings(source,target):
            if target.name=='settings_test.json':raise OSError('fixture disk unavailable')
            return original(source,target)
        with patch.object(full,'replace_file',side_effect=reject_settings):
            with self.assertRaises(OSError):full.apply_pending()
        pending=Path(self.host.app_dir)/full.PENDING
        self.assertTrue((pending/'applying.json').is_file())
        self.assertFalse(full.apply_pending())  # Restart completes rollback, not a second restore.
        self.assertEqual(self.db.task_row('one')['task'],'current')
        self.assertFalse(pending.exists())
