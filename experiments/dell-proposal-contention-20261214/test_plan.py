import unittest,math
from experiment_plan import configure,ARMS,faster_than_controls
class PlanTests(unittest.TestCase):
 def test_actual_passive_environment_preserved(self):
  for mode,budget in ARMS.items():
   env=dict(OMP_WAIT_POLICY='PASSIVE',KMP_BLOCKTIME='0',BLINK_AI_THREADS='1',BLINK_PROPOSAL_THREADS='2');self.assertEqual(configure(mode,env),budget);self.assertEqual((env['OMP_WAIT_POLICY'],env['KMP_BLOCKTIME']),('PASSIVE','0'));self.assertEqual((int(env['BLINK_AI_THREADS']),int(env['BLINK_PROPOSAL_THREADS'])),budget)
 def test_inherited_policy_cannot_silently_change(self):
  for env in ({},{'OMP_WAIT_POLICY':'ACTIVE','KMP_BLOCKTIME':'0'},{'OMP_WAIT_POLICY':'PASSIVE','KMP_BLOCKTIME':'200'}):
   with self.assertRaises(ValueError):configure('candidate',env)
 def test_quality_gate_requires_all_three_controls(self):
  self.assertTrue(faster_than_controls(dict(zip(ARMS,(100,110,90,101)))))
  for values in ((100,80,90,101),(100,110,101,101),(100,110,90,89)):
   self.assertFalse(faster_than_controls(dict(zip(ARMS,values))))
 def test_invalid_measurements_rejected(self):
  for v in (0,-1,float('nan'),float('inf'),True):
   with self.assertRaises(ValueError):faster_than_controls(dict(zip(ARMS,(100,110,v,101))))
  with self.assertRaises(ValueError):faster_than_controls({'candidate':90})
