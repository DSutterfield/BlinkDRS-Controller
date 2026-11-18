import os,unittest
from unittest.mock import patch
import cv2,numpy as np
from route_motion_points import trace,support,History,stats

class CompactMotionTests(unittest.TestCase):
 def compare(self,frames,mask=None):
  histories=[]
  for mode in ('0','1'):
   with patch.dict(os.environ,BLINK_ROUTE_COMPACT_MATH=mode):
    histories.append(trace(frames,10,[32,16,224,176],cv2,mask))
  a,b=histories;self.assertTrue(a);self.assertEqual(set(a),set(b))
  for at in a:
   self.assertEqual(a[at]['box'],b[at]['box']);self.assertEqual(a[at]['count'],b[at]['count'])
   self.assertTrue(np.array_equal(np.asarray(a[at]['points']),b[at]['points']))
   for box in([0,0,256,192],[64,32,160,144],a[at]['box']):self.assertEqual(support(a,at,box),support(b,at,box))
   self.assertEqual(b[at]['points'].dtype,np.float64);self.assertFalse(b[at]['points'].flags.writeable)
 def texture(self):return np.random.default_rng(19).integers(0,256,(96,128),np.uint8)
 def test_stationary_values_and_statistics_are_exact(self):
  im=self.texture();self.compare({i:im.copy()for i in range(21)})
 def test_moving_values_and_foreground_lock_are_exact(self):
  im=self.texture();self.compare({i:cv2.warpAffine(im,np.float32([[1,0,i*.6],[0,1,i*.3]]),(128,96))for i in range(21)})
 def test_masked_origin_filter_is_exact(self):
  im=self.texture();mask=np.zeros_like(im);mask[20:70,30:100]=255
  self.compare({i:cv2.warpAffine(im,np.float32([[1,0,i*.4],[0,1,-i*.2]]),(128,96))for i in range(21)},mask)
 def test_cache_invalidates_replaced_coordinates(self):
  a=np.array([[1.,2.],[3.,4.]]);a.flags.writeable=False;h=History({0:dict(points=a)})
  self.assertEqual(support(h,0,[0,0,2,3]),(1,.5));self.assertEqual(support(h,0,[0,0,2,3]),(1,.5))
  b=np.array([[10.,20.],[30.,40.]]);b.flags.writeable=False;h[0]['points']=b
  self.assertEqual(support(h,0,[0,0,2,3]),(0,0.))
 def test_mutable_points_are_not_cached(self):
  h=History({0:dict(points=[[1.,2.],[3.,4.]])});support(h,0,[0,0,2,3]);self.assertFalse(h.support_cache)
  h[0]['points'][0]=[50.,50.];self.assertEqual(support(h,0,[0,0,2,3]),(0,0.))
 def test_cache_is_bounded_and_histories_remain_independent(self):
  a=np.array([[1.,2.]]);a.flags.writeable=False;h=History({0:dict(points=a)})
  for i in range(700):support(h,0,[i,i,i+10,i+10])
  self.assertLessEqual(len(h.support_cache),512);self.assertFalse(History(h).support_cache)
