"""Scoring fences: unrelated arrivals vs relevant input changes, 2026-12-07."""
from pathlib import Path
import unittest,importlib.util
from unittest.mock import patch
BASE=Path(__file__).with_name('test_pc_helper_queue.py')
spec=importlib.util.spec_from_file_location('scoring_base_queue_tests',BASE)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from pc_helper_queue import transaction,Conflict,ScoringDeferred
from identity_analysis import prepare_detections
from identity_store import create_identity,mark_unknown_motion
class ScoringFenceTests(unittest.TestCase):
 setUp=m.HelperQueueTests.setUp
 row=m.HelperQueueTests.row
 observation=m.HelperQueueTests.observation
 lease=m.HelperQueueTests.lease
 packet=m.HelperQueueTests.packet
 def test_gallery_clip_metadata_change_requires_fresh_scoring(self):
  with transaction(self.db)as w:w.execute("INSERT INTO clip_detections(catalog_id,subject_type,confirmed)VALUES(2,'Dog',1)")
  manifest=self.lease();calls=[]
  def score(c,*args,**kw):
   calls.append(1);answer=prepare_detections(c,*args,**kw)
   if len(calls)==1:
    with transaction(self.db)as w:w.execute("UPDATE clips SET captured_at='2026-10-02'WHERE id=2")
   return answer
  with patch('identity_analysis.prepare_detections',side_effect=score):self.assertEqual(self.q.commit(self.packet(manifest))['status'],'accepted')
  self.assertEqual(len(calls),2)
 def test_arrival_during_scoring_does_not_repeat_scoring(self):
  manifest=self.lease();calls=[]
  def score(c,*args,**kw):
   calls.append(1);answer=prepare_detections(c,*args,**kw)
   with transaction(self.db)as writer:writer.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present,blink_media_id)VALUES(9,'9.mp4','9.mp4','2026-10-01',1,'9')")
   return answer
  with patch('identity_analysis.prepare_detections',side_effect=score):self.assertEqual(self.q.commit(self.packet(manifest))['status'],'accepted')
  self.assertEqual(len(calls),1)
 def test_own_review_during_scoring_rejected(self):
  manifest=self.lease()
  def score(c,*args,**kw):
   answer=prepare_detections(c,*args,**kw);mark_unknown_motion(self.db,1);return answer
  with patch('identity_analysis.prepare_detections',side_effect=score):self.assertRaises(Conflict,self.q.commit,self.packet(manifest))
  self.assertEqual(self.row('SELECT status FROM pc_helper_leases')[0],'leased')
 def test_identity_edit_during_scoring_requires_fresh_scoring(self):
  manifest=self.lease();calls=[]
  def score(c,*args,**kw):
   calls.append(1);answer=prepare_detections(c,*args,**kw)
   if len(calls)==1:create_identity(self.db,'new identity','Cat')
   return answer
  with patch('identity_analysis.prepare_detections',side_effect=score):self.assertEqual(self.q.commit(self.packet(manifest))['status'],'accepted')
  self.assertEqual(len(calls),2)
 def test_pinned_reference_guard_change_during_scoring_rejected(self):
  manifest=self.lease()
  def score(c,*args,**kw):
   answer=prepare_detections(c,*args,**kw)
   with transaction(self.db)as w:w.execute('UPDATE pc_helper_input_revisions SET type_revision=type_revision+1')
   return answer
  with patch('identity_analysis.prepare_detections',side_effect=score),patch('pc_helper_inputs.validate_reference_guard',return_value=False):
   self.assertRaises(Conflict,self.q.commit,self.packet(manifest))
 def test_persistent_identity_changes_defer_without_publication(self):
  manifest=self.lease()
  def score(c,*args,**kw):
   answer=prepare_detections(c,*args,**kw)
   with transaction(self.db)as w:w.execute('UPDATE pc_helper_input_revisions SET identity_revision=identity_revision+1')
   return answer
  with patch('identity_analysis.prepare_detections',side_effect=score):self.assertRaises(ScoringDeferred,self.q.commit,self.packet(manifest))
  self.assertEqual(self.row('SELECT COUNT(*) FROM clip_detections')[0],0)
 def test_scoring_gallery_change_without_identity_counter_still_rescores(self):
  manifest=self.lease();calls=[]
  def score(c,*args,**kw):
   calls.append(1);answer=prepare_detections(c,*args,**kw)
   if len(calls)==1:
    with transaction(self.db)as w:w.execute('UPDATE pc_helper_input_revisions SET type_revision=type_revision+1')
   return answer
  # Real gallery signatures differ; the Type reference guard may still pass.
  with patch('identity_analysis.prepare_detections',side_effect=score),patch('pc_helper_queue.publication_context',side_effect=['old','new','new']):
   self.assertEqual(self.q.commit(self.packet(manifest))['status'],'accepted')
  self.assertEqual(len(calls),2)
if __name__=='__main__':unittest.main()
