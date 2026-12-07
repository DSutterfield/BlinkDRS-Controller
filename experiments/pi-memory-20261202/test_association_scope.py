import os,unittest
from unittest.mock import Mock,patch
from animal_review_routes import recover
from route_motion_points import trace
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT
class ScopeTests(unittest.TestCase):
 def test_default_does_not_touch_threads(self):
  api=Mock()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='0'),patch('animal_review_routes._recover',return_value=('rows','audit'))as body:
   self.assertEqual(recover(None,[],{},None,api),('rows','audit'))
  api.getNumThreads.assert_not_called();body.assert_called_once()
 def test_scopes_once_and_forwards_limits_and_observer(self):
  api=Mock();api.getNumThreads.return_value=3;observer=object()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1'),patch('animal_review_routes._recover',return_value=([],{}))as body:
   recover(None,[],{},None,api,budget=90,frame_observer=observer)
  self.assertEqual([c.args for c in api.setNumThreads.call_args_list],[(1,),(3,)])
  self.assertEqual({k:body.call_args.kwargs[k]for k in('budget','frame_observer')},dict(budget=90,frame_observer=observer))
 def test_restores_after_timeout_or_cancel(self):
  for error in(TimeoutError('budget'),RuntimeError('cancel')):
   api=Mock();api.getNumThreads.return_value=3
   with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1'),patch('animal_review_routes._recover',side_effect=error),self.assertRaises(type(error)):
    recover(None,[],{},None,api)
   self.assertEqual(api.setNumThreads.call_args.args,(3,))
 def test_already_serial_keeps_outer_scope(self):
  api=Mock();api.getNumThreads.return_value=1
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1'),patch('animal_review_routes._recover',return_value=([],{})):recover(None,[],{},None,api)
  api.setNumThreads.assert_not_called()
 def test_entry_import_failure_still_restores(self):
  import builtins
  original=builtins.__import__;api=Mock();api.getNumThreads.return_value=3
  def fail(name,*a,**k):
   if name=='route_motion_points':raise ImportError('entry failure')
   return original(name,*a,**k)
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1'),patch('builtins.__import__',side_effect=fail),self.assertRaises(ImportError):recover(None,[],{},None,api)
  self.assertEqual(api.setNumThreads.call_args.args,(3,))
 def test_entry_setting_failure_attempts_restore(self):
  api=Mock();api.getNumThreads.return_value=3;api.setNumThreads.side_effect=[RuntimeError('setting'),None]
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1'),self.assertRaisesRegex(RuntimeError,'setting'):recover(None,[],{},None,api)
  self.assertEqual([c.args for c in api.setNumThreads.call_args_list],[(1,),(3,)])
 def test_many_long_traces_do_not_recreate_thread_pool(self):
  api=Mock();current=[3];api.getNumThreads.side_effect=lambda:current[0];api.setNumThreads.side_effect=lambda v:current.__setitem__(0,v)
  def body(*a,**k):
   for _ in range(3):trace(dict.fromkeys(range(600)),0,[],api)
   return [],{}
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='1',BLINK_ROUTE_SERIAL_FLOW='0',BLINK_ROUTE_ADAPTIVE_FLOW='1'),patch('animal_review_routes._recover',side_effect=body),patch('route_motion_points._trace',return_value={}):
   recover(None,[],{},None,api)
  self.assertEqual([c.args for c in api.setNumThreads.call_args_list],[(1,),(3,)])
 def test_flag_and_configuration_are_strict_default_off(self):
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_ROUTE_SERIAL_ASSOCIATION'],'0')
  self.assertEqual(route_environment(dict(cfg,route_serial_association=True))['BLINK_ROUTE_SERIAL_ASSOCIATION'],'1')
  for bad in(1,'1',None):
   with self.assertRaises(ValueError):route_environment(dict(cfg,route_serial_association=bad))
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_ASSOCIATION='true'),self.assertRaises(ValueError):recover(None,[],{},None,Mock())
