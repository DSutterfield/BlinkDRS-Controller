import unittest,os,sys,json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,cv2
from route_oriented_locations import guides,collect,typed_components,window,FLAG

class OrientedLocations(unittest.TestCase):
 def setUp(self):
  self.image=np.full((320,512,3),210,np.uint8);self.image[80:144,96:160]=15
 def test_dark_shape_is_only_a_search_guide(self):
  out=guides(self.image,[],30,None,cv2);self.assertTrue(out)
  self.assertTrue(all(set(r)=={'box','score','center'}for r in out))
 def test_known_source_and_masked_camera_zone_suppress_guides(self):
  box=[96,80,160,144];t=dict(crop_seconds=0.,first_seen_seconds=0.,last_seen_seconds=0.,review_crop_box=box,first_box=box,box=box)
  self.assertEqual(guides(self.image,[t],30,None,cv2),[])
  self.assertEqual(guides(self.image,[],30,SimpleNamespace(allows=lambda *_:False),cv2),[])
 def test_thin_dark_wires_do_not_supply_a_compact_body_guide(self):
  im=np.full_like(self.image,210);im[:,100:102]=0
  self.assertEqual(guides(im,[],30,None,cv2),[])
 def test_search_window_rounding_and_edges_are_portable(self):
  self.assertEqual(window([448,384],192,1920,1080),(384,320,192))
  self.assertEqual(window([1,1],192,512,320),(0,0,192))
  self.assertEqual(window([511,319],384,512,320),(192,0,320))
 def run_collect(self,confidence=.34,box=None,budget=None):
  image=self.image
  class Reader:
   def __init__(self,*_):self.closed=False
   def read(self,at):return image
   def close(self):self.closed=True
  class Detector:
   people=['original'];pet_support=.2
   def detect(self,view):
    self.people=['changed'];self.pet_support=.9
    return [dict(subject_type='Dog',confidence=confidence,box=box or[64,64,96,96],detector_model='test')]
  detector=Detector();models=SimpleNamespace(cv2=cv2,cat_proposal_detector=detector);data=dict(fps=30,count=150,proposals=[])
  with patch.dict(os.environ,{FLAG:'1'}),patch('identity_video_decode.ExactFrameReader',Reader),patch('portable_video.plan_frames'):
   if budget is None:out=collect('copy',[],models,data,presence=lambda _: {})
   else:
    with patch('route_oriented_locations.time.monotonic',side_effect=budget):out=collect('copy',[],models,data,presence=lambda _: {})
  self.assertEqual(detector.people,['original']);self.assertEqual(detector.pet_support,.2)
  return out,data
 def test_shapes_and_weak_cnn_scores_cannot_create_observations(self):
  out,data=self.run_collect();self.assertGreater(out['inference_calls'],0);self.assertEqual(out['observations'],0);self.assertEqual(data['proposals'],[])
 def test_reflected_border_cannot_become_an_animal_location(self):
  out,data=self.run_collect(.9,[-50,-50,-10,-10]);self.assertEqual(data['proposals'],[])
 def test_budget_discards_partial_search_and_restores_model_state(self):
  out,data=self.run_collect(.9,budget=[0.,1.,91.]);self.assertIn('abstained',out);self.assertEqual(data['proposals'],[])
 def test_disabled_feature_performs_no_reader_or_model_work(self):
  with patch.dict(os.environ,{FLAG:'0'}),patch('identity_video_decode.ExactFrameReader',side_effect=AssertionError('Unexpected reader')):
   self.assertTrue(collect('copy',[],None,{})['disabled'])
 def test_configuration_cannot_enable_the_three_excluded_features(self):
  from pc_helper_background import route_environment
  from pc_helper_route_transfer import CONTRACT
  env=route_environment(dict(route_review_pilot=True,contract=CONTRACT,route_oriented_locations=True))
  self.assertEqual(env[FLAG],'1');self.assertEqual(env['BLINK_POSSIBLE_ID_ZOOM'],'0');self.assertEqual(env['BLINK_MOTION_PRESENCE_DISCOVERY'],'0')
  with self.assertRaises(ValueError):route_environment(dict(route_review_pilot=True,contract=CONTRACT,route_oriented_locations='1'))
 def test_repeating_unknown_type_cannot_create_a_new_card(self):
  rows=[dict(frame=at,box=[96,80,160,144],confidence=.4)for at in(30,60)]
  with patch('route_species.resolve',return_value=('Unknown',{})):
   self.assertEqual(typed_components(rows,{at:self.image for at in(30,60)},lambda _:{},cv2,30)[0],[])
 def test_type_scoring_stops_at_first_clear_original_view(self):
  rows=[dict(frame=at,box=[96,80,160,144],confidence=.4)for at in(30,60)]
  with patch('route_species.resolve',side_effect=[('Cat',{}),AssertionError('Type rescored after acceptance')])as score:
   out,audit=typed_components(rows,{at:self.image for at in(30,60)},lambda _:{},cv2,30)
   self.assertEqual(out,rows);self.assertEqual(score.call_count,1);self.assertTrue(audit[0]['scoring_stopped'])
 def test_separate_simultaneous_bodies_cannot_supply_each_others_repeat(self):
  rows=[dict(frame=30,box=box,confidence=.9)for box in([0,0,50,50],[200,0,250,50])]
  with patch('route_species.resolve',side_effect=AssertionError('No repeated body')):
   self.assertEqual(typed_components(rows,{30:self.image},lambda _:{},cv2,30)[0],[])

if __name__=='__main__':unittest.main()
