import unittest
from experiment_plan import ARMS,configure,faster_than_controls
class PlanTests(unittest.TestCase):
 def test_all_five_thread_budgets_preserve_passive_policy(self):
  self.assertEqual(list(ARMS.values()),[(1,2),(2,2),(2,2),(2,2),(1,2)])
  for mode,budget in ARMS.items():
   env=dict(OMP_WAIT_POLICY='PASSIVE',KMP_BLOCKTIME='0');self.assertEqual(configure(mode,env),budget);self.assertEqual((env['OMP_WAIT_POLICY'],env['KMP_BLOCKTIME']),('PASSIVE','0'))
 def test_inherited_policy_cannot_silently_change(self):
  for env in ({},{'OMP_WAIT_POLICY':'ACTIVE','KMP_BLOCKTIME':'0'},{'OMP_WAIT_POLICY':'PASSIVE','KMP_BLOCKTIME':'200'}):
   with self.assertRaises(ValueError):configure('candidate',env)
 def test_every_control_required(self):
  self.assertTrue(faster_than_controls(dict(zip(ARMS,(100,110,120,90,101)))))
  for values in((100,80,120,90,101),(100,110,85,90,101),(100,110,120,90,89)):
   self.assertFalse(faster_than_controls(dict(zip(ARMS,values))))
 def test_invalid_timings_rejected(self):
  for value in(0,-1,float('nan'),float('inf'),True):
   with self.assertRaises(ValueError):faster_than_controls(dict(zip(ARMS,(100,110,120,value,101))))
  with self.assertRaises(ValueError):faster_than_controls({'candidate':90})
