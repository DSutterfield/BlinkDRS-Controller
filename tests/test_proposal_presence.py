import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import cv2,numpy as np
from route_proposal_presence import rejection
from cat_proposals import MODEL_SHA256

class PresenceTests(unittest.TestCase):
 def setUp(self):
  self.detector=SimpleNamespace(version='yolo11s-cat-onnx-v1:'+MODEL_SHA256,people=['original'],detect=Mock(return_value=[]))
  self.models=SimpleNamespace(cv2=cv2,cat_proposal_detector=self.detector)
  self.jpegs=[cv2.imencode('.jpg',np.full((70,80,3),v,np.uint8))[1].tobytes()for v in(20,100)]
  self.track=dict(key='1:Cat:[0,0,80,70]',subject_type='Cat',crop_jpeg=self.jpegs[0],crop_seconds=0,views=[dict(crop_jpeg=self.jpegs[1],seconds=1)])
  self.answer=dict(quality_score=1.,person_veto=False,type_ranks=[dict(subject_type=k,score=s,independent_similarities=[.55,.52])for k,s in(('Dog',.6),('Cat',.3),('Person',.1))])
  self.presence=lambda _:self.answer
 def test_two_contradicted_clear_views_and_no_animal_can_reject(self):
  result=rejection(self.track,self.models,self.presence);self.assertEqual(result['checked_views'],2);self.assertEqual(self.detector.detect.call_count,2);self.assertEqual(self.detector.people,['original'])
 def test_one_animal_result_protects_entire_proposal(self):
  self.detector.detect.side_effect=[[],[dict(subject_type='Cat',confidence=.11)]]
  self.assertIsNone(rejection(self.track,self.models,self.presence))
 def test_human_and_identity_decisions_are_protected(self):
  for field,value in(('confirmed',True),('analysis_excluded',True),('identity_id',7)):
   self.assertIsNone(rejection(dict(self.track,**{field:value}),self.models,self.presence))
  self.detector.detect.assert_not_called()
 def test_stationary_clear_cat_or_mistyped_dog_is_not_rejected(self):
  for kind in('Cat','Dog'):
   answer=dict(self.answer,type_ranks=[dict(subject_type=kind,score=.85,independent_similarities=[.8,.7]),dict(subject_type='Dog'if kind=='Cat'else'Cat',score=.1,independent_similarities=[.1,.1]),dict(subject_type='Person',score=.05,independent_similarities=[.1,.1])])
   self.assertIsNone(rejection(self.track,self.models,lambda _:answer))
  self.detector.detect.assert_not_called()
 def test_single_duplicate_or_adjacent_views_are_not_enough(self):
  for changes in(dict(views=[]),dict(views=[dict(crop_jpeg=self.jpegs[0],seconds=1)]),dict(views=[dict(crop_jpeg=self.jpegs[1],seconds=.1)])):
   self.assertIsNone(rejection(dict(self.track,**changes),self.models,self.presence))
 def test_missing_quality_or_type_evidence_retains(self):
  for answer in(dict(self.answer,quality_score=.1),dict(self.answer,type_ranks=[]),dict(self.answer,person_veto=True)):
   self.assertIsNone(rejection(self.track,self.models,lambda _:answer))
 def test_detector_version_is_pinned_and_failure_propagates(self):
  self.detector.version='other';self.assertIsNone(rejection(self.track,self.models,self.presence))
  self.detector.version='yolo11s-cat-onnx-v1:'+MODEL_SHA256;self.detector.detect.side_effect=RuntimeError('fault')
  with self.assertRaises(RuntimeError):rejection(self.track,self.models,self.presence)
  self.assertEqual(self.detector.people,['original'])
 def test_cancellation_propagates(self):
  def cancel():raise RuntimeError('cancel')
  with self.assertRaisesRegex(RuntimeError,'cancel'):rejection(self.track,self.models,self.presence,cancel)
