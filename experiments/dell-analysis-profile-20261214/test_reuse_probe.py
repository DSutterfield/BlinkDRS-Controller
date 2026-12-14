import unittest
from reuse_probe import ForwardProbe
class ProbeTests(unittest.TestCase):
 def test_unique_inputs_are_not_repeats(self):
  p=ForwardProbe((600,));p.record('a','x',100,2.,'a');p.record('b','y',100,3.,'b');self.assertEqual(p.report()['repeats'],0)
 def test_exact_repeat_is_counted_without_returning_output(self):
  p=ForwardProbe((600,));p.record('a','x',100,2.,'a');self.assertIsNone(p.record('a','x',100,3.,'b'));r=p.report();self.assertEqual(r['repeat_native_seconds'],3.);self.assertEqual(r['simulated_caches']['600']['hits'],1);self.assertFalse(r['outputs_reused'])
 def test_lru_eviction_does_not_predict_false_hits(self):
  p=ForwardProbe((600,));p.record('a','x',100,1.,'a');p.record('b','x',100,1.,'a');p.record('a','x',100,1.,'a');self.assertEqual(p.report()['repeats'],1);self.assertEqual(p.report()['simulated_caches']['600']['hits'],0)
 def test_different_output_marks_cache_unsafe(self):
  p=ForwardProbe();p.record('a','x',10,1.,'a');p.record('a','y',10,1.,'a');self.assertEqual(p.report()['repeated_input_output_mismatches'],1)
 def test_oversized_output_is_not_simulated_as_cached(self):
  p=ForwardProbe((10,));p.record('a','x',100,1.,'a');p.record('a','x',100,1.,'a');self.assertEqual(p.report()['simulated_caches']['10']['hits'],0)
 def test_hit_updates_recency_and_preserves_budget(self):
  p=ForwardProbe((750,))
  for k in('a','b','a','c','a','b'):p.record(k,'x',100,1.,'a')
  r=p.report()['simulated_caches']['750'];self.assertEqual(r['hits'],2);self.assertLessEqual(r['bytes'],750)
if __name__=='__main__':unittest.main()
