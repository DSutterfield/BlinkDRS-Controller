import copy,unittest
from types import SimpleNamespace
from unittest.mock import Mock

class UnavailablePresenceTests(unittest.TestCase):
 def proof(self):
  from portable_video import RENDERING
  return dict(native=[],data=dict(fps=15.,count=15,proposals=[]),presence={'a'*64:dict(embedding=None,embedding_model=None,quality_score=0.)},model='dinov2-small-cls-v1:test',rendering=RENDERING)
 def test_low_detail_is_unavailable_not_a_whole_clip_failure(self):
  from pc_helper_route_transfer import validate_evidence
  self.assertEqual(validate_evidence(self.proof()),[])
 def test_unavailable_does_not_accept_a_model_or_high_quality_claim(self):
  from pc_helper_route_transfer import validate_evidence
  for change in (dict(embedding_model='dinov2-small-cls-v1:other'),dict(quality_score=.8),dict(quality_score=float('nan'))):
   p=self.proof();p['presence']['a'*64].update(change)
   with self.subTest(change=change),self.assertRaises(ValueError):validate_evidence(p)
 def test_non_null_features_keep_model_and_dimension_guards(self):
  from pc_helper_route_transfer import validate_evidence
  for change in (dict(embedding=[1.,0.],embedding_model='dinov2-small-cls-v1:test'),dict(embedding=[1.]+[0.]*383,embedding_model='dinov2-small-cls-v1:other')):
   p=self.proof();p['presence']['a'*64].update(change)
   with self.assertRaises(ValueError):validate_evidence(p)
 def test_unavailable_features_cannot_support_an_animal_or_veto_a_person(self):
  from subject_type_check import rank_types
  self.assertEqual(rank_types([],None,None),[])

class SmallCatGeometryTests(unittest.TestCase):
 def test_enrichment_retains_the_actual_canonical_source_box(self):
  from cat_review_small import enrich
  model=SimpleNamespace(cv2=SimpleNamespace(IMREAD_COLOR=1,imdecode=Mock(return_value=object())),review_embedding=Mock(return_value=([1.,0.],'dinov2-small-cls-v1:test',.8)))
  t=dict(subject_type='Cat',embedding=None,first_seen_seconds=1.,crop_seconds=1.5,crop_jpeg=b'\xff\xd8x\xff\xd9',review_crop_box=[10,20,30,40],views=[])
  self.assertIs(enrich([t],model)[0],t)
  v=t['views'][0];self.assertEqual(v['box'],[10,20,30,40]);self.assertEqual(v['seconds'],1.5);self.assertEqual(v['crop_jpeg'],t['crop_jpeg'])

class SlowMotionHandoffTests(unittest.TestCase):
 def history(self,frames,x):return {i:dict(box=[x,0,x+40,40])for i in frames}
 def test_stationary_points_alone_do_not_prove_a_gap_handoff(self):
  from animal_review_routes import short_gap
  self.assertFalse(short_gap(self.history(range(4),0),self.history(range(6,10),1),30))
 def test_slow_handoff_cannot_jump_to_another_body(self):
  from animal_review_routes import short_gap
  self.assertFalse(short_gap(self.history(range(4),0),self.history(range(6,10),12),30))
 def test_missing_points_cannot_bridge_an_unbounded_gap(self):
  from animal_review_routes import short_gap
  self.assertFalse(short_gap(self.history(range(4),0),self.history(range(30,34),0),30))

if __name__=='__main__':unittest.main()
