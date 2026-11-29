import unittest
from unittest.mock import patch
from hashlib import sha256
from route_occlusion_reid import reconnect

def row(key,seconds,x):
 box=[x,0,x+50,50]
 return dict(key=key,subject_type='Cat',crop_seconds=seconds,first_seen_seconds=seconds,last_seen_seconds=seconds,first_box=box,box=box,review_crop_box=box,crop_jpeg=key.encode(),views=[])

class OcclusionReidentification(unittest.TestCase):
 def scene(self):
  tracks=[row('a0',0,0),row('a1',1,20),row('b6',6,120),row('b7',7,140),row('c0',0,400),row('c7',7,400)]
  owners=dict(a0=1,a1=1,b6=2,b7=2,c0=3,c7=3)
  features={sha256(t['crop_jpeg']).hexdigest():dict(embedding=[0.,1.]if t['key'][0]=='c'else[1.,0.],embedding_model='test',quality_score=1.)for t in tracks}
  def presence(jpeg):return dict(person_veto=False,animal_supported=True)
  presence.evidence=features
  hints={(10,(20,0,70,50)):[20.,0.]}
  return tracks,owners,presence,hints
 def run_scene(self,tracks,owners,presence,hints):
  with patch('route_species.resolve',return_value=('Cat',{})):return reconnect(tracks,owners,10,presence,hints)
 def test_unique_motion_compatible_endpoint_joins(self):
  tracks,owners,presence,hints=self.scene();out,audit=self.run_scene(tracks,owners,presence,hints)
  self.assertEqual(out['a1'],out['b6']);self.assertNotEqual(out['b6'],out['c7']);self.assertEqual(len(audit),1)
 def test_same_type_appearance_competitor_blocks_join(self):
  tracks,owners,presence,hints=self.scene()
  for t in tracks:
   if t['key'][0]=='c':presence.evidence[sha256(t['crop_jpeg']).hexdigest()]['embedding']=[1.,0.]
  self.assertEqual(self.run_scene(tracks,owners,presence,hints)[0],owners)
 def test_missing_or_opposite_motion_cannot_authorize_join(self):
  tracks,owners,presence,hints=self.scene()
  for velocity in(None,[-20.,0.],[0.,20.]):
   with self.subTest(velocity=velocity):self.assertEqual(self.run_scene(tracks,owners,presence,{}if velocity is None else{next(iter(hints)):velocity})[0],owners)
 def test_separately_observed_bodies_veto_endpoint_appearance(self):
  tracks,owners,presence,hints=self.scene();tracks[2]['views']=[dict(seconds=1.,box=[500,0,550,50],crop_jpeg=b'coobserved')]
  self.assertEqual(self.run_scene(tracks,owners,presence,hints)[0],owners)
 def test_single_source_photo_is_insufficient(self):
  tracks,owners,presence,hints=self.scene();tracks=[t for t in tracks if t['key']!='a0'];owners.pop('a0')
  self.assertEqual(self.run_scene(tracks,owners,presence,hints)[0],owners)

if __name__=='__main__':unittest.main()
