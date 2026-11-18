import unittest
from types import SimpleNamespace
from cat_proposals import proposal_threads
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT
class ThreadTests(unittest.TestCase):
 def test_legacy_follows_opencv(self):
  self.assertEqual(proposal_threads(SimpleNamespace(getNumThreads=lambda:3),{}),3)
 def test_override_does_not_change_opencv(self):
  self.assertEqual(proposal_threads(SimpleNamespace(),{'BLINK_PROPOSAL_THREADS':'2'}),2)
 def test_environment_is_strict(self):
  for value in ('0','4','2.0','true','２',2):
   with self.assertRaises(ValueError):proposal_threads(SimpleNamespace(),{'BLINK_PROPOSAL_THREADS':value})
 def test_helper_default_and_strict_bounds(self):
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_PROPOSAL_THREADS'],'3')
  self.assertEqual(route_environment(dict(cfg,proposal_ai_threads=2))['BLINK_PROPOSAL_THREADS'],'2')
  for value in(True,0,4,'2',2.0):
   with self.assertRaises(ValueError):route_environment(dict(cfg,proposal_ai_threads=value))
