import unittest
from qualify_coverage import decision_coverage
class Coverage(unittest.TestCase):
 def rows(self,raw,replayed,prepared):return [dict(mode=mode,raw_observations=raw,replayed=replayed,prepared_count=prepared)for mode in('baseline-before','candidate')]
 def test_positive_decisions(self):self.assertTrue(decision_coverage(self.rows(3,3,2))['unprotected_scoring_coverage'])
 def test_genuine_empty_control(self):
  out=decision_coverage(self.rows(0,0,0));self.assertTrue(out['negative_scene_coverage']);self.assertFalse(out['unprotected_scoring_coverage'])
 def test_protected_only_and_abstained_are_not_positive_coverage(self):
  self.assertFalse(decision_coverage(self.rows(3,3,0))['decision_coverage_complete']);self.assertFalse(decision_coverage(self.rows(3,0,0))['decision_coverage_complete'])
 def test_mixed_arms_are_not_empty_control(self):
  rows=self.rows(0,0,0);rows[1]['raw_observations']=1;self.assertFalse(decision_coverage(rows)['decision_coverage_complete'])
if __name__=='__main__':unittest.main()
