import unittest
from ssd_work_probe import Probe
class ProbeTests(unittest.TestCase):
 def test_order_and_batch_context(self):
  p=Probe();p.record([('a',4),('b',4)],[('x',4),('y',4)],'stage1',2.,.1)
  p.record([('b',4),('a',4)],[('y',4),('changed',4)],'stage2',3.,.1)
  self.assertEqual(p.image_repeats,2);self.assertEqual(p.image_conflicts,1);self.assertEqual(p.cross_context_repeats,2);self.assertEqual(p.batch_repeats,0)
  p.record([('a',4),('b',4)],[('x',4),('y',4)],'stage2',1.,.1)
  self.assertEqual(p.batch_repeats,1);self.assertEqual(p.batch_conflicts,0);self.assertEqual(p.caches[8]['hits'],1);self.assertEqual(p.repeat_batch_forward_seconds,1.)
 def test_conflicting_batch(self):
  p=Probe();p.record([('a',4)],[('x',4)],'a',1.,0.);p.record([('a',4)],[('y',4)],'a',1.,0.)
  self.assertEqual(p.batch_conflicts,1)
 def test_storage_limit_and_count_bound(self):
  p=Probe(max_calls=1);p.record([('a',4)],[('x',129*1024**2)],'a',1.,0.)
  self.assertTrue(all(c['bytes']==0 for c in p.caches.values()))
  with self.assertRaises(RuntimeError):p.record([('b',4)],[('y',4)],'a',1.,0.)
 def test_actual_call_never_skipped(self):
  p=Probe();calls=[]
  for i in range(3):p.record([('a',4)],[('x',4)],'a',1.,0.);calls.append(i)
  self.assertEqual(p.calls,3);self.assertEqual(p.caches[8]['hits'],2);self.assertFalse(p.summary()['reuse_enabled'])
if __name__=='__main__':unittest.main()
