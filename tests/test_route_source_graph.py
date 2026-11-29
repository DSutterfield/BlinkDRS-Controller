import unittest
from route_source_graph import repair

def row(key,seconds,x):
 box=[x,0,x+50,50]
 return dict(key=key,subject_type='Dog',crop_seconds=seconds,first_seen_seconds=seconds,last_seen_seconds=seconds,first_box=box,box=box,review_crop_box=box,crop_jpeg=key.encode(),views=[])
def presence(jpeg):return dict(person_veto=False,animal_supported=True)
presence.evidence={}

class SourceGraph(unittest.TestCase):
 def test_unknown_type_retains_a_fresh_animal_body_for_motion_only(self):
  tracks=[row('a',0,0),row('b',1,20)]
  for t in tracks:t['subject_type']='Unknown'
  def unavailable(jpeg):return dict(person_veto=False,animal_supported=False)
  unavailable.evidence={}
  proposals=[dict(frame=f,box=[f*2,0,f*2+50,50],confidence=.9,subject_type='Dog')for f in range(0,11,2)]
  out,audit=repair(tracks,dict(a=1,b=2),dict(fps=10,proposals=proposals),unavailable)
  self.assertEqual(out['a'],out['b']);self.assertTrue(all(t['subject_type']=='Unknown'for t in tracks))
  without_bodies=[dict(p,subject_type='Person')for p in proposals]
  self.assertEqual(repair(tracks,dict(a=1,b=2),dict(fps=10,proposals=without_bodies),unavailable)[0],dict(a=1,b=2))
 def test_observed_chains_peel_a_replacement_out_of_old_component(self):
  tracks=[row('a0',0,0),row('a1',1,100),row('a2',2,200),row('b2',2,0),row('b3',3,100),row('b4',4,200)]
  owners=dict(a0=7,a1=7,a2=8,b2=9,b3=7,b4=7)
  proposals=[]
  for frame in range(0,41,2):
   if frame<=20:proposals.append(dict(frame=frame,box=[frame*10,0,frame*10+50,50],confidence=.9))
   if frame>=20:proposals.append(dict(frame=frame,box=[(frame-20)*10,0,(frame-20)*10+50,50],confidence=.9))
  hints={(round(t['crop_seconds']*10),tuple(t['review_crop_box'])):[100.,0.]for t in tracks}
  out,audit=repair(tracks,owners,dict(fps=10,proposals=proposals),presence,velocity_hints=hints)
  self.assertEqual(len({out[k]for k in('a0','a1','a2')}),1)
  self.assertEqual(len({out[k]for k in('b2','b3','b4')}),1)
  self.assertNotEqual(out['a2'],out['b2']);self.assertTrue(audit['changes'])
 def test_no_observations_do_not_split_a_prior_component(self):
  tracks=[row('a',0,0),row('b',2,200)]
  out,audit=repair(tracks,dict(a=4,b=4),dict(fps=10,proposals=[]),presence)
  self.assertEqual(out,dict(a=4,b=4));self.assertEqual(audit['changes'],[])
 def test_equal_competing_motion_remains_unresolved(self):
  tracks=[row('a',0,0),row('b',1,20)]
  proposals=[dict(frame=f,box=[x,0,x+50,50],confidence=.9)for f,x in((2,0),(4,0),(6,-20),(6,20),(8,20),(10,20))]
  out,audit=repair(tracks,dict(a=1,b=2),dict(fps=10,proposals=proposals),presence)
  self.assertNotEqual(out['a'],out['b']);self.assertEqual(audit['edges'],[])

class StationaryFragments(unittest.TestCase):
 def scene(self,far=False,gap=3.):
  from hashlib import sha256
  native=row('native',0,0);native['review_crop_box']=native['box']=native['first_box']=[0,0,100,100];native['last_seen_seconds']=3.
  native['views']=[dict(seconds=t,box=[0,0,100,100],crop_jpeg=('view'+str(t)).encode(),embedding=[1.,0.],embedding_model='test',quality_score=1.)for t in(1.,3.)]
  head=row('head',3,400 if far else 10);head['review_crop_box']=head['box']=head['first_box']=[400,-20,440,10]if far else[10,-20,50,10]
  body=row('body',3+gap,10);body['review_crop_box']=body['box']=body['first_box']=[10,0,100,100]
  tracks=[native,head,body];features={}
  for t in tracks:
   for v in [t]+t.get('views',[]):features[sha256(v['crop_jpeg']).hexdigest()]=dict(embedding=[0.,1.]if t is head else[1.,0.],embedding_model='test',quality_score=1.)
  def answer(jpeg):return dict(person_veto=False,animal_supported=True)
  answer.evidence=features
  return tracks,dict(native=1,head=2,body=2),answer
 def test_stationary_body_endpoint_moves_its_nearby_head_fragment(self):
  from route_source_reconcile import reconcile
  tracks,owners,answer=self.scene();out,audit=reconcile(tracks,owners,10,answer)
  self.assertEqual(out,dict(native=1,head=1,body=1))
 def test_stationary_endpoint_cannot_pull_a_distant_sibling(self):
  from route_source_reconcile import reconcile
  tracks,owners,answer=self.scene(far=True);out,audit=reconcile(tracks,owners,10,answer)
  self.assertEqual(out,owners)
 def test_stationary_extension_is_still_time_bounded(self):
  from route_source_reconcile import reconcile
  tracks,owners,answer=self.scene(gap=4.);out,audit=reconcile(tracks,owners,10,answer)
  self.assertEqual(out,owners)

if __name__=='__main__':unittest.main()
