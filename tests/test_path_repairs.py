import unittest,sys,json,os
import numpy as np
from cat_vector_tracker import assignments,_assignments

def path(x):return dict(box=[x,0,x+50,50],velocity=np.zeros(2),seen=0.,samples=3,history={},conservation=True)
def detection(x):return dict(box=[x,0,x+50,50],confidence=.9,subject_type='Cat')

class JointAssignment(unittest.TestCase):
 def test_six_separated_animals_have_exact_bruteforce_best(self):
  paths=[path(i*200)for i in range(6)];rows=[detection(i*200)for i in range(6)]
  a=assignments(paths,rows,.1,True,2.25);b=_assignments(paths,rows,.1,True,2.25)
  self.assertEqual(a[0],b[0]);self.assertEqual(a[0][1],tuple(range(6)))
 def test_local_crossing_retains_exact_ambiguity_with_distant_animals(self):
  paths=[path(x)for x in(0,10,400,600,800,1000)];rows=[detection(x)for x in(4,6,400,600,800,1000)]
  a=assignments(paths,rows,.1,False,2.25);b=_assignments(paths,rows,.1,False,2.25)
  self.assertAlmostEqual(a[0][0],b[0][0]);best=b[0][0]
  expected={i for value,order in b if value-best<.15 for i,(x,y)in enumerate(zip(order,b[0][1]))if x!=y}
  actual={i for value,order in a if value-a[0][0]<.15 for i,(x,y)in enumerate(zip(order,a[0][1]))if x!=y}
  self.assertEqual(actual,expected)
 def test_five_mutually_competing_animals_still_abstain(self):
  self.assertIsNone(assignments([path(0)for _ in range(5)],[detection(0)],.1,True,2.25))
 def test_duplicate_body_boxes_do_not_satisfy_two_conserved_animals(self):
  paths=[path(x)for x in(0,10,400,600,800,1000)];rows=[detection(x)for x in(4,6,400,600,800,1000)]
  for value,order in assignments(paths,rows,.1,True,2.25):self.assertFalse(order[0]is not None and order[1]is not None)

class ReferenceCoverage(unittest.TestCase):
 def test_support_pool_does_not_change_fitting_scores_or_allow_same_clip_votes(self):
  from subject_type_learning import ReferencePool
  from subject_type_check import rank_types,prepare_references
  refs=ReferencePool()
  for i,kind in enumerate(('Cat','Dog','Person')):
   for j in range(2):
    v=[0.]*384;v[i]=1.;refs.append(dict(subject_type=kind,catalog_id=i*10+j,crop_hash=str(i)+str(j),vector=v,model_version='dinov2-small-cls-v1:test',quality_score=1.))
  refs.support_rows=list(refs)
  for j in range(3):
   v=[0.]*384;v[0]=.9;v[1]=.1;refs.support_rows.append(dict(subject_type='Cat',catalog_id=99,crop_hash='extra'+str(j),vector=v,model_version='dinov2-small-cls-v1:test',quality_score=1.))
  v=[0.]*384;v[0]=.9;v[1]=.1
  old=rank_types(prepare_references(list(refs)),v,'dinov2-small-cls-v1:test');new=rank_types(prepare_references(refs),v,'dinov2-small-cls-v1:test')
  self.assertEqual([(r['subject_type'],r['score'])for r in old],[(r['subject_type'],r['score'])for r in new])
  support=next(r for r in new if r['subject_type']=='Cat')['independent_similarities'];self.assertEqual(len(support),3);self.assertGreater(support[0],support[1])
  refs.support_rows[0]['vector'][0]=-1
  prepared=prepare_references(refs);self.assertIsInstance(prepared.support_rows[0]['vector'],tuple)

class CrossingSources(unittest.TestCase):
 def scene(self):
  from hashlib import sha256
  def row(key,at,x):return dict(key=key,crop_seconds=at,subject_type='Cat',first_seen_seconds=at,last_seen_seconds=at,first_box=[x,0,x+50,100],box=[x,0,x+50,100],review_crop_box=[x,0,x+50,100],crop_jpeg=key.encode(),views=[])
  rows=[row('a0',0,0),row('a2',2,0),row('b0',0,200),row('b2',2,80),row('cross',1,50)];owners=dict(a0=1,a2=1,b0=2,b2=2,cross=1)
  features={sha256(t['crop_jpeg']).hexdigest():dict(embedding=[.707,.707]if t['key']=='cross'else[1.,0.]if t['key'][0]=='a'else[0.,1.],embedding_model='test',quality_score=1.)for t in rows}
  def presence(_):return {}
  presence.evidence=features;association=([],dict(source_paths={'cross':[1]},reservations=[dict(frame=30,reserved=[1,2])]))
  return rows,owners,presence,association
 def test_ambiguous_redundant_crop_keeps_both_animals_represented(self):
  from route_ambiguous_sources import quarantine
  rows,owners,presence,association=self.scene();out=quarantine(rows,owners,association,30,presence)
  self.assertEqual([r['key']for r in out],['cross']);self.assertEqual(out[0]['alternatives'][0]['component'],2)
 def test_clear_source_is_not_quarantined(self):
  from route_ambiguous_sources import quarantine
  from hashlib import sha256
  rows,owners,presence,association=self.scene();presence.evidence[sha256(b'cross').hexdigest()]['embedding']=[1.,0.]
  self.assertEqual(quarantine(rows,owners,association,30,presence),[])
 def test_source_is_retained_without_two_other_clear_times(self):
  from route_ambiguous_sources import quarantine
  rows,owners,presence,association=self.scene();rows=[t for t in rows if t['key']!='a2']
  self.assertEqual(quarantine(rows,owners,association,30,presence),[])
 def test_confirmed_picture_is_never_quarantined(self):
  from route_ambiguous_sources import quarantine
  rows,owners,presence,association=self.scene();rows[-1]['confirmed']=True
  self.assertEqual(quarantine(rows,owners,association,30,presence),[])
 def test_crossing_warning_survives_legacy_path_alias(self):
  from route_ambiguous_sources import quarantine
  from animal_vector_links import source_crossings
  rows,owners,presence,association=self.scene();association[1]['source_crossings']=source_crossings(association[1],rows,30);association[1]['source_paths']['cross']=[-1]
  self.assertEqual([r['key']for r in quarantine(rows,owners,association,30,presence)],['cross'])

class OmissionProof(unittest.TestCase):
 def fixture(self):
  from test_pc_route_transfer import RouteWireTests
  f=RouteWireTests();f.setUp();return f
 def execute(self,claimed,computed,verify_pixels=True):
  from unittest.mock import patch
  from pc_helper_wire import encode,decode,sha
  from pc_helper_route_transfer import replay
  f=self.fixture();f.proof['omitted']=claimed;packet,rows=decode(encode(f.manifest,f.native[1:],route_evidence=f.proof));manifest=dict(f.manifest,catalog_id=1,video_sha256=sha(b'x'),references_sha256=sha(b'x'));seen=[]
  def observer(*_):observer.pending.clear()
  observer.pending={'all-native-pixels':True}
  def validator(tracks,*_):seen.extend(t['key']for t in tracks);return observer
  def recover(video,tracks,data,presence,cv2,**kw):
   if verify_pixels:kw['frame_observer'](0,None)
   return tracks[1:],dict(ambiguous_sources=[dict(key=k)for k in computed])
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_PORTABLE_SOURCE='1'),patch('pc_helper_route_transfer.Path.read_bytes',return_value=b'x'),patch('subject_type_learning.load_references',return_value=[]),patch('pc_helper_route_transfer.source_crop_validator',side_effect=validator),patch('animal_review_routes.recover',side_effect=recover):
   out=replay(packet,rows,manifest,'unused','unused')
  return out,seen
 def test_omission_claim_alone_cannot_authorize_a_missing_picture(self):
  with self.assertRaisesRegex(ValueError,'omission mismatch'):self.execute(['a'],[])
 def test_omitted_picture_still_requires_native_pixel_verification(self):
  with self.assertRaisesRegex(ValueError,'not all verified'):self.execute(['a'],['a'],False)
 def test_reproduced_omission_still_verifies_all_original_pictures(self):
  rows,seen=self.execute(['a'],['a']);self.assertEqual([r['key']for r in rows],['b']);self.assertEqual(seen,['a','b'])

if __name__=='__main__':unittest.main(verbosity=2)
