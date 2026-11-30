"""Offline release/download/handoff contracts; never run a real installer."""
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import Mock,patch
import zipfile
from unified_v4 import update_core as core
from unified_v4 import update_handoff as helper

def release(version='4.1.0',source=True,digest=None):
    name='TaskTimer_4.1.0_Source_Update.zip' if source else 'TaskTimer_4.1.0_Setup.exe'
    return {'tag_name':'v'+version,'html_url':core.REPO+'/releases/tag/v'+version,
            'assets':[{'name':name,'state':'uploaded','size':3,'digest':digest or 'sha256:'+hashlib.sha256(b'abc').hexdigest(),
                       'browser_download_url':core.REPO+'/releases/download/v'+version+'/'+name}]}

class ReleaseContracts(unittest.TestCase):
    def test_stable_filters_drafts_beta_and_downgrades(self):
        for v in ('3.9','4.0','4.1.0rc1'):
            self.assertFalse(core.select_release([release(v)],False).get('url'))
        r=release();r['draft']=True
        self.assertFalse(core.select_release([r],True).get('url'))
        r=release();r['prerelease']=True
        self.assertFalse(core.select_release([r],False).get('url'))
    def test_beta_and_real_installed_version(self):
        self.assertTrue(core.select_release([release('4.1.0rc1')],True)['asset'])
        self.assertFalse(core.select_release([release()],True,'4.2').get('url'))
    def test_picks_highest_not_first(self):
        self.assertEqual(core.select_release([release('4.1'),release('4.3'),release('4.2')],False)['version'],'4.3')
    def test_source_and_installer_are_distinct(self):
        self.assertIsNone(core.select_release([release(source=False)],False)['asset'])
        self.assertTrue(core.select_release([release(source=False)],False,source=False)['asset'])
    def test_missing_digest_wrong_host_wrong_tag_and_unverified_never_install(self):
        for change in ({'digest':None},{'download_url':'https://evil.example/x'},{'size':True},{'state':'new'}):
            r=release();a=r['assets'][0]
            for key,value in change.items():a['browser_download_url' if key=='download_url' else key]=value
            self.assertIsNone(core.select_release([r],False)['asset'])
        r=release();r['html_url']='https://github.com.evil/mrTomny/TaskTimer/releases/tag/v4.1'
        self.assertFalse(core.select_release([r],False).get('url'))
    def test_api_errors_and_size_bound(self):
        response=Mock();response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        response.read.return_value=b'{}'
        with patch.object(core.urllib.request,'urlopen',return_value=response):
            with self.assertRaises(ValueError):core.fetch_release(False,'4.0',True,Mock())

class Downloads(unittest.TestCase):
    def response(self,data):
        response=io.BytesIO(data);response.geturl=lambda:'https://release-assets.githubusercontent.com/x';return response
    def test_validated_bytes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(core.urllib.request,'urlopen',return_value=self.response(b'abc')):
            asset=core.select_release([release()],False)['asset']
            self.assertEqual(core.download(asset,tmp,Mock()).read_bytes(),b'abc')
    def test_corrupt_truncated_oversize_and_cancel_remove_partial(self):
        for data in (b'abd',b'ab',b'abcd'):
            with tempfile.TemporaryDirectory() as tmp,patch.object(core.urllib.request,'urlopen',return_value=self.response(data)):
                with self.assertRaises(ValueError):core.download(core.select_release([release()],False)['asset'],tmp,Mock())
                self.assertEqual(list(Path(tmp).iterdir()),[])
        worker=Mock();worker.check_cancel.side_effect=RuntimeError('cancelled')
        with tempfile.TemporaryDirectory() as tmp,patch.object(core.urllib.request,'urlopen',return_value=self.response(b'abc')):
            with self.assertRaises(RuntimeError):core.download(core.select_release([release()],False)['asset'],tmp,worker)
            self.assertEqual(list(Path(tmp).iterdir()),[])
    def test_archive_paths_and_duplicates(self):
        for names in (['../escape'],['P/../escape'],['C:/bad'],['P\\bad'],['A/manifest.json','B/x'],['P/X','P/x'],['P/CON.txt']):
            with tempfile.TemporaryDirectory() as tmp:
                archive=Path(tmp)/'a.zip'
                with zipfile.ZipFile(archive,'w') as z:
                    for name in names:z.writestr(name,'{}')
                with self.assertRaises(ValueError):core.extract_patch(archive,Path(tmp)/'out')
    def test_valid_single_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/'a.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('Patch/manifest.json','{}')
            self.assertEqual(core.extract_patch(archive,Path(tmp)/'out').name,'Patch')

class HandoffContracts(unittest.TestCase):
    def test_real_source_install_and_rollback_on_failed_checks(self):
        root_path=Path(__file__).resolve().parents[2]
        engine=core.load_engine(root_path/'tools/patch_tool.py')
        for fail in (False,True):
            with tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);root=base/'TaskTimer-4-DEV';root.mkdir();package=base/'patch';(package/'files').mkdir(parents=True)
                (root/'feature.py').write_bytes(b'old');(package/'files/feature.py').write_bytes(b'new')
                (package/'manifest.json').write_text(json.dumps({'package':'TaskTimer 4.0 - Synthetic Update','files':[{'path':'feature.py','before_sha256':hashlib.sha256(b'old').hexdigest(),'sha256':hashlib.sha256(b'new').hexdigest()}]}))
                with patch.object(helper.importlib.util,'spec_from_file_location'),patch.object(helper.importlib.util,'module_from_spec',return_value=engine),patch.object(engine.Patch,'test',side_effect=RuntimeError('checks failed') if fail else None),patch.object(engine.Patch,'launch'),patch.object(helper.subprocess,'Popen'),patch.dict('os.environ',{'APPDATA':tmp}):
                    plan={'engine':'x','package':str(package),'root':str(root),'restart':['old']}
                    if fail:
                        with self.assertRaises(RuntimeError):helper.run_source(plan)
                    else:helper.run_source(plan)
                self.assertEqual((root/'feature.py').read_bytes(),b'old' if fail else b'new')
    def test_source_success_tests_before_restart(self):
        engine=Mock();instance=engine.Patch.return_value;instance.install.return_value=SimpleNamespace(name='journal')
        spec=Mock()
        plan={'engine':'x','package':'p','root':'r','restart':['pythonw','entry.py']}
        with patch.object(helper.importlib.util,'spec_from_file_location',return_value=spec),patch.object(helper.importlib.util,'module_from_spec',return_value=engine):
            helper.run_source(plan)
        self.assertEqual(instance.method_calls,[unittest.mock.call.install(),unittest.mock.call.test('journal'),unittest.mock.call.launch('journal')])
    def test_failed_tests_roll_back_then_restart_old(self):
        engine=Mock();instance=engine.Patch.return_value;instance.install.return_value=SimpleNamespace(name='journal');instance.test.side_effect=RuntimeError('failed')
        with patch.object(helper.importlib.util,'spec_from_file_location'),patch.object(helper.importlib.util,'module_from_spec',return_value=engine),patch.object(helper.subprocess,'Popen') as start:
            with self.assertRaises(RuntimeError):helper.run_source({'engine':'x','package':'p','root':'r','restart':['old']})
        instance.rollback.assert_called_once_with('journal');start.assert_called_once_with(['old'],cwd='r')

class SchedulerContracts(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        scope=patch('unified_v4.backup_live_access._profile_for_host',return_value=Path(folder.name))
        scope.start();self.addCleanup(scope.stop)
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])
    def host(self,test=False):
        from PyQt6.QtWidgets import QWidget
        host=QWidget();host.is_test_mode=test;return host
    def test_one_service_timer_and_test_guard(self):
        from unified_v4.auto_updates import updates
        host=self.host(True);s=updates(host)
        self.assertIs(updates(host),s)
        with patch('unified_v4.auto_updates.QTimer.singleShot') as schedule:
            s.start();schedule.assert_not_called()
        self.assertFalse(s.timer.isActive());self.assertEqual(s.timer.interval(),7200000)
    def test_startup_and_duplicate_check_guard(self):
        from unified_v4.auto_updates import updates
        host=self.host();s=updates(host)
        with patch.dict('os.environ',{'TASKTIMER_DISABLE_AUTO_UPDATE':'0'}),patch('unified_v4.auto_updates.QTimer.singleShot') as schedule:
            s.start();self.assertTrue(s.timer.isActive());self.assertEqual(schedule.call_args.args[0],5000)
        s.timer.stop();s.jobs.workers['updates']=Mock()
        self.assertFalse(s.check(True));s.jobs.workers.clear()
    def test_declining_confirmation_does_not_download(self):
        from unified_v4.auto_updates import updates,QMessageBox
        host=self.host();s=updates(host);s.release=core.select_release([release()],False)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No),patch.object(s.jobs,'start') as start:
            s.offer();start.assert_not_called()
    def test_background_check_channel_and_response_without_network(self):
        from unified_v4.auto_updates import updates
        from PyQt6.QtTest import QTest
        host=self.host();s=updates(host)
        with patch('unified_v4.auto_updates.read_test_settings',return_value={'beta_channel':True}),patch.object(core,'current_version',return_value='4.0'),patch.object(core,'fetch_release',return_value=core.select_release([release()],False)) as fetch:
            self.assertTrue(s.check())
            for _ in range(100):
                self.app.processEvents()
                if not s.jobs.workers:break
                QTest.qWait(5)
            self.assertFalse(s.jobs.workers);self.assertEqual(s.release['version'],'4.1.0')
            self.assertEqual(fetch.call_args.args[:3],(True,'4.0',True))

@unittest.skipUnless(sys.platform=='win32','Windows helper contract')
class InstallerHelperContracts(unittest.TestCase):
    def test_installer_success_failure_and_hash_mismatch_without_executing_any_exe(self):
        script=Path(__file__).resolve().parents[1]/'update_installer.ps1'
        quote=lambda value:"'"+str(value).replace("'","''")+"'"
        for exitcode,valid in ((0,True),(7,True),(0,False)):
            with self.subTest(exitcode=exitcode,valid=valid),tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp);app=folder/'Приложение с пробелами';app.mkdir()
                executable=app/'TaskTimer4DEV.exe';executable.write_bytes(b'not executable')
                installer=folder/'setup.exe';installer.write_bytes(b'not executable')
                log=folder/'calls.jsonl';plan=folder/'plan.json'
                plan.write_text(json.dumps({'pid':123,'root':str(app),'installer':str(installer),'executable':str(executable),'sha256':hashlib.sha256(installer.read_bytes()).hexdigest() if valid else '0'*64}),encoding='utf-8')
                bootstrap=folder/'test.ps1'
                bootstrap.write_text('''function Get-Process {param($Id,$ErrorAction) return $null}
function Start-Process {
param($FilePath,$ArgumentList,$WindowStyle,$WorkingDirectory,[switch]$PassThru,[switch]$Wait)
@{file=$FilePath;args=$ArgumentList;style=$WindowStyle;wait=[bool]$Wait} | ConvertTo-Json -Compress | Add-Content -LiteralPath LOGPATH -Encoding UTF8
if($Wait){return [pscustomobject]@{ExitCode=EXITCODE}}
}
& SCRIPT -Plan PLAN
exit $LASTEXITCODE
'''.replace('LOGPATH',quote(log)).replace('EXITCODE',str(exitcode)).replace('SCRIPT',quote(script)).replace('PLAN',quote(plan)),encoding='utf-8-sig')
                run=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(bootstrap)],capture_output=True,text=True,timeout=20)
                receipt=json.loads((folder/'result.json').read_text('utf-8-sig'))
                self.assertEqual(receipt['ok'],valid and exitcode==0,receipt)
                calls=[json.loads(line) for line in log.read_text('utf-8-sig').splitlines()]
                installs=[call for call in calls if call['wait']]
                self.assertEqual(len(installs),int(valid))
                if installs:
                    self.assertIn('/NORESTART',installs[0]['args']);self.assertIn('/NOCLOSEAPPLICATIONS',installs[0]['args'])
                    self.assertTrue(any(arg.startswith('/DIR=') and str(app) in arg for arg in installs[0]['args']))
                self.assertTrue(all(call['style']=='Hidden' for call in calls))

if __name__=='__main__':unittest.main()
