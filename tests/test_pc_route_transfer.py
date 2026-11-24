import copy,os,unittest
from unittest.mock import patch
from pc_helper_wire import encode,decode,canonical,validate_review_links
from pc_helper_route_transfer import CONTRACT

class RouteWireTests(unittest.TestCase):
 def setUp(self):
  self.manifest=dict(token='a'*32,video_sha256='b'*64,contract=CONTRACT)
  self.native=[dict(key=k,subject_type='Dog',confidence=.8,first_seen_seconds=0,last_seen_seconds=1,crop_seconds=0,first_box=[1,1,20,20],box=[1,1,20,20],review_crop_box=[1,1,20,20],crop_jpeg=b'\xff\xd8x\xff\xd9',embedding=None,embedding_model=None,quality_score=0,detector_model='test',views=[]) for k in ('a','b')]
  self.rows=[dict(t,subject_type='Unknown',_review_link_keys=['a','b']) for t in self.native]
  self.proof=dict(native=self.native,data=dict(fps=30,count=60,proposals=[]),presence={},model='dinov2-small-cls-v1:test')
 def packet(self):return encode(self.manifest,self.rows,route_evidence=self.proof)
 def test_v2_roundtrip_preserves_geometry_but_never_imports_capabilities(self):
  packet,rows=decode(self.packet());self.assertEqual(packet['schema'],2)
  self.assertEqual(rows[0]['first_box'],[1,1,20,20]);self.assertEqual(rows[0]['crop_seconds'],0)
  from animal_review_routes import valid
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):self.assertFalse(valid(rows))
 def test_legacy_contract_keeps_unknown_and_overlap_guards(self):
  with self.assertRaises(ValueError):validate_review_links(self.rows)
  with self.assertRaises(ValueError):validate_review_links([dict(t,subject_type='Dog') for t in self.rows])
 def test_v2_requires_evidence_and_explicit_contract(self):
  with self.assertRaises(ValueError):encode(self.manifest,self.rows)
  with self.assertRaises(ValueError):encode(dict(self.manifest,contract='legacy'),self.rows,route_evidence=self.proof)
 def test_partial_duplicate_or_missing_members_are_rejected(self):
  for links in (['a','a'],['a','missing'],['b','a']):
   changed=copy.deepcopy(self.rows);changed[0]['_review_link_keys']=links
   with self.assertRaises(ValueError):encode(self.manifest,changed,route_evidence=self.proof)
 def test_bounds_on_geometry_time_proposals_vectors_and_sources(self):
  variants=[]
  for data in (dict(fps=float('nan'),count=60,proposals=[]),dict(fps=30,count=90000,proposals=[]),dict(fps=30,count=60,proposals=[dict(frame=60,box=[1,1,3,3],confidence=.8,subject_type='Dog')])):
   p=copy.deepcopy(self.proof);p['data']=data;variants.append(p)
  p=copy.deepcopy(self.proof);p['native'][0]['box']=[1,1,-1,4];variants.append(p)
  p=copy.deepcopy(self.proof);p['native']*=33;variants.append(p)
  p=copy.deepcopy(self.proof);p['presence']={'a'*64:dict(embedding=[1.,0.],embedding_model=self.proof['model'],quality_score=.8)};variants.append(p)
  for proof in variants:
   with self.subTest(proof=str(proof)[:100]),self.assertRaises(ValueError):encode(self.manifest,self.rows,route_evidence=proof)
 def test_replay_flag_off_is_fail_closed(self):
  from pc_helper_route_transfer import replay
  packet,rows=decode(self.packet())
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='0'),self.assertRaisesRegex(ValueError,'disabled'):replay(packet,rows,self.manifest,'unused','unused')
 def test_incomplete_job_drops_an_earlier_route_proof(self):
  from animal_route_runtime import run
  from types import SimpleNamespace
  model=SimpleNamespace(_animal_route_transfer={'stale':True})
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('animal_route_runtime.presence_reader',return_value=lambda _:{}),patch('animal_route_runtime.collect',side_effect=TimeoutError('budget')):
   with self.assertRaisesRegex(TimeoutError,'Animal analysis incomplete'):run('unused',self.native,model)
  self.assertFalse(hasattr(model,'_animal_route_transfer'))
 def test_abstention_preserves_independent_crops_without_authorizing_links(self):
  packet,rows=decode(encode(self.manifest,self.native))
  self.assertEqual(packet['schema'],2);self.assertIsNone(packet['route_evidence'])
  self.assertTrue(all('_review_link_keys' not in t for t in rows))
  packet['observations'][0]['_review_link_keys']=['a','b']
  packet['observations'][1]['_review_link_keys']=['a','b']
  with self.assertRaises(ValueError):decode(canonical(packet))
 def test_unknown_rendering_cannot_authorize_routes(self):
  packet,_=decode(self.packet());packet['route_evidence']['rendering']='opencv-native'
  with self.assertRaises(ValueError):decode(canonical(packet))
 def test_missing_native_is_rejected_before_source_decode(self):
  from pc_helper_route_transfer import replay
  from pc_helper_wire import sha
  packet,rows=decode(self.packet());manifest=dict(self.manifest,video_sha256=sha(b'x'),references_sha256=sha(b'x'))
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_PORTABLE_SOURCE='1'),patch('pc_helper_route_transfer.Path.read_bytes',return_value=b'x'),patch('pc_helper_route_transfer.verify_source_crops',side_effect=AssertionError('Decode should not start')):
   with self.assertRaisesRegex(ValueError,'Missing native'):replay(packet,rows[1:],manifest,'unused','unused')
 def test_association_budget_stays_bounded(self):
  from animal_review_routes import recover
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
   for budget in (0,241,float('inf'),float('nan'),True):
    with self.subTest(budget=budget),self.assertRaises(ValueError):recover('unused',[],{},None,None,budget=budget)

if __name__=='__main__':unittest.main()
