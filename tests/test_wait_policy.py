import unittest
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT
class WaitPolicyTests(unittest.TestCase):
    def config(self,**kw):return dict(route_review_pilot=True,contract=CONTRACT,**kw)
    def test_default_keeps_existing_thread_and_wait_behavior(self):
        env=route_environment(self.config());self.assertEqual(env['BLINK_AI_THREADS'],'1');self.assertNotIn('OMP_WAIT_POLICY',env);self.assertNotIn('KMP_BLOCKTIME',env)
    def test_private_two_thread_passive_setting(self):
        env=route_environment(self.config(route_ai_threads=2,ai_passive_wait=True));self.assertEqual(env['BLINK_AI_THREADS'],'2');self.assertEqual(env['BLINK_AI_CV_THREADS'],'3');self.assertEqual(env['OMP_WAIT_POLICY'],'PASSIVE');self.assertEqual(env['KMP_BLOCKTIME'],'0')
    def test_thread_budget_and_flag_types_are_enforced(self):
        for bad in(0,4,True,False,'2',2.0,None):
            with self.assertRaises(ValueError):route_environment(self.config(route_ai_threads=bad))
        for bad in(0,1,'yes',None):
            with self.assertRaises(ValueError):route_environment(self.config(ai_passive_wait=bad))
