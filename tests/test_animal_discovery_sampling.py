import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from animal_route_runtime import collect
from animal_review_routes import ISSUER,Certificate,signature,valid,MAX_MEMBERS

class DiscoverySamplingTests(unittest.TestCase):
 def test_doorway_birth_gets_followup_original_pixel_detections(self):
  # Target is entirely above the old floor tile at y540, and moves between
  # discovery samples. No source crop/identity or manually supplied box exists.
  class Reader:
   def __init__(self,*args):self.capture=SimpleNamespace(get=lambda key:4 if key==1 else 9)
   def read(self,i):
    im=np.zeros((1080,1280,3),np.uint8);im[430:470,650+i*8:690+i*8]=255;return im
   def close(self):pass
  class Detector:
   def detect(self,im):
    y,x=np.where(im[:,:,0]>0)
    return [] if not len(x) else [dict(subject_type='Dog',confidence=.8,box=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)])]
  model=SimpleNamespace(cv2=SimpleNamespace(CAP_PROP_FPS=1,CAP_PROP_FRAME_COUNT=2),cat_proposal_detector=Detector())
  with patch('identity_video_decode.ExactFrameReader',Reader),patch('identity_motion_zones.permits',return_value=True):
   data,_=collect('original.mp4',[],model,lambda _:dict(person_veto=False))
  frames={r['frame'] for r in data['proposals'] if r['confidence']>=.35}
  self.assertIn(0,frames);self.assertIn(1,frames);self.assertIn(3,frames)
  self.assertTrue(all(430<=r['box'][1]<470 for r in data['proposals']))

class LargerRouteTests(unittest.TestCase):
 def test_nine_members_require_same_bound_capability_and_keep_limit(self):
  def members(n):
   rows=[dict(key=str(i),subject_type='Unknown',crop_seconds=float(i),first_seen_seconds=float(i),last_seen_seconds=float(i),first_box=[1,1,5,5],box=[1,1,5,5],review_crop_box=[1,1,5,5],crop_jpeg=str(i).encode(),views=[]) for i in range(n)]
   c=Certificate(ISSUER,tuple(sorted(signature(t) for t in rows)),'video')
   for t in rows:t['_animal_route_certificate']=c
   return rows
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
   rows=members(9);self.assertTrue(valid(rows));rows[0]['crop_jpeg']=b'changed';self.assertFalse(valid(rows))
   self.assertFalse(valid(members(MAX_MEMBERS+1)))



class EndpointOwnershipTests(unittest.TestCase):
 def source(self,key,at,box,vector):
  return dict(key=key,crop_seconds=at,first_seen_seconds=at,last_seen_seconds=at,review_crop_box=box,first_box=box,box=box,views=[],embedding=vector,embedding_model='dinov2-small-cls-v1:test')
 def test_clear_endpoint_corrects_drift_without_joining_the_other_animal(self):
  from animal_review_routes import endpoint_owners
  a=self.source('a',0,[0,0,100,100],[1.,0.]);other=self.source('other',0,[300,0,400,100],[0.,1.]);b=self.source('b',1,[80,0,180,100],[1.,0.])
  owners,links=endpoint_owners([a,other,b],{'a':0,'other':1,'b':1},10)
  self.assertEqual(owners,{'a':0,'other':1,'b':0});self.assertEqual(len(links),1)
  b['embedding']=[1.,1.]
  owners,links=endpoint_owners([a,other,b],{'a':0,'other':1,'b':1},10)
  self.assertEqual(owners['b'],1);self.assertEqual(links,[])
 def test_simultaneous_separation_still_vetoes_endpoint_reassignment(self):
  from animal_review_routes import endpoint_owners
  a=self.source('a',0,[0,0,100,100],[1.,0.]);other=self.source('other',0,[300,0,400,100],[0.,1.]);b=self.source('b',1,[80,0,180,100],[1.,0.]);d=self.source('d',1,[400,0,500,100],[0.,1.])
  owners,links=endpoint_owners([a,other,b,d],{'a':0,'other':1,'b':1,'d':0},10)
  self.assertEqual(owners['b'],1)
 def test_fresh_other_path_is_not_inherited_from_a_drifted_point_component(self):
  from animal_vector_links import refine
  a=self.source('a',0,[0,0,100,100],[1.,0.]);b=self.source('b',1,[80,0,180,100],[1.,0.]);c=self.source('c',1,[300,0,400,100],[0.,1.])
  proposals=[dict(frame=i,box=[i*8,0,i*8+100,100],confidence=.9,subject_type='Dog') for i in (0,5,10)]
  proposals += [dict(frame=i,box=[300,0,400,100],confidence=.9,subject_type='Dog') for i in (0,5,10)]
  owners,_=refine(dict(fps=10,proposals=proposals),[a,b,c],{'a':0,'b':0,'c':0})
  self.assertEqual(owners['a'],owners['b']);self.assertNotEqual(owners['a'],owners['c'])

class ComponentHandoffTests(unittest.TestCase):
 source=EndpointOwnershipTests.source
 def test_clear_component_view_can_bridge_a_weak_boundary(self):
  from animal_review_routes import component_handoffs
  first=self.source('first',0,[0,0,100,100],[1.,0.]);weak=self.source('weak',1,[30,0,130,100],[0.,1.]);other=self.source('other',0,[300,0,400,100],[0.,1.]);last=self.source('last',2,[100,0,200,100],[1.,0.])
  owners={'first':0,'weak':0,'other':1,'last':2}
  out,links=component_handoffs([first,weak,other,last],owners,10)
  self.assertEqual(out['first'],out['last']);self.assertNotEqual(out['first'],out['other']);self.assertEqual(len(links),1)
  last['embedding']=[1.,1.]
  out,links=component_handoffs([first,weak,other,last],owners,10)
  self.assertEqual(out,owners);self.assertEqual(links,[])
 def test_short_geometry_does_not_override_simultaneous_separation(self):
  from animal_review_routes import component_handoffs
  first=self.source('first',0,[0,0,100,100],[1.,0.]);other=self.source('other',0,[300,0,400,100],[0.,1.]);last=self.source('last',1,[50,0,150,100],[1.,0.]);separate=self.source('separate',0,[400,0,500,100],[1.,0.])
  owners={'first':0,'other':1,'last':2,'separate':2};out,links=component_handoffs([first,other,last,separate],owners,10)
  self.assertEqual(out,owners);self.assertEqual(links,[])


class BodyPartAssociationTests(unittest.TestCase):
 def test_contained_body_growth_does_not_create_a_second_animal(self):
  from animal_vector_links import refine
  source=EndpointOwnershipTests.source
  a=source(self,'a',0,[0,0,100,100],[1.,0.]);b=source(self,'b',1,[0,0,160,170],[1.,0.])
  a['confidence']=b['confidence']=.95
  proposals=[dict(frame=i,box=box,confidence=.8,subject_type='Dog') for i,box in ((0,[0,0,100,100]),(5,[0,0,160,170]),(10,[0,0,160,170]))]
  out,_=refine(dict(fps=10,proposals=proposals),[a,b],{'a':0,'b':None})
  self.assertEqual(out['a'],out['b'])
 def test_part_mode_does_not_accept_an_uncontained_size_jump(self):
  from cat_vector_tracker import cost
  path=dict(seen=0,box=[0,0,100,100],velocity=np.zeros(2))
  self.assertIsNone(cost(path,dict(box=[-40,-40,60,260]),.5,True))

class ElapsedMotionTests(unittest.TestCase):
 def test_one_frame_cannot_jump_to_an_uncontained_neighbor(self):
  from cat_vector_tracker import cost
  path=dict(seen=0,box=[0,0,100,100],velocity=np.zeros(2))
  neighbor=dict(box=[0,80,100,180])
  self.assertIsNone(cost(path,neighbor,1/30,True))
  self.assertIsNotNone(cost(path,neighbor,.5,True))

class NewAnimalHandoffTests(unittest.TestCase):
 def test_new_discovery_without_native_members_is_preserved(self):
  from animal_review_routes import component_handoffs
  source=EndpointOwnershipTests.source
  a=source(self,'a',0,[0,0,100,100],[1.,0.]);owners={'a':0,'new-discovery':1}
  out,links=component_handoffs([a],owners,10)
  self.assertEqual(out,owners);self.assertEqual(links,[])

class MergedProposalTests(unittest.TestCase):
 def test_extra_merged_box_cannot_erase_two_separate_fresh_animals(self):
  from cat_vector_tracker import follow
  source=EndpointOwnershipTests.source
  a=source(self,'a',0,[0,0,100,100],[1.,0.]);b=source(self,'b',0,[0,200,100,300],[0.,1.]);native=[a,b]
  def d(box,confidence=.8):return dict(box=box,confidence=confidence,subject_type='Cat',fresh=True)
  separate=[d(a['box']),d(b['box'])];merged=d([-10,-10,110,310],.99)
  paths,_=follow(dict(fps=10,rows={0:separate,5:[merged]+separate}),native,native=native,allow_parts=True)
  self.assertEqual(len(paths),2);self.assertTrue(all(p['history'][5]['observed'] and not p['history'][5]['ambiguous'] for p in paths))
  paths,_=follow(dict(fps=10,rows={0:separate,5:[merged]}),native,native=native,allow_parts=True)
  self.assertEqual(len(paths),2);self.assertTrue(all(not p['history'][5]['observed'] and p['history'][5]['ambiguous'] for p in paths))

class ObservationOrderTests(unittest.TestCase):
 def test_duplicate_views_are_equivalent_but_animal_permutations_are_not(self):
  from cat_vector_tracker import same_observation_order
  boxes=[dict(box=[0,0,100,100]),dict(box=[10,0,110,100]),dict(box=[0,200,100,300])]
  self.assertTrue(same_observation_order((0,2),(1,2),boxes))
  self.assertFalse(same_observation_order((0,1),(1,0),boxes))
  self.assertTrue(same_observation_order((0,2),(None,2),boxes))
  self.assertFalse(same_observation_order((0,None),(None,0),boxes))

class EndpointContinuityTests(unittest.TestCase):
 source=EndpointOwnershipTests.source
 def fixture(self):
  a=self.source('a',0,[0,0,100,100],[1.,0.]);other=self.source('other',0,[300,0,400,100],[0.,1.]);b=self.source('b',1,[80,0,180,100],[1.,0.]);weak=self.source('weak',.8,[60,0,160,100],[0.,1.])
  return [a,other,b,weak],{'a':0,'other':1,'b':1,'weak':1},{'a':[0,4],'other':[9],'b':[4],'weak':[4]}
 def test_endpoint_preserves_same_unambiguous_observed_sibling(self):
  from animal_review_routes import endpoint_owners
  rows,owners,paths=self.fixture();out,links=endpoint_owners(rows,owners,10,source_paths=paths)
  self.assertEqual(out,{'a':0,'other':1,'b':0,'weak':0});self.assertEqual(links[0]['continuity_members'],['b','weak'])
 def test_ambiguous_or_other_fresh_path_is_not_pulled_in(self):
  from animal_review_routes import endpoint_owners
  for weak in ([4,5],[8],[]):
   rows,owners,paths=self.fixture();paths['weak']=weak;out,_=endpoint_owners(rows,owners,10,source_paths=paths)
   self.assertEqual(out['b'],0);self.assertEqual(out['weak'],1);self.assertEqual(out['other'],1)
 def test_simultaneously_separate_sibling_vetoes_whole_move(self):
  from animal_review_routes import endpoint_owners
  rows,owners,paths=self.fixture();rows[-1]=self.source('weak',0,[400,0,500,100],[0.,1.]);out,_=endpoint_owners(rows,owners,10,source_paths=paths)
  self.assertEqual(out,owners)
 def test_competing_endpoint_prevents_move(self):
  from animal_review_routes import endpoint_owners
  rows,owners,paths=self.fixture();c=self.source('c',1.1,[90,0,190,100],[1.,0.]);rows.append(c);owners['c']=3;paths['c']=[5]
  out,_=endpoint_owners(rows,owners,10,source_paths=paths);self.assertEqual(out,owners)

class RecoveryViewTests(unittest.TestCase):
 def fixture(self):
  import cv2
  rows=[dict(frame=i,box=[0,0,10,10],confidence=1.-i*.05) for i in range(5)]
  frames={i:np.full((12,12,3),i*20,np.uint8) for i in range(5)}
  return cv2,rows,frames
 def test_tries_clearer_original_view_then_stops_after_acceptance(self):
  from animal_review_routes import recovery_view
  cv2,rows,frames=self.fixture();calls=[]
  def check(jpeg):calls.append(jpeg);return dict(person_veto=False,animal_supported=len(calls)==2)
  selected=recovery_view(rows,frames,check,cv2);self.assertEqual(selected[0]['frame'],1);self.assertEqual(len(calls),2)
 def test_strong_person_veto_cannot_be_outvoted(self):
  from animal_review_routes import recovery_view
  cv2,rows,frames=self.fixture();calls=[]
  def check(jpeg):calls.append(jpeg);return dict(person_veto=True,animal_supported=False)
  self.assertIsNone(recovery_view(rows,frames,check,cv2));self.assertEqual(len(calls),1)
 def test_weak_views_never_vote_into_acceptance_and_limit_is_three(self):
  from animal_review_routes import recovery_view
  cv2,rows,frames=self.fixture();calls=[]
  def check(jpeg):calls.append(jpeg);return dict(person_veto=False,animal_supported=False)
  self.assertIsNone(recovery_view(rows,frames,check,cv2));self.assertEqual(len(calls),3)
 def test_duplicate_frames_do_not_consume_distinct_view_attempts(self):
  from animal_review_routes import recovery_view
  cv2,rows,frames=self.fixture();rows.insert(1,dict(rows[0],confidence=.99));calls=[]
  def check(jpeg):calls.append(jpeg);return dict(person_veto=False,animal_supported=len(calls)==2)
  selected=recovery_view(rows,frames,check,cv2);self.assertEqual(selected[0]['frame'],1);self.assertEqual(len(calls),2)
