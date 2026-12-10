"""Real isolated catalog/lease tests; no live catalogs, models or publication."""
from pathlib import Path
import sys,threading,time,unittest,os
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
R=Path(os.environ.get('BLINK_TEST_REPO',str(Path(__file__).resolve().parents[2])));sys.path[:0]=[str(R),str(R/'tests')]
from test_pc_helper_queue import HelperQueueTests
from pc_helper_queue import Coordinator
from identity_analysis import queue_clip,prepare_detections,publish_prepared
class QueueOverlapTests(HelperQueueTests):
 def test_real_export_completes_while_other_clip_is_scoring(self):
  self.q.max_slots=3;m1=self.lease();queue_clip(self.db,2);entered=threading.Event();release=threading.Event();q2=Coordinator(self.db,self.archive,'contract',lambda cid:dict(self.zones),lambda:True,lambda:self.now,max_slots=3)
  def blocked(c,cid,*a,**k):
   if cid==1:entered.set();self.assertTrue(release.wait(10))
   return prepare_detections(c,cid,*a,**k)
  with ThreadPoolExecutor(1)as pool,patch('identity_analysis.prepare_detections',side_effect=blocked):
   f=pool.submit(self.q.commit,self.packet(m1))
   try:
    self.assertTrue(entered.wait(3));m2=q2.claim('PC-slot-2','contract');m2=q2.export(m2['token'],self.root/'second-export');self.assertEqual(m2['catalog_id'],2);self.assertFalse(f.done());self.assertEqual(self.row('SELECT status FROM pc_helper_leases WHERE token=?',(m1['token'],))[0],'leased')
   finally:release.set()
   self.assertEqual(f.result(5)['status'],'accepted')
  self.assertEqual(q2.commit(self.packet(m2))['status'],'accepted');self.assertEqual(self.row("SELECT COUNT(*)FROM pc_helper_leases WHERE status='accepted'")[0],2)
 def test_claim_waits_for_short_publication_writer_without_losing_job(self):
  self.q.max_slots=3;m1=self.lease();queue_clip(self.db,2);entered=threading.Event();release=threading.Event();q2=Coordinator(self.db,self.archive,'contract',lambda cid:dict(self.zones),lambda:True,lambda:self.now,max_slots=3)
  def blocked(*a,**k):entered.set();self.assertTrue(release.wait(10));return publish_prepared(*a,**k)
  with ThreadPoolExecutor(2)as pool,patch('identity_analysis.publish_prepared',side_effect=blocked):
   f=pool.submit(self.q.commit,self.packet(m1))
   try:
    self.assertTrue(entered.wait(3));claim=pool.submit(q2.claim,'PC-slot-2','contract');time.sleep(.2);self.assertFalse(claim.done())
   finally:release.set()
   self.assertEqual(f.result(5)['status'],'accepted');m2=claim.result(5);self.assertEqual(m2['catalog_id'],2)
if __name__=='__main__':
 names=['test_real_export_completes_while_other_clip_is_scoring','test_claim_waits_for_short_publication_writer_without_losing_job'];result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(QueueOverlapTests(n)for n in names));sys.exit(0 if result.wasSuccessful()else 1)
