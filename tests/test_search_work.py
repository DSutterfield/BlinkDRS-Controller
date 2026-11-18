import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from person_animal_correction import correct
from route_bridge_search import observed_guides

class SearchWork(unittest.TestCase):
 def person(self,proposals,local=None,face=None):
  calls=[]
  def detect(frame):calls.append(frame.shape);return local or []
  return SimpleNamespace(models=SimpleNamespace(type_references=[],embedding=lambda *args:(face,None,1)),animal_type_embedding=lambda image:([1.],None,1.),scene_proposals=proposals,proposal_detector=SimpleNamespace(detect=detect),checkpoint=lambda:None),calls
 def run_person(self,scene):
  ranks=[dict(subject_type='Dog',score=.9,independent_similarities=[.8,.7]),dict(subject_type='Cat',score=.05),dict(subject_type='Person',score=.05)]
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('person_animal_correction.rank_types',return_value=ranks):return correct(scene,np.zeros((512,512,3),np.uint8),[dict(subject_type='Person',box=[100,100,200,200],confidence=.9)])
 def test_existing_body_needs_no_duplicate_views(self):
  s,c=self.person([dict(subject_type='Dog',confidence=.9,box=[100,100,200,200])]);self.assertEqual(self.run_person(s)[0]['subject_type'],'Dog');self.assertEqual(c,[])
 def test_first_sufficient_local_view_stops_search(self):
  s,c=self.person([],local=[dict(subject_type='Dog',confidence=.9,box=[78,78,178,178])]);self.assertEqual(self.run_person(s)[0]['subject_type'],'Dog');self.assertEqual(len(c),1)
 def test_face_veto_is_preserved(self):
  s,c=self.person([dict(subject_type='Dog',confidence=.9,box=[100,100,200,200])],face=[1.]);self.assertEqual(self.run_person(s)[0]['subject_type'],'Person');self.assertEqual(c,[])
 def test_unconfirmed_body_keeps_person(self):
  s,c=self.person([]);self.assertEqual(self.run_person(s)[0]['subject_type'],'Person');self.assertEqual(len(c),2)
 def track(self,**kw):return dict(dict(key='a',subject_type='Dog',crop_seconds=0,review_crop_box=[100,100,200,200],views=[],first_seen_seconds=0,last_seen_seconds=10),**kw)
 def observation(self,**kw):return dict(dict(frame=50,subject_type='Dog',confidence=.9,box=[100,100,200,200],proposal_source='observed-body'),**kw)
 def test_real_intermediate_detections_cover_saved_photo_gaps(self):self.assertEqual(observed_guides([self.track()],[self.observation()],10),{50:[[100,100,200,200]]})
 def test_wrong_type_or_location_never_covers_gap(self):
  for p in(self.observation(subject_type='Cat'),self.observation(box=[400,400,500,500]),self.observation(confidence=.54)):
   self.assertEqual(observed_guides([self.track()],[p],10),{})
 def test_lifetime_and_unknown_native_are_not_assumed(self):
  for t in(self.track(last_seen_seconds=2),self.track(subject_type='Unknown')):self.assertEqual(observed_guides([t],[self.observation()],10),{})
