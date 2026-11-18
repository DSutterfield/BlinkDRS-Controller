import os,unittest
from unittest.mock import patch,Mock
import cv2,numpy as np
from route_motion_points import trace
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT
class SerialFlowTests(unittest.TestCase):
 def setUp(self):self.previous=cv2.getNumThreads();cv2.setNumThreads(3)
 def tearDown(self):cv2.setNumThreads(self.previous)
 def frames(self):
  im=np.random.default_rng(73).integers(0,256,(96,128),np.uint8)
  return {i:cv2.warpAffine(im,np.float32([[1,0,i*.4],[0,1,-i*.2]]),(128,96))for i in range(33)}
 def test_real_moving_paths_and_points_exact(self):
  frames=self.frames();histories=[]
  for serial in ('0','1'):
   with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW=serial):histories.append(trace(frames,16,[32,16,224,176],cv2))
   self.assertEqual(cv2.getNumThreads(),3)
  a,b=histories;self.assertTrue(a);self.assertEqual(set(a),set(b))
  for at in a:
   self.assertEqual(a[at]['box'],b[at]['box']);self.assertEqual(a[at]['count'],b[at]['count']);self.assertTrue(np.array_equal(a[at]['points'],b[at]['points']))
 def test_restores_on_checkpoint_abort(self):
  def abort():self.assertEqual(cv2.getNumThreads(),1);raise RuntimeError('abort')
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='1'),self.assertRaisesRegex(RuntimeError,'abort'):trace(self.frames(),16,[32,16,224,176],cv2,checkpoint=abort)
  self.assertEqual(cv2.getNumThreads(),3)
 def test_default_does_not_change_global_threads(self):
  api=Mock()
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='0'),patch('route_motion_points._trace',return_value={})as run:trace({},0,[],api)
  api.getNumThreads.assert_not_called();api.setNumThreads.assert_not_called();run.assert_called_once()
 def test_already_serial_and_nested_scope_preserve_threads(self):
  cv2.setNumThreads(1)
  with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW='1'):trace(self.frames(),16,[32,16,224,176],cv2)
  self.assertEqual(cv2.getNumThreads(),1)
 def test_invalid_environment_rejected_before_work(self):
  for value in ('','true','2','-1'):
   with patch.dict(os.environ,BLINK_ROUTE_SERIAL_FLOW=value),self.assertRaises(ValueError):trace({},0,[],cv2)
 def test_helper_default_and_strict_boolean(self):
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_ROUTE_SERIAL_FLOW'],'0')
  self.assertEqual(route_environment(dict(cfg,route_serial_flow=True))['BLINK_ROUTE_SERIAL_FLOW'],'1')
  for value in (0,1,'1',None):
   with self.assertRaises(ValueError):route_environment(dict(cfg,route_serial_flow=value))
