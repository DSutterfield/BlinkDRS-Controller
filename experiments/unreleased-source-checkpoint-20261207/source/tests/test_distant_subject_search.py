from pathlib import Path
import sys,os,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from distant_subject_search import tiny_detector_kind,unique,groups,small_type,collect,source_schedule,validate_sources,local_people,body_box,source_flow,source_chain,carry_regions,BODY,SOURCE
from cat_proposals import MODEL_SHA256
from unittest.mock import patch

def rows(kind='Dog'):
 return[dict(subject_type=kind,confidence=s,frame=f,box=[10,10,34,34],body=[10,10,34,34],detector_model='yolo11s-cat-onnx-v1:'+MODEL_SHA256,proposal_source=SOURCE)for f,s in[(0,.50),(7,.56),(15,.46)]]

class DistantTests(unittest.TestCase):
 def cheap_search(self,*,large=False,pet=0,person=0,duplicate=False):
  import cv2,numpy as np
  import distant_subject_search as module
  class Reader:
   def plan_frames(self,values):self.required=set(values)
   def read(self,at):
    self.assert_required(at);return np.zeros((512,512,3),np.uint8)
   def assert_required(self,at):assert at in self.required
   def close(self):pass
  class Detector:
   people=[];pet_support=pet;person_support=person
   def detect(self,view):return[]
  class Models:
   motion_zones=None;cat_proposal_detector=Detector()
  model=Models();model.cv2=cv2;g=dict(box=[10,10,50,60]if large else[10,10,20,20],center=[30,35]if large else[15,15],pixels=500 if large else 64,score=100)
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'),patch('identity_video_decode.ExactFrameReader',return_value=Reader()),patch.object(module,'components',return_value=[g,g]if duplicate else[g]):
   out,audit=collect(None,[],model,dict(fps=30,count=30,proposals=[]),lambda _:self.fail('No body may be published'))
  self.assertEqual(out,[]);return audit
 def test_small_empty_guides_use_one_view(self):
  a=self.cheap_search();self.assertEqual(a['inference_calls'],a['automatic_guide_frames'])
 def test_body_guides_keep_complete_search(self):
  a=self.cheap_search(large=True);self.assertEqual(a['inference_calls'],9*a['automatic_guide_frames'])
 def test_weak_animal_or_person_support_restores_complete_search(self):
  for options in(dict(pet=.006),dict(person=.3)):
   a=self.cheap_search(**options);self.assertEqual(a['inference_calls'],9*a['automatic_guide_frames'])
 def test_exact_duplicate_views_do_not_repeat_neural_work(self):
  a=self.cheap_search(duplicate=True);self.assertEqual(a['inference_calls'],a['automatic_guide_frames']);self.assertGreater(a['cache_hits'],0)
 def test_recent_body_guides_are_bounded_detector_views_only(self):
  guides=[dict(box=[10,10,70,110],center=[40,60]),dict(box=[10,10,70,110],center=[40,60]),dict(box=[500,20,560,120],center=[530,70]),dict(box=[700,20,760,120],center=[730,70])]
  self.assertEqual(carry_regions(guides,800,600),[[0,0,320,320],[370,0,690,320]])
  self.assertEqual(carry_regions([dict(box=[0,0,10,10],center=[5,5])],800,600),[])
 def test_new_search_is_opt_in_and_does_not_enable_excluded_features(self):
  from pc_helper_background import route_environment
  from pc_helper_route_transfer import CONTRACT
  config=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(config)['BLINK_DISTANT_SUBJECT_SEARCH'],'0')
  environment=route_environment(dict(config,distant_subject_search=True))
  self.assertEqual(environment['BLINK_DISTANT_SUBJECT_SEARCH'],'1');self.assertEqual(environment['BLINK_MOTION_PRESENCE_DISCOVERY'],'0')
  self.assertEqual(environment.get('BLINK_POSSIBLE_ID_ZOOM','0'),'0');self.assertEqual(environment.get('BLINK_SHADOW_ADJUSTMENT','0'),'0')
  with self.assertRaisesRegex(ValueError,'must be boolean'):route_environment(dict(config,distant_subject_search='true'))
 def test_repeated_tiny_detector_types_are_symmetric(self):
  for k in('Cat','Dog'):self.assertEqual(tiny_detector_kind(rows(k),30),k)
 def test_duplicate_tiles_are_not_independent_frames(self):
  rr=rows();self.assertIsNone(tiny_detector_kind([dict(r,frame=0)for r in rr],30))
 def test_two_weak_frames_cannot_type_tiny_body(self):self.assertIsNone(tiny_detector_kind(rows()[:2],30))
 def test_peak_and_temporal_span_remain_required(self):
  self.assertIsNone(tiny_detector_kind([dict(r,confidence=.5)for r in rows()],30));self.assertIsNone(tiny_detector_kind([dict(r,frame=i)for i,r in enumerate(rows())],30))
 def test_competing_detector_kind_abstains(self):self.assertIsNone(tiny_detector_kind(rows()+[dict(rows()[0],subject_type='Cat')],30))
 def test_larger_body_uses_ordinary_independent_type(self):self.assertIsNone(tiny_detector_kind([dict(r,body=[0,0,40,40])for r in rows()],30))
 def test_nms_preserves_contrary_type_evidence(self):
  rr=unique([rows()[0],dict(rows()[0],subject_type='Cat',confidence=.4)]);self.assertEqual(len(rr),2)
 def test_nms_removes_same_kind_duplicate(self):self.assertEqual(len(unique([rows()[0],rows()[0]])),1)
 def test_simultaneous_separate_animals_cannot_join(self):
  rr=rows()+[dict(r,body=[100,10,124,34],box=[100,10,124,34])for r in rows('Cat')];gg=groups(rr,30);self.assertEqual(sorted(len(g)for g in gg),[3,3])
 def test_existing_subjects_skip_new_search_without_models(self):
  original=[dict(confirmed=True,subject_type='Cat')]
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'):
   out,audit=collect(None,original,None,None,None);self.assertIs(out,original);self.assertEqual(audit['inference_calls'],0)
 def test_disabled_search_does_no_work(self):
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='0'):self.assertEqual(collect(None,[],None,None,None)[1]['inference_calls'],0)
 def test_controller_reconstructs_votes_and_keeps_conflicts(self):
  rr=rows();members=[dict(detector_model=BODY,review_crop_box=r['body'],crop_seconds=r['frame']/30,crop_jpeg=b'x')for r in rr]
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'):
   self.assertEqual(small_type(members,lambda _:{},dict(fps=30,proposals=rr))[0],'Dog')
   self.assertIsNone(small_type(members,lambda _:{},dict(fps=30,proposals=rr+[dict(rr[0],subject_type='Cat')])) )
   self.assertIsNone(small_type(members,lambda _:{},dict(fps=30,proposals=[dict(r,proposal_source='untrusted-other-source')for r in rr])))
 def test_strong_person_evidence_still_vetoes_tiny_vote(self):
  rr=rows();members=[dict(detector_model=BODY,review_crop_box=r['body'],crop_seconds=r['frame']/30,crop_jpeg=b'x')for r in rr];answer=dict(quality_score=1,type_ranks=[dict(subject_type='Person',score=.95,independent_similarities=[.9,.85]),dict(subject_type='Cat',score=.1,independent_similarities=[.4,.3]),dict(subject_type='Dog',score=.05,independent_similarities=[.4,.3])])
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'):self.assertIsNone(small_type(members,lambda _:answer,dict(fps=30,proposals=rr)))
 def test_full_source_schedule_contains_every_dynamic_request(self):
  for count,fps in[(452,30.04520074448285),(600,30),(9,15)]:
   initial,required=source_schedule(count,fps)
   for at in initial:
    for delta in(-.5,-.25,0,.25,.5):self.assertIn(max(0,min(count-1,at+round(fps*delta))),required)
   self.assertEqual(required,sorted(set(required)));self.assertLessEqual(len(required),90)
 def test_motion_and_weak_nn_never_publish_without_qualified_type(self):
  import cv2,numpy as np
  import distant_subject_search as module
  class Reader:
   def __init__(self,*a):self.started=False;self.plans=0;self.closed=False
   def plan_frames(self,values):
    if self.started:raise AssertionError('Late decoder schedule')
    self.required=set(values);self.plans+=1
   def read(self,at):
    if at not in self.required:raise AssertionError('Unplanned source read')
    self.started=True;return np.zeros((64,64,3),dtype=np.uint8)
   def close(self):self.closed=True
  class Detector:
   people=[]
   def detect(self,view):return[dict(subject_type='Cat',confidence=.11,box=[16,16,32,32],detector_model='test')]
  class Models:
   motion_zones=None
   def __init__(self):self.cv2=cv2;self.cat_proposal_detector=Detector()
  reader=Reader();guide=dict(box=[16,16,32,32],center=[24,24],pixels=256,score=100)
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'),patch('identity_video_decode.ExactFrameReader',return_value=reader),patch.object(module,'components',return_value=[guide]):
   output,audit=collect(None,[],Models(),dict(fps=30,count=30,proposals=[]),lambda _:self.fail('Weak tiny proposals must not score or publish'))
  self.assertEqual(output,[]);self.assertEqual(reader.plans,1);self.assertTrue(reader.closed);self.assertGreater(audit['inference_calls'],0)
 def test_new_source_disabled_or_orphan_evidence_is_rejected(self):
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='0'):
   with self.assertRaisesRegex(ValueError,'disabled'):validate_sources(None,[dict(detector_model=BODY)],dict(proposals=[]),None,None)
  with patch.dict(os.environ,BLINK_DISTANT_SUBJECT_SEARCH='1'):
   with self.assertRaisesRegex(ValueError,'Orphan'):validate_sources(None,[],dict(proposals=[dict(proposal_source=SOURCE)]),None,None)
 def test_local_person_detection_restores_actual_source_zones(self):
  policy=object();test=self
  class Models:
   motion_zones=policy
   def detect(self,tile):
    test.assertIsNone(self.motion_zones);return[dict(subject_type='Person',confidence=.9)]
  model=Models();self.assertEqual(len(local_people(model,None)),1);self.assertIs(model.motion_zones,policy)
  with patch.object(model,'detect',side_effect=RuntimeError('cancel')):
   with self.assertRaises(RuntimeError):local_people(model,None)
  self.assertIs(model.motion_zones,policy)
 def test_thin_foreground_keeps_original_supported_detector_box(self):
  self.assertEqual(body_box(dict(box=[10,10,34,38]),[dict(box=[18,14,30,36])]),[10,10,34,38])
  self.assertIsNone(body_box(dict(box=[10,10,34,38]),[dict(box=[50,50,70,80])]))
 def test_full_resolution_flow_requires_matching_foreground(self):
  import cv2,numpy as np
  first=np.zeros((96,128,3),np.uint8);second=first.copy();patch_pixels=np.random.default_rng(3).integers(40,250,(40,40,3),dtype=np.uint8);first[24:64,20:60]=patch_pixels;second[24:64,26:66]=patch_pixels
  source=np.zeros(first.shape[:2],np.uint8);target=source.copy();source[24:64,20:60]=255;target[24:64,26:66]=255
  self.assertIsNotNone(source_flow(first,second,[20,24,60,64],[26,24,66,64],cv2,source,target))
  self.assertIsNone(source_flow(first,second,[20,24,60,64],[26,24,66,64],cv2,np.zeros_like(source),target))
  self.assertIsNone(source_flow(first,second,[20,24,60,64],[80,24,120,64],cv2,source,target))

 def test_source_chain_conserves_points_through_intermediate_frames(self):
  import cv2,numpy as np
  pixels=np.random.default_rng(8).integers(40,250,(32,32,3),dtype=np.uint8);frames=[]
  for x in(20,22,24,26,28):
   im=np.zeros((96,128,3),np.uint8);im[24:56,x:x+32]=pixels;frames.append(im)
  mask=np.full((96,128),255,np.uint8)
  self.assertIsNotNone(source_chain(frames,[20,24,52,56],[28,24,60,56],cv2,mask,mask))
  self.assertIsNotNone(source_chain(frames[::-1],[28,24,60,56],[20,24,52,56],cv2,mask,mask))
  broken=list(frames);broken[2]=np.zeros_like(frames[2])
  self.assertIsNone(source_chain(broken,[20,24,52,56],[28,24,60,56],cv2,mask,mask))
  self.assertIsNone(source_chain(frames,[20,24,52,56],[80,24,112,56],cv2,mask,mask))
  self.assertIsNone(source_chain(frames,[20,24,52,56],[28,24,60,56],cv2,mask,np.zeros_like(mask)))

 def test_new_person_crop_is_bound_to_exact_original_pixels(self):
  import cv2,numpy as np
  from pc_helper_route_transfer import source_crop_validator
  from portable_video import preview
  image=np.random.default_rng(19).integers(0,255,(80,100,3),dtype=np.uint8)
  with patch.dict(os.environ,BLINK_PORTABLE_SOURCE='1'):
   ok,jpg=cv2.imencode('.jpg',preview(cv2,image[10:70,20:60]),[cv2.IMWRITE_JPEG_QUALITY,85]);self.assertTrue(ok)
   row=dict(key='new-person',subject_type='Person',detector_model='distant-person-two-model-v1',crop_seconds=1.,review_crop_box=[20,10,60,70],crop_jpeg=jpg.tobytes(),views=[])
   verify=source_crop_validator([row],30,60,cv2);self.assertIn(30,verify.pending);verify(30,image);self.assertFalse(verify.pending)
   changed=image.copy();changed[10:70,20:60]=0;verify=source_crop_validator([row],30,60,cv2)
   with self.assertRaisesRegex(ValueError,'differs from recording'):verify(30,changed)

if __name__=='__main__':unittest.main()

