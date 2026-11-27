import json,os,sys,tempfile,time,unittest,logging
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS


class WorkCloud(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from mini_players_v4.tests._qt_app_session import ensure_qt_test_application
        cls.app=ensure_qt_test_application()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.close_logs)
        env=patch.dict(os.environ,{'APPDATA':self.tmp.name});env.start();self.addCleanup(env.stop)
        argv=patch.object(sys,'argv',['checks']);argv.start();self.addCleanup(argv.stop)
        from unified_v4.profile_mode import launch_session
        self.context=launch_session();spec=self.context.__enter__();self.addCleanup(lambda:self.context.__exit__(None,None,None))
        spec.directory.mkdir(exist_ok=True)
        from PyQt6.QtWidgets import QWidget
        from tabs.database import DatabaseManager
        from tabs.services import SettingsService
        self.host=QWidget();self.host.is_test_mode=False;self.host.app_dir=str(spec.directory)
        self.host.db_file=str(spec.directory/'tasks.db');self.host.settings_file=str(spec.directory/'settings.json')
        self.host.settings_service=SettingsService(self.host.settings_file);self.host.workspaces=[]
        self.host.settings_service.save({'tasktimer_cloud_provider':'yandex','v4_cloud_backup_on_exit':False})
        self.db=DatabaseManager(self.host.db_file,test_profile=spec.directory)
        self.addCleanup(self.host.deleteLater)
    @staticmethod
    def close_logs():
        for handler in list(logging.getLogger('TaskTimer').handlers):handler.close();logging.getLogger('TaskTimer').removeHandler(handler)
    def test_existing_reference_identity_is_loaded_without_network_or_rewrite(self):
        from tabs.cloud_state import CloudStateManager
        from unified_v4.work_cloud import load_session
        state=CloudStateManager(self.host.app_dir,provider='yandex')
        state.save('sync','device','desktop','TaskTimer PC','fixture-device-token')
        path=Path(state.state_file);before=path.read_bytes()
        with patch('requests.post',side_effect=AssertionError('No implicit network')):
            session=load_session(self.host,'yandex')
        self.assertEqual(session.config.environment,'work');self.assertEqual(session.config.device_token,'fixture-device-token')
        self.assertEqual(path.read_bytes(),before)
    def test_new_account_retains_work_config_and_dpapi(self):
        from unified_v4.work_cloud import WorkCloudConfig,defaults
        from unified_v4.cloud_account import connect_account,save_account,load_account
        endpoint,bucket=defaults('yandex');config=WorkCloudConfig('yandex',endpoint,'PC','unbound-token',bucket_name=bucket)
        class Client:
            def create_pairing(self,name):return {'sync_id':'s','device_id':'d','device_token':'fixture-device-token','pairing_code':'123456'}
            def join_pairing(self,code,name):return self.create_pairing(name)
            def restore_recovery(self,code,device_name):return self.create_pairing(device_name)
            def status(self):raise OSError('Status may be unavailable after a successful pairing')
        for operation in ('create','join','recover'):
            session,code=connect_account(self.host,config,operation,'123456',factory=lambda *a:Client())
            self.assertEqual(session.config.environment,'work');save_account(self.host,session.config)
            self.assertEqual(load_account(self.host),session.config)
        self.assertNotIn(b'fixture-device-token',(Path(self.host.app_dir)/'v4-cloud-account-yandex.dpapi').read_bytes())
    def test_all_reference_buttons_and_auto_setting_are_present(self):
        from unified_v4.work_cloud_ui import WorkCloudActionsV4
        widget=WorkCloudActionsV4(self.host)
        try:
            self.assertEqual({key for _,key in widget.buttons},{'create','join','recover','recovery','upload','restore','status'})
            widget.auto.setChecked(True)
            self.assertTrue(json.loads(Path(self.host.settings_file).read_text())['v4_cloud_backup_on_exit'])
        finally:widget.deleteLater();self.app.processEvents()

    def test_bound_provider_disables_only_pairing_and_switching_rechecks_provider(self):
        from unified_v4.work_cloud import sessions
        from unified_v4.work_cloud_ui import WorkCloudActionsV4
        sessions(self.host)['yandex']=NS(config=NS(account_label='PC'))
        sessions(self.host)['supabase']=None
        widget=WorkCloudActionsV4(self.host)
        try:
            buttons={key:button for button,key in widget.buttons}
            for key in ('create','join'):self.assertFalse(buttons[key].isEnabled())
            for key in ('upload','restore','status','recovery','recover'):self.assertTrue(buttons[key].isEnabled())
            widget.provider.setCurrentIndex(widget.provider.findData('supabase'))
            self.assertTrue(buttons['create'].isEnabled());self.assertTrue(buttons['join'].isEnabled())
            self.assertFalse(buttons['upload'].isEnabled())
            widget.provider.setCurrentIndex(widget.provider.findData('yandex'))
            self.assertFalse(buttons['create'].isEnabled());self.assertFalse(buttons['join'].isEnabled())
        finally:widget.deleteLater();self.app.processEvents()

    def test_pairing_handler_cannot_replace_existing_binding_even_when_called_directly(self):
        from unified_v4.work_cloud import sessions
        from unified_v4.work_cloud_ui import WorkCloudActionsV4
        binding=NS(config=NS(account_label='PC'));sessions(self.host)['yandex']=binding
        widget=WorkCloudActionsV4(self.host)
        try:
            with patch('unified_v4.work_cloud_ui.QInputDialog.getText') as prompt,patch('unified_v4.work_cloud_ui.QMessageBox.question') as confirm,patch.object(widget.jobs,'start') as start:
                for key in ('create','join'):widget.act(key)
                prompt.assert_not_called();confirm.assert_not_called();start.assert_not_called()
            self.assertIs(sessions(self.host)['yandex'],binding)
        finally:widget.deleteLater();self.app.processEvents()

    def test_unreadable_binding_blocks_pairing_without_offering_to_overwrite_it(self):
        from unified_v4.work_cloud_ui import WorkCloudActionsV4
        with patch('unified_v4.work_cloud_ui.get_session',side_effect=OSError('cannot read identity')):
            widget=WorkCloudActionsV4(self.host)
            try:
                buttons={key:button for button,key in widget.buttons}
                self.assertFalse(buttons['create'].isEnabled());self.assertFalse(buttons['join'].isEnabled())
                self.assertTrue(buttons['recover'].isEnabled())
                with patch.object(widget.jobs,'start') as start:
                    widget.act('create');widget.act('join');start.assert_not_called()
            finally:widget.deleteLater();self.app.processEvents()

    def test_pairing_worker_rechecks_binding_after_confirmation(self):
        from unified_v4.work_cloud import sessions
        from unified_v4.work_cloud_ui import WorkCloudActionsV4,QMessageBox
        sessions(self.host)['yandex']=None;widget=WorkCloudActionsV4(self.host)
        try:
            with patch('unified_v4.work_cloud_ui.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),patch.object(widget.jobs,'start',return_value=True) as start:
                widget.act('create')
            operation=start.call_args.args[1]
            sessions(self.host)['yandex']=NS(config=NS(account_label='new binding'))
            with patch('unified_v4.work_cloud_ui.connect_account') as connect:
                with self.assertRaisesRegex(ValueError,'уже есть привязка'):operation(NS(check_cancel=lambda:None))
                connect.assert_not_called()
        finally:widget.deleteLater();self.app.processEvents()

    def test_busy_operation_blocks_direct_pairing_before_prompts(self):
        from unified_v4.work_cloud_ui import WorkCloudActionsV4
        widget=WorkCloudActionsV4(self.host)
        try:
            widget.jobs.workers['backup']=object();widget.refresh()
            self.assertTrue(all(not button.isEnabled() for button,_ in widget.buttons))
            with patch('unified_v4.work_cloud_ui.QInputDialog.getText') as prompt,patch.object(widget.jobs,'start') as start:
                widget.act('join');prompt.assert_not_called();start.assert_not_called()
        finally:widget.jobs.workers.clear();widget.deleteLater();self.app.processEvents()
    def test_exit_upload_success_closes_and_failure_keeps_window(self):
        from unified_v4.work_cloud import begin_exit_backup,sessions
        from unified_v4.settings_live_access import save_test_setting
        from unified_v4.settings_jobs import settings_jobs
        from PyQt6.QtGui import QCloseEvent
        from PyQt6.QtTest import QTest
        save_test_setting(self.host,'v4_cloud_backup_on_exit',True)
        calls=[];self.host.save_settings=lambda:None;self.host.close=lambda:calls.append('close')
        class Session:
            def connect(self,approved=False):calls.append('status')
            def upload(self,approved=False):calls.append('upload');return {'backup_id':'fixture'}
        sessions(self.host)['yandex']=Session()
        hub=settings_jobs(self.host)
        def wait():
            end=time.monotonic()+3
            while hub.workers and time.monotonic()<end:QTest.qWait(10)
            self.assertFalse(hub.workers)
        self.assertTrue(begin_exit_backup(self.host,QCloseEvent()));wait();self.assertEqual(calls,['status','upload','close'])
        self.host._v4_cloud_exit_done=False
        def failed(approved=False):raise OSError('fixture network error')
        sessions(self.host)['yandex'].upload=failed
        with patch('unified_v4.system_messages_integration.show_v4_warning',side_effect=lambda *a:calls.append('warning')):
            self.assertTrue(begin_exit_backup(self.host,QCloseEvent()));wait()
        self.assertEqual(calls.count('close'),1);self.assertIn('warning',calls)
    def test_test_host_cannot_use_work_account(self):
        from unified_v4.work_cloud import WorkCloudConfig,defaults
        from unified_v4.cloud_backup import TestCloudSession
        endpoint,bucket=defaults('yandex');config=WorkCloudConfig('yandex',endpoint,'PC','fixture-token',bucket_name=bucket)
        self.host.is_test_mode=True
        with self.assertRaises(RuntimeError):TestCloudSession(self.host,config)
    def test_both_providers_keep_separate_tokens_and_reference_yandex_endpoint_is_allowed(self):
        from unified_v4.work_cloud import WorkCloudConfig,defaults
        from unified_v4.cloud_account import save_account,load_account
        from unified_v4.cloud_backup import existing_client
        for provider in ('yandex','supabase'):
            endpoint,bucket=defaults(provider)
            config=WorkCloudConfig(provider,endpoint,'PC','fixture-token-'+provider,bucket_name=bucket)
            save_account(self.host,config)
            self.assertEqual(load_account(self.host,provider),config)
            with patch('requests.post',side_effect=AssertionError('No implicit network')):
                client=existing_client(config,self.host.db_file,self.host.settings_file)
            self.assertEqual(client.device_token,config.device_token)
        self.assertEqual(load_account(self.host,'yandex').provider,'yandex')
