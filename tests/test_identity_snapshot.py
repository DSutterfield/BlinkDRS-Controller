import sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from identity_store import connect,create_identity,assign_identity,get_clip_identity_snapshot
from identity_analysis import queue_clip

class SnapshotTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=Path(self.tmp.name)/'catalog.sqlite'
  with closing(sqlite3.connect(self.db)) as c,c:
   c.executescript((Path(__file__).resolve().parents[1]/'sql/catalog_schema_v1.sql').read_text())
   c.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present,blink_media_id) VALUES(1,'test.mp4','test.mp4','2026-11-12',1,'1')")
  queue_clip(self.db,1)
 def state(self,state):
  with connect(self.db) as c:c.execute('UPDATE identity_analysis_jobs SET state=? WHERE catalog_id=1',(state,))
 def test_empty_failed_analysis_is_not_a_completed_motion_decision(self):
  self.state('failed');s=get_clip_identity_snapshot(self.db,1)
  self.assertEqual(s['analysis_state'],'failed');self.assertEqual(s['labels'],[])
 def test_empty_pending_analysis_keeps_its_pending_state(self):
  s=get_clip_identity_snapshot(self.db,1);self.assertEqual(s['analysis_state'],'queued');self.assertEqual(s['labels'],[])
 def test_completed_no_detections_is_an_unconfirmed_placeholder(self):
  self.state('done');s=get_clip_identity_snapshot(self.db,1)
  self.assertEqual(s['analysis_state'],'done');self.assertEqual(s['labels'][0]['detection_id'],0);self.assertFalse(s['labels'][0]['confirmed'])
 def test_refresh_does_not_delete_confirmed_identity_or_finish_its_path(self):
  identity=create_identity(self.db,'Duke','Dog');assign_identity(self.db,1,identity['identity_id'],'Dog')
  before=get_clip_identity_snapshot(self.db,1)['labels'];self.state('failed');after=get_clip_identity_snapshot(self.db,1)
  self.assertEqual(before,after['labels']);self.assertTrue(after['labels'][0]['confirmed']);self.assertEqual(after['labels'][0]['name'],'Duke')
 def test_concurrent_analysis_change_retries_instead_of_mixing_old_labels_and_new_state(self):
  import identity_store
  self.state('done');real=identity_store.clip_identities;calls=[]
  def read(conn,cid,**kw):
   rows=real(conn,cid,**kw);calls.append(1)
   # Initial hint refresh has two reads; change the first guarded snapshot read.
   if len(calls)==3:self.state('failed')
   return rows
  with patch.object(identity_store,'clip_identities',side_effect=read):s=get_clip_identity_snapshot(self.db,1)
  self.assertEqual(s['analysis_state'],'failed');self.assertEqual(s['labels'],[]);self.assertGreaterEqual(len(calls),4)

if __name__=='__main__':unittest.main()
