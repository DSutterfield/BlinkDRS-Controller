import unittest
from replay_environment import environment
class ReplayEnvironmentTests(unittest.TestCase):
 def test_deployed_cache_key_and_prepared_scoring(self):
  original={'BLINK_ROUTE_FRAME_CACHE_MB':'128','BLINK_ROUTE_SERIAL_FLOW':'0'};env=environment(original,'/private/renderer')
  self.assertEqual(env['BLINK_ROUTE_VALIDATION_CACHE_MB'],'128');self.assertEqual(env['BLINK_PREPARED_IDENTITY_SCORING'],'1');self.assertNotIn('BLINK_ROUTE_FRAME_CACHE_MB',env);self.assertEqual(original['BLINK_ROUTE_FRAME_CACHE_MB'],'128');self.assertEqual(env['BLINK_ROUTE_SERIAL_FLOW'],'0')
 def test_one_thread_and_renderer_pins_preserved(self):
  env=environment({},'/private/renderer')
  for key in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):self.assertEqual(env[key],'1')
  self.assertEqual(env['BLINK_SOURCE_FFMPEG'],'/private/renderer')
