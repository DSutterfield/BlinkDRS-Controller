import os,unittest
from unittest.mock import patch,Mock
from route_motion_points import trace
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT
class AdaptiveTests(unittest.TestCase):
 def api(self):
  api=Mock();api.getNumThreads.return_value=3;return api
 def test_short_clip_keeps_callers_threads(self):
  api=self.api()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='0',BLINK_ROUTE_ADAPTIVE_FLOW='1'),patch('route_motion_points._trace',return_value={}):
   trace(dict.fromkeys(range(599)),0,[],api)
  api.getNumThreads.assert_not_called();api.setNumThreads.assert_not_called()
 def test_long_clip_scopes_and_restores(self):
  api=self.api()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='0',BLINK_ROUTE_ADAPTIVE_FLOW='1'),patch('route_motion_points._trace',return_value={}):
   trace(dict.fromkeys(range(600)),0,[],api)
  self.assertEqual([c.args for c in api.setNumThreads.call_args_list],[(1,),(3,)])
 def test_exception_restores(self):
  api=self.api()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='0',BLINK_ROUTE_ADAPTIVE_FLOW='1'),patch('route_motion_points._trace',side_effect=RuntimeError('cancel')):
   with self.assertRaisesRegex(RuntimeError,'cancel'):trace(dict.fromkeys(range(600)),0,[],api)
  self.assertEqual(api.setNumThreads.call_args.args,(3,))
 def test_off_keeps_long_clip_unchanged(self):
  api=self.api()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='0',BLINK_ROUTE_ADAPTIVE_FLOW='0'),patch('route_motion_points._trace',return_value={}):
   trace(dict.fromkeys(range(600)),0,[],api)
  api.setNumThreads.assert_not_called()
 def test_invalid_flag_rejected(self):
  with patch.dict(os.environ,BLINK_ROUTE_ADAPTIVE_FLOW='true'),self.assertRaises(ValueError):trace({},0,[],self.api())
 def test_config_strict_default_off(self):
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_ROUTE_ADAPTIVE_FLOW'],'0')
  self.assertEqual(route_environment(dict(cfg,route_adaptive_flow=True))['BLINK_ROUTE_ADAPTIVE_FLOW'],'1')
  for bad in(1,'1',None):
   with self.assertRaises(ValueError):route_environment(dict(cfg,route_adaptive_flow=bad))
