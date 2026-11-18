import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import cv2,numpy as np
import animal_review_routes as routes
class AssociationBudgetTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'video.mp4';self.path.write_bytes(b'bounded source fixture');self.clock=0.;self.closed=False;outer=self
  class Reader:
   def __init__(self,*args):self.capture=self
   def get(self,key):return 2 if key==cv2.CAP_PROP_FRAME_COUNT else 1
   def read_view(self,index):outer.clock+=100.;return np.zeros((16,16,3),np.uint8)
   def close(self):outer.closed=True
  self.Reader=Reader
 def tearDown(self):self.tmp.cleanup()
 def run_case(self,delay=0.,checkpoint=lambda:None,observer=None):
  data=dict(fps=1,count=2,proposals=[dict(frame=0,box=[1,1,12,12],confidence=.7,subject_type='Dog')])
  def trace(*args,**kwargs):self.clock+=delay;kwargs['checkpoint']();return {}
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_PORTABLE_SOURCE='1'),patch('animal_review_routes.time.monotonic',side_effect=lambda:self.clock),patch('identity_video_decode.ExactFrameReader',self.Reader),patch('route_motion_points.trace',side_effect=trace):
   return routes.recover(self.path,[],data,lambda _:dict(),cv2,checkpoint,budget=1,frame_observer=observer)
 def test_verified_source_loading_does_not_consume_association_budget(self):
  _,audit=self.run_case();self.assertEqual(audit['abstained'],'unsupported route count');self.assertTrue(self.closed)
 def test_actual_association_still_times_out(self):
  with self.assertRaisesRegex(TimeoutError,'route-association budget'):self.run_case(delay=2.)
  self.assertTrue(self.closed)
 def test_external_cancellation_still_aborts_source_loading(self):
  def stop():raise RuntimeError('cancelled')
  with self.assertRaisesRegex(RuntimeError,'cancelled'):self.run_case(checkpoint=stop)
  self.assertTrue(self.closed)
 def test_invalid_source_crop_still_fails_and_closes_reader(self):
  def reject(*args):raise ValueError('altered source crop')
  with self.assertRaisesRegex(ValueError,'altered source crop'):self.run_case(observer=reject)
  self.assertTrue(self.closed)
