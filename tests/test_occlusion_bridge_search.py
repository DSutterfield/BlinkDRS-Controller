import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import cv2
from route_occlusion_locations import plans,collect

def source(key,at,box):
 return dict(key=key,subject_type='Cat',confidence=.8,crop_seconds=at,first_seen_seconds=at,last_seen_seconds=at,crop_jpeg=b'original',review_crop_box=box,first_box=box,box=box,views=[])

class OcclusionSearchTests(unittest.TestCase):
 def test_long_gap_plans_search_without_authorizing_join(self):
  tracks=[source('early',1,[1050,610,1210,690]),source('late',7.7,[580,580,710,650])]
  result=plans(tracks,dict(fps=30,count=452,proposals=[]),lambda j:dict(person_veto=False))
  self.assertEqual(len(result),1);self.assertTrue(all('_review_link_keys'not in t for t in tracks))
 def test_short_overlapping_confirmed_and_stationary_sources_do_not_plan(self):
  first=source('first',1,[1000,600,1120,700])
  for other in (source('short',2,[500,600,620,700]),source('distant',10,[500,600,620,700]),source('stationary',7,[1000,600,1120,700])):
   self.assertEqual(plans([first,other],dict(fps=30,proposals=[]),lambda j:dict(person_veto=False)),[])
  other=source('last',7,[500,600,620,700]);first['last_seen_seconds']=8
  self.assertEqual(plans([first,other],dict(fps=30,proposals=[]),lambda j:dict(person_veto=False)),[])
  first['last_seen_seconds']=1;first['confirmed']=True
  self.assertEqual(plans([first,other],dict(fps=30,proposals=[]),lambda j:dict(person_veto=False)),[])
 def test_many_gaps_have_separate_bounded_plan(self):
  tracks=[source(str(i),i,[1000-40*i,600,1120-40*i,700])for i in range(12)]
  self.assertLessEqual(len(plans(tracks,dict(fps=30,proposals=[]),lambda j:dict(person_veto=False))),2)
 def test_an_established_path_is_not_reopened_for_occlusion_recovery(self):
  first=source('first',1,[1000,600,1120,700]);last=source('last',7,[500,600,620,700])
  with patch('animal_vector_links.groups',return_value=([dict(keys=['first','another'])],{})):
   self.assertEqual(plans([first,last],dict(fps=30,proposals=[]),lambda j:dict(person_veto=False)),[])
 def test_foreground_locations_are_original_pixel_weak_evidence_only(self):
  frames={}
  for at in range(81):
   image=np.full((480,640,3),180,np.uint8);x=100+at*3;image[200:250,x:x+80]=(0,0,220);frames[at]=image
  originals={at:f.copy()for at,f in frames.items()};tracks=[source('first',0,[100,200,180,250]),source('last',7,[310,200,390,250])]
  models=SimpleNamespace(cv2=cv2);data=dict(fps=10,count=81,proposals=[])
  with patch('identity_video_decode.ExactFrameReader')as reader,patch('identity_motion_zones.permits',return_value=True):
   reader.return_value.read.side_effect=lambda at:frames[at]
   result=collect('copy.mp4',tracks,models,lambda j:dict(person_veto=False),data)
  self.assertGreater(result['observations'],0);self.assertLessEqual(result['observations'],32);self.assertLessEqual(result['frames'],34)
  self.assertTrue(all(r['confidence']<.35 and r['detector_model']=='motion-foreground-location-v1'for r in data['proposals']))
  for at,image in frames.items():np.testing.assert_array_equal(image,originals[at])
