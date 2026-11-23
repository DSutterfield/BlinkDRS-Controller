import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from person_animal_correction import correct,cached_whole_animals
from test_person_animal_parts import ranks

F='fasterrcnn-mobilenet-v3-large-fpn:pinned'
S='ssdlite-coco:pinned'
class CachedWholeAnimal(unittest.TestCase):
    def run_case(self,*,person_engine=S,animal_engine=F,source_kind='Dog',score=.94,
                 body_only=False,box=None,face=None,consensus=False):
        animal=dict(subject_type='Dog',source_subject_type=source_kind,source_detector_model=animal_engine,
            confidence=score,box=box or [105,105,295,490],body_location_only=body_only)
        calls=[];scene=SimpleNamespace(models=SimpleNamespace(type_references=[],embedding=lambda *a:(face,None,1)),
            raw_cache={None:[animal]},scene_proposals=[],animal_type_embedding=lambda im:([1],None,1),
            checkpoint=lambda:None,proposal_detector=SimpleNamespace(detect=lambda im:calls.append(im.shape)or []))
        person=dict(subject_type='Person',source_subject_type='Person',source_detector_model=person_engine,
            confidence=.82,box=[100,100,300,500],person_model_consensus=consensus)
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('person_animal_correction.rank_types',return_value=ranks()):
            row=correct(scene,np.zeros((1080,1920,3),np.uint8),[person])[0]
        self.assertEqual(person['subject_type'],'Person');self.assertEqual(animal['source_subject_type'],source_kind)
        return row,calls
    def test_independent_cached_whole_animal_is_used_without_extra_search(self):
        row,calls=self.run_case();self.assertEqual(row['subject_type'],'Dog');self.assertEqual(calls,[])
        self.assertEqual(row['source_subject_type'],'Person');self.assertNotIn('species_consensus',row)
    def test_animal_location_species_does_not_override_whole_crop_type(self):
        self.assertEqual(self.run_case(source_kind='Cat')[0]['subject_type'],'Dog')
    def test_same_engine_is_not_independent(self):self.assertEqual(self.run_case(person_engine=F)[0]['subject_type'],'Person')
    def test_unknown_original_engine_cannot_claim_independence(self):self.assertEqual(self.run_case(person_engine='other:pinned')[0]['subject_type'],'Person')
    def test_corrected_person_is_not_whole_animal_evidence(self):self.assertEqual(self.run_case(source_kind='Person')[0]['subject_type'],'Person')
    def test_other_animal_body_location_is_not_cat_dog_evidence(self):self.assertEqual(self.run_case(body_only=True)[0]['subject_type'],'Person')
    def test_existing_whole_object_confidence_floor_stays(self):self.assertEqual(self.run_case(score=.59)[0]['subject_type'],'Person')
    def test_existing_whole_object_overlap_floor_stays(self):self.assertEqual(self.run_case(box=[110,110,190,220])[0]['subject_type'],'Person')
    def test_face_veto_stays(self):self.assertEqual(self.run_case(face=[1])[0]['subject_type'],'Person')
    def test_person_consensus_veto_stays(self):self.assertEqual(self.run_case(consensus=True)[0]['subject_type'],'Person')

if __name__=='__main__':unittest.main()
