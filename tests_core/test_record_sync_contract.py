import unittest
from unified_v4.record_sync_contract import SyncRecord as R,decide_record_sync as decide


class RecordConflictContract(unittest.TestCase):
    def record(self,version=1,text='local',deleted=False,owner='test-owner'):
        return R(owner,'record-uuid',version,{'notes':text},deleted)
    def test_new_record_uses_create_cas_version_zero(self):
        self.assertEqual(decide(self.record(0),None,dirty=True).expected_version,0)
    def test_clean_local_receives_new_remote_revision(self):
        self.assertEqual(decide(self.record(),self.record(2,'remote')).action,'pull')
    def test_dirty_local_pushes_only_against_unchanged_base(self):
        result=decide(self.record(4,'edit'),self.record(4,'base'),dirty=True)
        self.assertEqual((result.action,result.expected_version),('push',4))
    def test_concurrent_edits_keep_both_values(self):
        result=decide(self.record(3,'offline edit'),self.record(4,'other device'),dirty=True)
        self.assertEqual(result.action,'conflict')
        self.assertEqual(result.local.payload['notes'],'offline edit')
        self.assertEqual(result.remote.payload['notes'],'other device')
    def test_remote_tombstone_conflicts_with_unpublished_edit(self):
        self.assertEqual(decide(self.record(1,'edit'),self.record(2,'base',True),dirty=True).action,'conflict')
    def test_same_content_acknowledges_retry_without_duplicate_push(self):
        self.assertEqual(decide(self.record(1),self.record(2),dirty=True).action,'ack')
    def test_missing_remote_is_not_automatic_local_deletion(self):
        self.assertEqual(decide(self.record(),None).action,'conflict')
    def test_cross_account_and_implicit_deletion_refused(self):
        with self.assertRaises(ValueError):decide(self.record(),self.record(owner='other'))
        with self.assertRaises(ValueError):decide(None,self.record(),dirty=True)
    def test_server_rewind_or_same_revision_changed_content_is_conflict(self):
        self.assertEqual(decide(self.record(3),self.record(2,'remote')).action,'conflict')
        self.assertEqual(decide(self.record(3),self.record(3,'remote')).action,'conflict')
