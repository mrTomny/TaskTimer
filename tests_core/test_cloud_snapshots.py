import base64
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from tabs.database import DatabaseManager
from tabs.models import Task
from unified_v4.cloud_backup import TestCloudConfig as Config, TestCloudSession as Session
from unified_v4.cloud_backup import TestCloudError as CloudError, verified_supabase_download
from unified_v4 import backup_live_access as backup


class Remote:
    def __init__(self):self.db=None;self.settings=None;self.head=None;self.calls=[]
    def factory(self,config,db,settings):
        remote=self
        class Client:
            expected_head=...
            def status(self):
                remote.calls.append('status')
                return {'device_id':'isolated-test-device','device_type':'desktop','has_backup':remote.head is not None,'backup_id':remote.head}
            def upload(self,base_backup_id=None):
                remote.calls.append('upload')
                if self.expected_head is not ... and self.expected_head!=remote.head:
                    raise CloudError('remote conflict')
                remote.db=Path(db).read_bytes();remote.settings=Path(settings).read_bytes()
                remote.head='snapshot-'+str(len(remote.calls))
                return {'backup_id':remote.head}
            def download(self,a,b):
                remote.calls.append('download')
                Path(a).write_bytes(remote.db);Path(b).write_bytes(remote.settings)
                return {'backup_id':remote.head}
        return Client()


class CloudSnapshots(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{'APPDATA':self.tmp.name});self.env.start();self.addCleanup(self.env.stop)
        argv=patch.object(sys,'argv',['tests','--test']);argv.start();self.addCleanup(argv.stop)
        self.profile=Path(self.tmp.name)/'TaskTimer_TestSandbox';self.profile.mkdir()
        self.file=self.profile/'tasks_test.db';self.settings=self.profile/'settings_test.json'
        self.db=DatabaseManager(self.file)
        self.db.upsert_task(Task(task='Synthetic cloud task',deadline=datetime(2026,11,13,19)))
        self.settings.write_text(json.dumps({'volume_level':45,'device_token':'PRIVATE_TEST_VALUE','future_private':'keep-local'}))
        self.host=NS(is_test_mode=True,app_dir=str(self.profile),db_file=str(self.file),settings_file=str(self.settings),settings_service=NS(settings_file=str(self.settings)))
        self.remote=Remote()
        self.config=Config('yandex','https://test-gateway.example.invalid','Isolated TEST','test-token-not-real',bucket_name='tasktimer-v4-test-private')
        self.session=Session(self.host,self.config,client_factory=self.remote.factory)

    def test_no_network_or_snapshot_without_explicit_approval(self):
        with self.assertRaises(CloudError):self.session.connect()
        with self.assertRaises(CloudError):self.session.upload(approved=True)
        self.assertEqual(self.remote.calls,[])
        self.assertFalse((self.profile/'Backups').exists())

    def test_restore_rejects_semantically_invalid_settings_before_staging(self):
        self.session.connect(approved=True)
        self.session.upload(approved=True)
        before_db=self.file.read_bytes();before_settings=self.settings.read_bytes()
        self.remote.settings=json.dumps({'volume_level':'loud'}).encode()
        with self.assertRaises(backup.BackupAccessError):
            self.session.stage_download(approved=True)
        self.assertEqual(self.file.read_bytes(),before_db)
        self.assertEqual(self.settings.read_bytes(),before_settings)
        self.assertFalse((self.profile/backup.PENDING).exists())

    def test_coherent_wal_snapshot_and_allowlisted_settings(self):
        with closing(sqlite3.connect(self.file)) as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute("UPDATE tasks SET notes='committed in WAL'");conn.commit()
            self.session.connect(approved=True)
            self.session.upload(approved=True)
        uploaded=self.profile/'uploaded-for-test.db';uploaded.write_bytes(self.remote.db)
        with closing(sqlite3.connect(uploaded)) as read:
            self.assertEqual(read.execute('SELECT notes FROM tasks').fetchone()[0],'committed in WAL')
            self.assertEqual(read.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertEqual(json.loads(self.remote.settings),{'volume_level':45})
        self.assertNotIn('test-token-not-real',repr(self.config))

    def test_cloud_restore_staged_then_applied_with_local_identity_retained(self):
        self.session.connect(approved=True);self.session.upload(approved=True)
        self.db.add_note('After backup','must be absent after restore')
        self.remote.settings=json.dumps({'volume_level':10,'device_token':'foreign-token'}).encode()
        value=self.session.stage_download(approved=True)
        self.assertTrue(value['restart_required'])
        self.assertEqual(len(self.db.get_notes()),1)  # No live DB replacement.
        self.assertTrue(backup.apply_pending_test_restore())
        restored=DatabaseManager(self.file)
        self.assertEqual(restored.get_notes(),[])
        current=json.loads(self.settings.read_text())
        self.assertEqual(current['device_token'],'PRIVATE_TEST_VALUE')
        self.assertEqual(current['volume_level'],10)
        self.assertEqual(current['future_private'],'keep-local')
        self.assertTrue(list((self.profile/'Backups').glob('V4-SAFETY-*')))

    def test_corrupt_cloud_db_never_stages_or_replaces_original(self):
        self.session.connect(approved=True);self.session.upload(approved=True)
        before=self.file.read_bytes();self.remote.db=b'not sqlite'
        with self.assertRaises(backup.BackupAccessError):self.session.stage_download(approved=True)
        self.assertFalse((self.profile/backup.PENDING).exists())
        self.assertEqual(self.file.read_bytes(),before)

    def test_semantically_corrupt_sqlite_backup_is_blocked_before_replacement(self):
        self.session.connect(approved=True);self.session.upload(approved=True)
        remote_file=Path(self.tmp.name)/'remote.db';remote_file.write_bytes(self.remote.db)
        with closing(sqlite3.connect(remote_file)) as conn,conn:
            conn.execute("UPDATE tasks SET history='[{}]'")
        self.remote.db=remote_file.read_bytes()
        before=self.file.read_bytes()
        with self.assertRaises(backup.BackupAccessError):self.session.stage_download(approved=True)
        self.assertFalse((self.profile/backup.PENDING).exists())
        self.assertEqual(self.file.read_bytes(),before)

    def test_head_conflict_never_overwrites_remote(self):
        self.session.connect(approved=True)
        self.remote.head='changed-on-other-device'
        with self.assertRaises(CloudError):self.session.upload(approved=True)
        self.assertEqual(self.remote.head,'changed-on-other-device')
        self.assertIsNone(self.remote.db)

    def test_bad_endpoints_and_privileged_credentials_rejected(self):
        for url in ['http://test.invalid','file:///tmp/a','https://user:secret@test.invalid','https://test.invalid/?secret=x']:
            with self.assertRaises(CloudError):Config('yandex',url,'TEST','test-token')
        payload=base64.urlsafe_b64encode(json.dumps({'role':'service_role'}).encode()).decode().rstrip('=')
        with self.assertRaises(CloudError):Config('supabase','https://test.invalid','TEST','header.'+payload+'.signature')
        with self.assertRaises(CloudError):Config('webdav','https://test.invalid','TEST','test-token')

    def test_supabase_requires_manifest_and_verifies_both_hashes(self):
        folder=Path(self.tmp.name)/'supabase';folder.mkdir()
        client=NS(_request=lambda name:{'has_backup':True,'backup_id':'b1','files':{}})
        with self.assertRaises(CloudError):verified_supabase_download(client,folder)
        data={'db':self.file.read_bytes(),'settings':b'{"volume_level":10}'}
        manifest={'format_version':1,'application':'TaskTimer','backup_id':'b1','database_sha256':hashlib.sha256(data['db']).hexdigest(),'settings_sha256':hashlib.sha256(data['settings']).hexdigest()}
        data['manifest']=json.dumps(manifest).encode()
        client._request=lambda name:{'has_backup':True,'backup_id':'b1','files':{key:{'url':val} for key,val in [('tasks_db','db'),('settings_json','settings'),('manifest_json','manifest')]}}
        with patch('unified_v4.cloud_backup._download_https',side_effect=lambda url,path,limit:Path(path).write_bytes(data[url])):
            verified_supabase_download(client,folder)
        self.assertEqual((folder/'tasks_test.db').read_bytes(),data['db'])
        shutil.rmtree(folder);folder.mkdir();data['db']=b'changed bytes'
        with patch('unified_v4.cloud_backup._download_https',side_effect=lambda url,path,limit:Path(path).write_bytes(data[url])):
            with self.assertRaises(CloudError):verified_supabase_download(client,folder)


if __name__=='__main__':unittest.main()
