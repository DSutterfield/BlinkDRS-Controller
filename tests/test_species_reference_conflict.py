import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from detector_species import reference_conflict,track_reference_conflict,annotate
from person_scene_search import PersonConsensusModels
from cat_extra import CatSearchModels

def ranks(kind='Cat',score=.85,support=.6):
 others=[k for k in ('Person','Cat','Dog') if k!=kind]
 return [dict(subject_type=kind,score=score,independent_similarities=[.7,support])]+[dict(subject_type=k,score=(1-score)/2,independent_similarities=[.4,.3]) for k in others]

class ReferenceConflictTests(unittest.TestCase):
 def test_strong_cat_blocks_dog_consensus(self):self.assertTrue(reference_conflict('Dog',ranks(),1))
 def test_strong_dog_blocks_cat_consensus(self):self.assertTrue(reference_conflict('Cat',ranks('Dog'),1))
 def test_matching_type_does_not_block_agreement(self):self.assertFalse(reference_conflict('Cat',ranks(),1))
 def test_weak_quality_and_insufficient_independent_support_do_not_override(self):
  for r,q in ((ranks(score=.74),1),(ranks(support=.49),1),(ranks(),.19),([],1)):
   self.assertFalse(reference_conflict('Dog',r,q))
 def scene(self):
  a=dict(subject_type='Dog',confidence=.95,box=[10,10,90,90],detector_model='ssdlite-coco:weights')
  b=dict(a,confidence=.9,detector_model='fasterrcnn-mobilenet-v3-large-fpn:weights')
  s=SimpleNamespace(models=SimpleNamespace(type_references=[]),scene_proposals=[],raw_cache={None:[b]},animal_type_embedding=lambda im:([1.],'dinov2-small-cls-v1:test',1))
  return s,a
 def test_annotation_cannot_certify_dog_against_strong_cat(self):
  s,a=self.scene()
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('subject_type_check.rank_types',return_value=ranks()),patch('detector_species.context_corrections',side_effect=lambda s,f,r:r):found=annotate(s,np.zeros((100,100,3),np.uint8),[a])
  self.assertEqual(found,[a]);self.assertNotIn('species_consensus',found[0])
 def test_uncontradicted_detector_consensus_is_preserved(self):
  s,a=self.scene()
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('subject_type_check.rank_types',return_value=ranks('Dog')),patch('detector_species.context_corrections',side_effect=lambda s,f,r:r):found=annotate(s,np.zeros((100,100,3),np.uint8),[a])
  self.assertEqual(found[0]['species_consensus'],'Dog')
 def test_person_rows_bypass_animal_feature_checks(self):
  s,a=self.scene();a=dict(a,subject_type='Person');s.animal_type_embedding=lambda im:(_ for _ in ()).throw(AssertionError('Person path changed'))
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('detector_species.context_corrections',side_effect=lambda s,f,r:r):self.assertEqual(annotate(s,np.zeros((100,100,3),np.uint8),[a]),[a])
 def track(self):return dict(subject_type='Dog',detector_species_votes=['Dog'],type_embedding=[1.]+[0.]*383,type_embedding_model='dinov2-small-cls-v1:test',type_quality_score=1,type_views=[])
 def resolver(self):
  s=PersonConsensusModels.__new__(PersonConsensusModels);s.models=SimpleNamespace(type_references=[]);return s
 def test_final_votes_do_not_erase_strong_contrary_type(self):
  with patch('subject_type_check.rank_types',return_value=ranks()),patch.object(CatSearchModels,'resolve_track_type',return_value='Cat') as base:
   self.assertEqual(self.resolver().resolve_track_type(self.track()),'Cat');base.assert_called_once()
 def test_weak_contrary_reference_does_not_replace_consensus(self):
  with patch('subject_type_check.rank_types',return_value=ranks(score=.74)),patch.object(CatSearchModels,'resolve_track_type',side_effect=AssertionError('Unexpected fallback')):self.assertEqual(self.resolver().resolve_track_type(self.track()),'Dog')
 def test_conflicting_supported_views_still_use_original_veto(self):
  t=self.track();t['type_views']=[dict(embedding=t['type_embedding'],embedding_model=t['type_embedding_model'],quality_score=1)]
  with patch('subject_type_check.rank_types',side_effect=[ranks('Dog'),ranks('Cat')]),patch.object(CatSearchModels,'resolve_track_type',return_value='Unknown'):self.assertEqual(self.resolver().resolve_track_type(t),'Unknown')
 def test_person_track_uses_unchanged_base(self):
  t=dict(self.track(),subject_type='Person',detector_species_votes=['Person'])
  with patch('subject_type_check.rank_types',side_effect=AssertionError('Person Type examined')),patch.object(CatSearchModels,'resolve_track_type',return_value='Person'):self.assertEqual(self.resolver().resolve_track_type(t),'Person')
 def test_mismatched_feature_model_cannot_supply_conflict(self):
  t=self.track();t['type_embedding']=None;t['type_views']=[dict(embedding=[1.],embedding_model='other',quality_score=1)]
  with patch('subject_type_check.rank_types',return_value=[]):self.assertFalse(track_reference_conflict('Dog',t,[]))

if __name__=='__main__':unittest.main()
