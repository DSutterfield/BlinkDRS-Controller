import unittest
from copy import deepcopy
from path_type_support import resolve,screen_unsupported,supported_type
def track(key='a',kind='Unknown'):
 return dict(key=key,subject_type=kind,first_seen_seconds=0,last_seen_seconds=0,crop_seconds=0,box=[0,0,100,100],review_crop_box=[0,0,100,100],confidence=.5,embedding=[1],quality_score=1,views=[])
def candidate(kind='Dog'):
 return dict(track('detail',kind),resolved_type=kind,confidence=.9,quality_score=1)
def absent(t):return [dict(subject_type=k,score=s,independent_similarities=[.2,.1])for k,s in(('Person',.8),('Cat',.1),('Dog',.1))]
class PathTypeSupport(unittest.TestCase):
 def test_two_detectors_and_reference_support_can_type_unresolved_view(self):
  from cat_proposals import MODEL_SHA256
  c=dict(candidate('Cat'),resolved_type=None,crop_seconds=0)
  ranks=[dict(subject_type=k,score=s,independent_similarities=[.7,.6])for k,s in(('Cat',.6),('Dog',.35),('Person',.05))]
  p=dict(frame=0,box=[0,0,100,100],subject_type='Cat',confidence=.7,detector_model='yolo11s-cat-onnx-v1:'+MODEL_SHA256)
  self.assertEqual(supported_type(c,dict(fps=30,proposals=[p]),ranks)[0],'Cat')
  self.assertIsNone(supported_type(c,dict(fps=30,proposals=[]),ranks))
 def test_same_frame_contrary_detector_prevents_weak_type_acceptance(self):
  from cat_proposals import MODEL_SHA256
  c=dict(candidate('Cat'),resolved_type=None,crop_seconds=0)
  ranks=[dict(subject_type=k,score=s,independent_similarities=[.7,.6])for k,s in(('Cat',.6),('Dog',.35),('Person',.05))]
  p=dict(frame=0,box=[0,0,100,100],subject_type='Dog',confidence=.9,detector_model='yolo11s-cat-onnx-v1:'+MODEL_SHA256)
  self.assertIsNone(supported_type(c,dict(fps=30,proposals=[p]),ranks))
 def test_unique_clear_view_types_existing_path_only(self):
  g=[[track()],[dict(track('b'),review_crop_box=[300,0,400,100])]];resolve(g,[candidate()],dict(fps=30,proposals=[]),absent);self.assertEqual([a[0]['subject_type']for a in g],['Dog','Unknown']);self.assertEqual(len(g),2)
 def test_crossing_owners_abstain(self):
  g=[[track()],[track('b')]];resolve(g,[candidate()],dict(fps=30,proposals=[]),absent);self.assertTrue(all(a[0]['subject_type']=='Unknown'for a in g))
 def test_conflicting_clear_views_abstain(self):
  g=[[track()]];resolve(g,[candidate('Cat'),candidate('Dog')],dict(fps=30,proposals=[]),absent);self.assertEqual(g[0][0]['subject_type'],'Unknown')
 def test_known_type_and_human_decisions_are_preserved(self):
  for extra in(dict(subject_type='Cat'),dict(confirmed=True),dict(identity_id=4),dict(analysis_excluded=True)):
   t=dict(track(),**extra);before=deepcopy(t);resolve([[t]],[candidate()],dict(fps=30,proposals=[]),absent);self.assertEqual(t,before)
 def test_unsupported_singleton_is_removed(self):
  self.assertEqual(screen_unsupported([track()],[],dict(fps=30,proposals=[]),absent)[1],['a'])
 def test_protected_or_missing_or_animal_evidence_is_retained(self):
  for extra in(dict(confirmed=True),dict(identity_id=4),dict(analysis_excluded=True),dict(_review_link_keys=['a','b']),dict(embedding=None),dict(subject_type='Cat'),dict(confidence=.9)):
   t=dict(track(),**extra);self.assertEqual(screen_unsupported([t],[],dict(fps=30,proposals=[]),absent)[0],[t])
  def animal(t):
   r=absent(t);r[1]['independent_similarities']=[.7,.6];return r
  self.assertEqual(screen_unsupported([track()],[],dict(fps=30,proposals=[]),animal)[1],[])
 def test_independent_detector_or_later_frame_keeps_card(self):
  for p in(dict(frame=1,detector_model='ssdlite-coco:fixture'),dict(frame=0,detector_model='other-model')):
   p.update(box=[0,0,100,100],confidence=.7,subject_type='Cat');self.assertEqual(screen_unsupported([track()],[],dict(fps=30,proposals=[p]),absent)[1],[])
