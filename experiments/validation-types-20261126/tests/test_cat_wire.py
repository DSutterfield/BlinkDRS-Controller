import copy,unittest,sqlite3,os
from unittest.mock import patch
import test_pc_route_transfer as fixture
from pc_helper_wire import encode,decode,canonical
from cat_path_runtime import Decision,ISSUER,qualified
from animal_review_routes import signature
from cat_presence_policy import certify
class DetailWireTests(unittest.TestCase):
 def make(self):
  f=fixture.RouteWireTests();f.setUp();t=dict(f.native[0],key='detail:0:1:1:20:20',subject_type='Person',last_seen_seconds=0,confidence=.7,detector_model='fasterrcnn-mobilenet-v3-large-fpn:fb6a3cc702b1df54c18a44b26708cd083614211062d0c36d2ca7bf9270df3533',embedding=[1.]+[0.]*383,embedding_model=f.proof['model']);f.proof['details']=[t];return f
 def test_valid_detail_roundtrip(self):
  f=self.make();p,r=decode(f.packet());self.assertEqual(len(p['route_evidence']['details']),1);self.assertNotIn('_animal_route_certificate',p['route_evidence']['details'][0])
 def test_detail_bounds_and_model_guards(self):
  for change in ({'confidence':.1},{'detector_model':'wrong'},{'embedding_model':'wrong'},{'box':[1,1,0,2]},{'_review_link_keys':['a','b']},{'last_seen_seconds':1}):
   f=self.make();f.proof['details'][0].update(change)
   with self.subTest(change=change),self.assertRaises(ValueError):f.packet()
 def test_missing_detail_field_cannot_downgrade_contract(self):
  f=self.make();p,_=decode(f.packet());del p['route_evidence']['details']
  with self.assertRaises(ValueError):decode(canonical(p))
 def test_too_many_details_rejected(self):
  f=self.make();f.proof['details']*=65
  with self.assertRaises(ValueError):f.packet()
class DecisionTests(unittest.TestCase):
 def test_terminal_decision_binds_source_revision_and_profile(self):
  f=fixture.RouteWireTests();f.setUp();rows=f.native
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
   certify(rows,'video');d=Decision(ISSUER,tuple(sorted(signature(t)for t in rows)),'video',7,1)
   for t in rows:t['_cat_path_decision']=d
   c=sqlite3.connect(':memory:');c.executescript("CREATE TABLE identities(identity_id,subject_type,active);INSERT INTO identities VALUES(1,'Dog',1);CREATE TABLE pc_helper_input_revisions(id,identity_revision);INSERT INTO pc_helper_input_revisions VALUES(1,7);")
   self.assertEqual(qualified(c,rows[0],rows,'video'),1);self.assertIsNone(qualified(c,rows[0],rows,'other'))
   changed=[dict(t)for t in rows];changed[0]['crop_jpeg']=b'changed';self.assertIsNone(qualified(c,changed[0],changed,'video'))
   c.execute('UPDATE pc_helper_input_revisions SET identity_revision=8');self.assertIsNone(qualified(c,rows[0],rows,'video'));c.close()
