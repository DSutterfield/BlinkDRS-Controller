import unittest,os
from unittest.mock import patch
import numpy as np
from motion_presence_discovery import body_paths,discover

class MotionPresenceTests(unittest.TestCase):
 def samples(self,offsets,two=False,bright=False):
  median=np.full((220,440),120,np.uint8);rows={}
  for i,offset in enumerate(offsets):
   image=median.copy();x=40+offset;image[60:100,x:x+40]=230 if bright else 10
   if two:image[140:180,x+160:x+200]=10
   rows[i*8]=image
  return rows,median
 def test_coherent_dark_and_bright_bodies_are_location_candidates(self):
  import cv2
  for bright in (False,True):
   s,m=self.samples(range(0,100,10),bright=bright)
   self.assertEqual(len(body_paths(s,m,cv2,30)),1)
 def test_oscillating_vegetation_has_no_progressive_path(self):
  import cv2
  s,m=self.samples([0,10,0,10,0,10,0,10])
  self.assertEqual(body_paths(s,m,cv2,30),[])
 def test_inactive_motion_zones_cannot_seed_a_path(self):
  import cv2
  class Inactive:
   def allows(self,*args):return False
  s,m=self.samples(range(0,100,10))
  self.assertEqual(body_paths(s,m,cv2,30,Inactive()),[])
 def test_two_bodies_are_not_merged_by_fallback(self):
  import cv2
  s,m=self.samples(range(0,100,10),two=True)
  self.assertEqual(body_paths(s,m,cv2,30),[])
 def test_no_motion_and_short_fragments_do_not_create_an_animal(self):
  import cv2
  for offsets in ([0]*10,[0,10,20]):
   s,m=self.samples(offsets)
   self.assertEqual(body_paths(s,m,cv2,30),[])
 def test_discovery_off_does_not_open_source_or_use_gallery(self):
  with patch.dict(os.environ,BLINK_MOTION_PRESENCE_DISCOVERY='0'):
   self.assertIsNone(discover(None,lambda *a:self.fail('read gallery'),None))
 def test_helper_flag_is_off_by_default_and_boolean_only(self):
  from pc_helper_background import route_environment
  from pc_helper_route_transfer import CONTRACT
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_MOTION_PRESENCE_DISCOVERY'],'0')
  cfg['motion_presence_discovery']=True
  self.assertEqual(route_environment(cfg)['BLINK_MOTION_PRESENCE_DISCOVERY'],'1')
  cfg['motion_presence_discovery']='true'
  with self.assertRaises(ValueError):route_environment(cfg)
