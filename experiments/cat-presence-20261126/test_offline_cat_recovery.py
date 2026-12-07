import unittest,copy,os
from offline_cat_recovery import recover_stationary,screen_static,certify

def track(**more):
 t=dict(key='source',subject_type='Cat',confidence=.5,first_seen_seconds=0,last_seen_seconds=0,crop_seconds=0,box=[10,10,40,40],review_crop_box=[10,10,40,40]);t.update(more);return t

def candidate(key='a',at=0,**more):
 c=dict(key=key,seconds=at,box=[100,100,170,170],confidence=.7,resolved_type='Cat',quality_score=1,crop_jpeg=b'original',embedding=[1,0],embedding_model='test');c.update(more);return c
static=lambda t:dict(p10=.996,minimum=.995,samples=20,span=10)
moving=lambda t:dict(p10=.6,minimum=.5,samples=20,span=10)
class PolicyTests(unittest.TestCase):
 def test_unchanged_weak_singleton_removed(self):
  kept,rejected=screen_static([track()],[],static);self.assertFalse(kept);self.assertEqual(len(rejected),1)
 def test_human_and_accepted_decisions_protected(self):
  for field,value in [('confirmed',True),('identity_id',1),('analysis_excluded',True),('_review_link_keys',['source','other']),('confidence',.8)]:
   t=track(**{field:value});self.assertEqual(screen_static([t],[],static)[0],[t])
 def test_moving_or_brief_evidence_is_not_rejected(self):
  for measure in(moving,lambda t:dict(p10=1,samples=2,span=1)):
   self.assertEqual(len(screen_static([track()],[],measure)[0]),1)
 def test_independent_animal_support_protects_stationary_cat(self):
  t=track();c=candidate(at=1,box=t['box']);self.assertEqual(screen_static([t],[c],static)[0],[t])
 def test_two_supported_changing_views_recover_one_path(self):
  groups=recover_stationary([],[candidate(),candidate('b',8)],moving);self.assertEqual(len(groups),1);self.assertEqual(len(groups[0]),2)
 def test_typing_disagreement_or_static_patch_cannot_recover(self):
  self.assertFalse(recover_stationary([],[candidate(),candidate('b',8,resolved_type='Dog')],moving))
  self.assertFalse(recover_stationary([],[candidate(),candidate('b',8)],static))
 def test_weak_raw_detection_cannot_be_named_into_presence(self):
  self.assertFalse(recover_stationary([],[candidate(confidence=.1),candidate('b',8)],moving))
 def test_two_simultaneous_candidates_refuse_ambiguous_route(self):
  self.assertFalse(recover_stationary([],[candidate(),candidate('b',8),candidate('c',8)],moving))
 def test_separated_animals_remain_separate(self):
  groups=recover_stationary([],[candidate(),candidate('b',8),candidate('c',0,box=[400,400,470,470]),candidate('d',8,box=[400,400,470,470])],moving)
  self.assertEqual([len(g)for g in groups],[2,2])
 def test_existing_presence_not_duplicated(self):
  self.assertFalse(recover_stationary([track(box=[100,100,170,170],review_crop_box=[100,100,170,170])],[candidate(),candidate('b',8)],moving))
if __name__=='__main__':unittest.main()
