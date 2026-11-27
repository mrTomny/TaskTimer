"""WORK/TEST selection, frozen boundaries, recovery and real isolated launches."""
import hashlib,json,logging,os,subprocess,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]


class ProfileModes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.close_logs)
        env=patch.dict(os.environ,{'APPDATA':self.tmp.name});env.start();self.addCleanup(env.stop)
        argv=patch.object(sys,'argv',['run_tasktimer_v4.py']);argv.start();self.addCleanup(argv.stop)
    @staticmethod
    def close_logs():
        for handler in list(logging.getLogger('TaskTimer').handlers):handler.close();logging.getLogger('TaskTimer').removeHandler(handler)
    def host(self,spec):
        p=spec.directory;p.mkdir(exist_ok=True)
        return NS(is_test_mode=spec.test,app_dir=str(p),db_file=str(p/spec.database),settings_file=str(p/spec.settings),settings_service=NS(settings_file=str(p/spec.settings)))
    def test_normal_and_test_modes_are_distinct_and_flags_are_not_injected(self):
        from unified_v4.profile_mode import launch_session,check_host
        from unified_v4.settings_live_access import save_test_setting
        from tabs.utils import get_app_dir
        for test,name,db,settings in ((False,'TaskTimer','tasks.db','settings.json'),(True,'TaskTimer_TestSandbox','tasks_test.db','settings_test.json')):
            sys.argv=['run_tasktimer_v4.py']+(['--test'] if test else [])
            with launch_session() as spec:
                self.assertEqual((spec.directory.name,spec.database,spec.settings),(name,db,settings))
                host=self.host(spec);Path(host.settings_file).write_text('{}')
                self.assertEqual(Path(get_app_dir()),spec.directory)
                save_test_setting(host,'tz_offset',4)
                self.assertEqual(json.loads(Path(host.settings_file).read_text())['tz_offset'],4)
                host.db_file=str(spec.directory/('tasks_test.db' if not test else 'tasks.db'))
                with self.assertRaises(RuntimeError):check_host(host)
            self.assertEqual('--test' in sys.argv,test)
        self.assertTrue((Path(self.tmp.name)/'TaskTimer/settings.json').is_file())
        self.assertTrue((Path(self.tmp.name)/'TaskTimer_TestSandbox/settings_test.json').is_file())
    def test_boundary_is_shared_by_workers_and_rejects_late_appdata_changes(self):
        from unified_v4.profile_mode import launch_session,selected,check_host
        with launch_session() as spec:
            host=self.host(spec);values=[]
            thread=threading.Thread(target=lambda:values.append(selected().directory));thread.start();thread.join()
            self.assertEqual(values,[spec.directory])
            with patch.dict(os.environ,{'APPDATA':str(Path(self.tmp.name)/'different')}):
                with self.assertRaises(RuntimeError):check_host(host)
            with patch.object(sys,'argv',['run_tasktimer_v4.py','--test']):
                with self.assertRaises(RuntimeError):check_host(host)
    def test_work_baseline_full_backup_restore_and_undo(self):
        from unified_v4.profile_mode import launch_session
        from unified_v4.work_startup import ensure_first_work_backup
        from unified_v4 import full_backup as full
        from tabs.database import DatabaseManager
        from tabs.models import Task
        from mini_players_v4.athena_chat_runtime import TestChatLog
        with launch_session() as spec:
            host=self.host(spec);Path(host.settings_file).write_text(json.dumps({'tz_offset':4,'unknown':'keep'}))
            db=DatabaseManager(host.db_file,test_profile=spec.directory)
            db.upsert_task(Task(id='one',task='original'));first_bytes=Path(host.db_file).read_bytes()
            ensure_first_work_backup();marker=spec.directory/'v4-first-work-backup.json'
            baseline=json.loads(marker.read_text())['backup'];self.assertIn('FULL-WORK-',baseline)
            ensure_first_work_backup();self.assertEqual(len(full.list_backups(host)),1)
            self.assertEqual(Path(host.db_file).read_bytes(),first_bytes)
            log=TestChatLog(spec.directory);log.write([{'role':'athena','text':'Рабочая переписка'}])
            task=Task(id='one',task='snapshot');db.upsert_task(task)
            name=full.create(host);task.task='after';db.upsert_task(task)
            full.stage(host,name);self.assertTrue(full.apply_pending())
            self.assertFalse((spec.directory/'tasks_test.db').exists())
            self.assertEqual(db.task_row('one')['task'],'snapshot')
            db.journal.undo();self.assertEqual(db.task_row('one')['task'],'original')
            self.assertEqual(log.read()[0]['text'],'Рабочая переписка')
            from unified_v4.automatic_backup import automatic_snapshot,backup_index
            for _ in range(4):automatic_snapshot(host,3)
            self.assertEqual(len(backup_index(host)['names']),3)
            self.assertTrue((spec.directory/baseline).is_dir())
    def test_work_core_snapshot_restore_uses_work_filenames(self):
        from unified_v4.profile_mode import launch_session
        from unified_v4 import backup_live_access as backup
        from tabs.database import DatabaseManager
        from tabs.models import Task
        with launch_session() as spec:
            host=self.host(spec);Path(host.settings_file).write_text('{"tz_offset":4}')
            db=DatabaseManager(host.db_file,test_profile=spec.directory)
            db.upsert_task(Task(id='one',task='before'))
            name=backup.create_test_backup(host);self.assertTrue(name.startswith('V4-WORK-'))
            db.upsert_task(Task(id='one',task='after'))
            backup.stage_test_restore(host,name);self.assertTrue(backup.apply_pending_test_restore())
            self.assertEqual(db.task_row('one')['task'],'before')
            self.assertFalse((spec.directory/'tasks_test.db').exists())
            self.assertFalse((spec.directory/'settings_test.json').exists())
    def test_second_work_process_is_locked_while_test_profile_remains_independent(self):
        from unified_v4.profile_mode import launch_session
        from unified_v4.runtime import test_profile_lock
        script='from unified_v4.profile_mode import launch_session\nfrom unified_v4.runtime import test_profile_lock\nwith launch_session():\n with test_profile_lock(): print("acquired")'
        with launch_session(),test_profile_lock():
            work=subprocess.run([sys.executable,'-B','-c',script],cwd=ROOT,capture_output=True,text=True)
            self.assertNotEqual(work.returncode,0)
            test=subprocess.run([sys.executable,'-B','-c',script,'--test'],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(test.returncode,0,test.stderr)
    @unittest.skipUnless(sys.platform=='win32','Windows instance inventory')
    def test_native_profile_refuses_running_reference_and_allows_test_instance(self):
        from unified_v4.profile_mode import launch_session
        from unified_v4.work_startup import check_other_working_instance
        def native_folder(hwnd,folder,token,flags,buffer):buffer.value=self.tmp.name;return 0
        with launch_session(),patch('ctypes.windll.shell32.SHGetFolderPathW',side_effect=native_folder):
            row={'ProcessId':os.getpid()+1000,'Name':'TaskTimer.exe','CommandLine':'TaskTimer.exe'}
            with patch('subprocess.run',return_value=NS(returncode=0,stdout=json.dumps([row]))):
                with self.assertRaisesRegex(RuntimeError,'Закрой эталон'):check_other_working_instance()
            row['CommandLine']='TaskTimer.exe --test'
            with patch('subprocess.run',return_value=NS(returncode=0,stdout=json.dumps([row]))):check_other_working_instance()
    def test_launch_real_work_gui_only_in_temporary_appdata(self):
        result=subprocess.run([sys.executable,'-B',str(ROOT/'tools/gui_smoke.py'),'--work-profile','--quick'],cwd=ROOT,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True,timeout=35)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('"profile_mode": "WORK"',result.stdout)
        self.assertIn('"status": "PASS"',result.stdout)
    def test_work_profile_reopens_without_test_and_retains_saved_data(self):
        from tabs.database import DatabaseManager
        from tabs.models import Task
        profile=Path(self.tmp.name)/'TaskTimer';profile.mkdir(exist_ok=True)
        DatabaseManager(profile/'tasks.db').upsert_task(Task(id='persist',task='Retained'))
        (profile/'settings.json').write_text(json.dumps({'show_exit_warning':False,'tz_offset':4,'custom_key':'retained'}))
        test=Path(self.tmp.name)/'TaskTimer_TestSandbox';test.mkdir();(test/'sentinel').write_bytes(b'keep')
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
        for _ in range(2):
            result=subprocess.run([sys.executable,'-B',str(ROOT/'run_tasktimer_v4.py'),'--test','--smoke-test'],cwd=self.tmp.name,env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('Profile TEST:',result.stdout)
        self.assertEqual(json.loads((profile/'settings.json').read_text())['custom_key'],'retained')
        self.assertEqual(DatabaseManager(profile/'tasks.db').task_row('persist')['task'],'Retained')
        self.assertEqual((test/'sentinel').read_bytes(),b'keep')
        self.assertTrue((test/'tasks_test.db').is_file())
        self.assertTrue((test/'settings_test.json').is_file())
        self.assertFalse((test/'tasks.db').exists())
        self.assertFalse((test/'settings.json').exists())
