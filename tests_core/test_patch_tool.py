import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from tools.patch_tool import Patch,PatchError


def digest(value):return hashlib.sha256(value).hexdigest()


class PatchTransactions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/'TaskTimer-4-DEV';self.root.mkdir()
        self.package=self.base/'packet';(self.package/'files').mkdir(parents=True)
        (self.root/'module.py').write_bytes(b'old code\n')
        (self.package/'files/module.py').write_bytes(b'new code\n')
        (self.package/'files/new.py').write_bytes(b'new file\n')
        self.manifest={'package':'TaskTimer 4.0 - Test Fixture','files':[
            {'path':'module.py','sha256':digest(b'new code\n'),'before_sha256':digest(b'old code\n')},
            {'path':'new.py','sha256':digest(b'new file\n'),'before_sha256':None}]}
        self.save()
        self.patch=Patch(self.package,self.root)

    def save(self):(self.package/'manifest.json').write_text(json.dumps(self.manifest))

    def test_verify_is_read_only_and_tamper_is_rejected_before_install(self):
        before=set(self.root.rglob('*'))
        self.assertTrue(self.patch.verify())
        self.assertEqual(set(self.root.rglob('*')),before)
        (self.package/'files/new.py').write_bytes(b'tampered')
        with self.assertRaises(PatchError):self.patch.install()
        self.assertEqual((self.root/'module.py').read_bytes(),b'old code\n')
        self.assertFalse((self.root/'.patch-backups').exists())

    def test_install_rollback_and_retained_foreign_files(self):
        foreign=self.root/'unrelated.txt';foreign.write_text('keep me')
        installation=self.patch.install()
        self.assertEqual((self.root/'module.py').read_bytes(),b'new code\n')
        self.assertTrue((installation/'originals/module.py').is_file())
        self.patch.rollback(installation.name)
        self.assertEqual((self.root/'module.py').read_bytes(),b'old code\n')
        self.assertFalse((self.root/'new.py').exists())
        self.assertEqual(foreign.read_text(),'keep me')

    def test_post_install_edits_block_entire_rollback(self):
        self.patch.install();(self.root/'new.py').write_text('user changed it')
        with self.assertRaises(PatchError):self.patch.rollback()
        self.assertEqual((self.root/'module.py').read_bytes(),b'new code\n')
        self.assertEqual((self.root/'new.py').read_text(),'user changed it')

    def test_partial_install_failure_restores_previous_code(self):
        import tools.patch_tool as engine
        original=engine.os.replace
        def fail_new(src,dst):
            if Path(dst)==self.root/'new.py':raise OSError('injected copy failure')
            return original(src,dst)
        with patch.object(engine.os,'replace',side_effect=fail_new):
            with self.assertRaises(OSError):self.patch.install()
        self.assertEqual((self.root/'module.py').read_bytes(),b'old code\n')
        self.assertFalse((self.root/'new.py').exists())

    def test_path_traversal_wrong_root_and_database_paths_refused(self):
        with self.assertRaises(PatchError):Patch(self.package,self.base/'TaskTimer')
        for name in ['../outside.py','/tmp/out.py','tasks_test.db','settings_test.json','.venv/a.py','C:/outside.py']:
            self.manifest['files'][0]['path']=name;self.save()
            with self.assertRaises(PatchError):Patch(self.package,self.root)

    def test_linked_target_refused_without_changing_outside(self):
        target=self.root/'new.py';outside=self.base/'outside.py';outside.write_bytes(b'outside')
        try:target.symlink_to(outside)
        except OSError:self.skipTest('Symlink privilege unavailable')
        with self.assertRaises(PatchError):self.patch.install()
        self.assertEqual(outside.read_bytes(),b'outside')

    def test_launch_requires_successful_tests(self):
        self.patch.install()
        with self.assertRaises(PatchError):self.patch.launch()

    def test_backed_up_engine_can_rollback_without_original_packet(self):
        shutil.copy2(Path(__file__).resolve().parents[1]/'tools/patch_tool.py',self.package/'patch_tool.py')
        (self.package/'rollback.ps1').write_text('param($Root)')
        installation=self.patch.install()
        shutil.rmtree(self.package)
        backup_engine=Patch(installation,self.root)
        backup_engine.rollback(installation.name)
        self.assertEqual((self.root/'module.py').read_bytes(),b'old code\n')

    def test_missing_payload_prevents_install_before_any_backup(self):
        (self.package/'files/new.py').unlink()
        with self.assertRaises(PatchError):self.patch.install()
        self.assertFalse((self.root/'.patch-backups').exists())


if __name__=='__main__':unittest.main()
