import unittest
from animal_review_routes import separated,occlusion_gap
from animal_vector_links import observed_compatible
class ObservedSeparationTests(unittest.TestCase):
 def history(self,box):return {0:dict(box=box),30:dict(box=box)}
 def test_extrapolated_background_box_is_not_a_second_observed_animal(self):
  left=({'seed':0,'detector':True,'observed_boxes':{0:[0,0,20,20]}},self.history([0,0,20,20]));right=({'seed':30,'detector':True,'observed_boxes':{30:[100,100,120,120]}},self.history([100,100,120,120]));self.assertFalse(separated(left,right))
 def test_two_observed_animals_still_veto_join(self):
  left=({'seed':0,'detector':True,'observed_boxes':{0:[0,0,20,20]}},self.history([0,0,20,20]));right=({'seed':30,'detector':True,'observed_boxes':{0:[100,100,120,120]}},self.history([100,100,120,120]));self.assertTrue(separated(left,right))
 def test_sequential_box_ids_are_compatible_but_simultaneous_animals_are_not(self):
  self.assertTrue(observed_compatible([1],2,{'observed_paths':{1:{0:[0,0,20,20]},2:{30:[0,0,20,20]}}}))
  self.assertFalse(observed_compatible([1],2,{'observed_paths':{1:{0:[0,0,20,20]},2:{0:[100,100,120,120]}}}))
 def test_two_stationary_background_clouds_do_not_join(self):
  a={i:dict(box=[0,0,20,20])for i in range(40)};b={i:dict(box=[0,0,20,20])for i in range(50,90)};self.assertFalse(occlusion_gap(a,b,30))
 def test_excessive_gap_does_not_join(self):
  a={i:dict(box=[i,0,i+20,20])for i in range(40)};b={i:dict(box=[i,0,i+20,20])for i in range(100,140)};self.assertFalse(occlusion_gap(a,b,30))
